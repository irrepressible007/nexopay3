"""Registration events: the admin's form builder, the public form, review, payment, exports."""
import csv
import io
import json
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core import mail
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import QueryDict
from django.urls import reverse
from django.utils import timezone

from apps.events.admin import duplicate_event
from apps.events.models import Event
from apps.orders.models import Order
from apps.payments.models import PaymentProviderSetting
from apps.payments.services import mark_succeeded, new_attempt
from apps.registrations.models import Registration
from apps.registrations.schema import OTHER, answer_text, clean_answers, normalize_form
from apps.registrations.services import (
    RegistrationError,
    approve,
    order_for_payment,
    previous_answers,
    reject,
    submit_registration,
)
from apps.tickets.models import Ticket

from .factories import (
    EventFactory,
    RegistrationEventFactory,
    RegistrationFactory,
    TicketTypeFactory,
    UserFactory,
    question,
    registration_form,
)

pytestmark = pytest.mark.django_db
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


@pytest.fixture
def mock_payments(settings):
    settings.ALLOW_MOCK_PAYMENTS = True
    PaymentProviderSetting.objects.filter(provider="mock").update(is_enabled=True)


@pytest.fixture(autouse=True)
def run_on_commit(monkeypatch):
    """Emails are queued after the transaction commits; tests run inside one, so run them at once."""
    from django.db import transaction

    monkeypatch.setattr(transaction, "on_commit", lambda fn, *a, **k: fn())


@pytest.fixture(autouse=True)
def private_files(settings, tmp_path):
    settings.STORAGES = {**settings.STORAGES, "private": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": str(tmp_path / "private"), "base_url": "/private-media/"}}}


@pytest.fixture
def reg_event(organizer):
    return RegistrationEventFactory(organizer=organizer)


@pytest.fixture
def free_option(reg_event):
    return TicketTypeFactory(event=reg_event, name="Participant", price=Decimal("0"), stock=50)


def post_data(option, **extra):
    data = {"option": str(option.pk), "name": "Rahim Uddin", "phone": "01712345678", "email": "rahim@example.com",
            "q_q_inst": "Dhaka College", "q_q_size": "o_m", "agree": "on"}
    data.update(extra)
    return data


# --- the schema the builder produces ------------------------------------------------------

class TestSchema:
    def test_tidies_builder_output(self):
        form = normalize_form({"title": "Join", "questions": [
            {"type": "multiple_choice", "label": {"en": "Size"}, "options": ["S", "", {"label": {"en": "M"}}],
             "required": "yes", "for_options": [3, "4", "x"]},
            {"type": "nonsense", "label": {"en": "Name of school"}},
            {"type": "section", "label": {"en": ""}, "help": {"en": ""}},  # empty title block: dropped
            {"type": "linear_scale", "label": {"en": "Rate"}, "scale": {"min": 0, "max": 50}},
            {"type": "file", "label": {"en": "ID"}, "file": {"kinds": ["exe"], "max_mb": 999}},
        ]}, option_ids={3})
        size, school, scale, upload = form["questions"]
        assert form["title"] == {"en": "Join", "bn": ""}
        assert [o["label"]["en"] for o in size["options"]] == ["S", "M"] and size["required"] is True
        assert size["for_options"] == [3]  # unknown options dropped
        assert size["id"].startswith("q_") and all(o["id"].startswith("o_") for o in size["options"])
        assert school["type"] == "short_text"
        assert scale["scale"]["min"] == 0 and scale["scale"]["max"] == 10
        assert upload["file"] == {"kinds": ["image", "pdf"], "max_mb": 5}

    def test_ids_are_kept_so_answers_stay_together(self):
        raw = {"questions": [question("q_keep1"), question("q_keep1", label="Copy")]}
        ids = [q["id"] for q in normalize_form(raw)["questions"]]
        assert ids[0] == "q_keep1" and ids[1] != "q_keep1"  # a duplicate id gets a new one

    def test_incomplete_questions_block_a_live_form_only(self):
        raw = {"questions": [{"type": "short_text", "label": {"en": ""}},
                             {"type": "dropdown", "label": {"en": "Size"}, "options": []}]}
        with pytest.raises(ValidationError) as exc:
            normalize_form(raw)
        assert len(exc.value.messages) == 2
        assert len(normalize_form(raw, strict=False)["questions"]) == 2


class TestAnswers:
    questions = [
        question("q_name", required=True),
        question("q_mail", validation="email"),
        question("q_phone", validation="phone"),
        question("q_num", validation="number"),
        question("q_pick", "multiple_choice", "Pick", options=[{"id": "o_a", "label": {"en": "A"}}], other=True),
        question("q_many", "checkboxes", "Many", options=[{"id": "o_x", "label": {"en": "X"}},
                                                          {"id": "o_y", "label": {"en": "Y"}}], other=True),
        question("q_scale", "linear_scale", "Rate", scale={"min": 1, "max": 5}),
        question("q_date", "date", "Born"),
        question("q_only", required=True, for_options=[99]),
    ]

    def check(self, data, option=1, files=None):
        qd = QueryDict(mutable=True)
        for k, v in data.items():
            qd.setlist("q_" + k, v if isinstance(v, list) else [v])  # inputs are named q_<question id>
        return clean_answers(self.questions, option, qd, files)

    def test_valid_answers(self):
        answers, uploads, errors = self.check({
            "q_name": " Rahim ", "q_mail": "R@Example.com", "q_phone": "০১৭১২-৩৪৫৬৭৮",  # Bangla keyboard
            "q_num": "১২৩", "q_pick": OTHER, "q_pick_other": "Mine", "q_many": ["o_y", "o_x", OTHER],
            "q_many_other": "Z", "q_scale": "4", "q_date": "2001-05-09",
        })
        assert not errors
        assert answers == {"q_name": "Rahim", "q_mail": "r@example.com", "q_phone": "+8801712345678",
                           "q_num": "123", "q_pick": {"other": "Mine"}, "q_many": ["o_x", "o_y", {"other": "Z"}],
                           "q_scale": 4, "q_date": "2001-05-09"}
        assert "q_only" not in answers  # asked only for another option

    def test_problems_are_reported_per_question(self):
        _answers, _uploads, errors = self.check({"q_mail": "nope", "q_phone": "123", "q_num": "12a", "q_pick": "o_zz",
                                                 "q_many": [OTHER], "q_scale": "9", "q_date": "31-02-2001"})
        assert set(errors) == {"q_name", "q_mail", "q_phone", "q_num", "q_pick", "q_many", "q_scale", "q_date"}

    def test_question_for_an_option_is_required_only_for_it(self):
        _a, _u, errors = self.check({"q_name": "x"}, option=99)
        assert "q_only" in errors

    def test_file_answers_are_checked(self):
        q = [question("q_doc", "file", "ID", required=True, file={"kinds": ["pdf"], "max_mb": 1})]
        fake = SimpleUploadedFile("id.pdf", b"<script>alert(1)</script>", content_type="application/pdf")
        _a, _u, errors = clean_answers(q, 1, QueryDict(), {"q_q_doc": fake})
        assert "q_doc" in errors
        good = SimpleUploadedFile("id.pdf", PDF, content_type="application/pdf")
        _a, uploads, errors = clean_answers(q, 1, QueryDict(), {"q_q_doc": good})
        assert not errors and uploads["q_doc"] is good

    def test_answer_text(self):
        q = self.questions[5]
        assert answer_text(q, ["o_x", {"other": "Z"}]) == "X, Other: Z"
        assert answer_text(self.questions[2], "+8801712345678") == "01712345678"


# --- submitting ---------------------------------------------------------------------------

class TestInstantRegistration:
    def test_free_option_is_confirmed_with_a_pass(self, client, buyer, reg_event, free_option):
        client.force_login(buyer)
        response = client.post(reverse("registrations:register", args=[reg_event.slug]), post_data(free_option))
        reg = Registration.objects.get()
        assert response.status_code == 302 and response["Location"] == reg.get_absolute_url() + "?new=1"
        assert reg.status == Registration.Status.CONFIRMED and reg.order.status == Order.Status.PAID
        assert reg.answers == {"q_inst": "Dhaka College", "q_size": "o_m"}
        assert [q["id"] for q in reg.questions] == ["q_inst", "q_size"]  # what they were asked, kept
        assert Ticket.objects.filter(order=reg.order).count() == 1
        assert any("tickets" in m.subject.lower() for m in mail.outbox)
        page = client.get(reg.get_absolute_url()).content.decode()
        assert "Dhaka College" in page and reg.reference in page

    def test_paid_option_goes_to_payment_then_confirms(self, client, buyer, reg_event, mock_payments):
        paid = TicketTypeFactory(event=reg_event, name="Competitor", price=Decimal("300"))
        client.force_login(buyer)
        response = client.post(reverse("registrations:register", args=[reg_event.slug]),
                               post_data(paid, payment_method="mock"))
        reg = Registration.objects.get()
        assert response.status_code == 302 and "/payments/" in response["Location"]
        assert reg.status == Registration.Status.APPROVED and reg.order.status == Order.Status.PENDING_PAYMENT
        mark_succeeded(new_attempt(reg.order, "mock"), "REG-M1")
        reg.refresh_from_db()
        assert reg.status == Registration.Status.CONFIRMED

    def test_errors_keep_what_was_typed(self, client, buyer, reg_event, free_option):
        client.force_login(buyer)
        response = client.post(reverse("registrations:register", args=[reg_event.slug]),
                               post_data(free_option, q_q_inst="", phone="123"))
        assert response.status_code == 200 and not Registration.objects.exists()
        html = response.content.decode()
        assert 'value="Rahim Uddin"' in html and "This question is required." in html
        assert 'aria-invalid="true"' in html

    def test_taken_option_is_marked_not_offered_again(self, client, buyer, reg_event, free_option):
        other = TicketTypeFactory(event=reg_event, name="Volunteer", price=Decimal("0"))
        client.force_login(buyer)
        client.post(reverse("registrations:register", args=[reg_event.slug]), post_data(free_option))
        html = client.get(reverse("registrations:register", args=[reg_event.slug])).content.decode()
        assert f'value="{free_option.pk}" x-model="option" class="mt-1 h-[1.125rem] w-[1.125rem] shrink-0" disabled' in html
        assert f'value="{other.pk}" x-model="option" class="mt-1 h-[1.125rem] w-[1.125rem] shrink-0"  ' in html
        panel = client.get(reverse("events:ticket_panel", args=[reg_event.slug])).content.decode()
        assert "Registered" in panel and f"?option={other.pk}" in panel and f"?option={free_option.pk}" not in panel

    def test_same_option_only_once(self, buyer, reg_event, free_option):
        kwargs = dict(user=buyer, event=reg_event, option=free_option, name="R", phone="01712345678",
                      email=buyer.email, answers={})
        submit_registration(**kwargs)
        with pytest.raises(RegistrationError, match="already registered"):
            submit_registration(**kwargs)

    def test_question_only_for_other_options_is_not_asked(self, client, buyer, reg_event, free_option):
        other = TicketTypeFactory(event=reg_event, name="Volunteer", price=Decimal("0"))
        reg_event.registration_form = registration_form(
            question("q_team", label="Team name", required=True, for_options=[other.pk]))
        reg_event.save()
        client.force_login(buyer)
        client.post(reverse("registrations:register", args=[reg_event.slug]), post_data(free_option))
        assert Registration.objects.get().answers == {}

    def test_file_answer_is_private(self, client, buyer, reg_event, free_option):
        reg_event.registration_form = registration_form(question("q_doc", "file", "Student ID", required=True))
        reg_event.save()
        client.force_login(buyer)
        upload = SimpleUploadedFile("my id.pdf", PDF, content_type="application/pdf")
        client.post(reverse("registrations:register", args=[reg_event.slug]), {**post_data(free_option), "q_q_doc": upload})
        reg = Registration.objects.get()
        stored = reg.answers["q_doc"]
        assert stored["name"] == "my id.pdf"
        assert stored["path"].startswith(f"org/{reg_event.organizer_id}/event/{reg_event.pk}/registrations/")
        assert "my id" not in stored["path"]  # stored under a random name, never the uploaded one
        url = reverse("registrations:file", args=[reg.reference, "q_doc"])
        assert client.get(url).status_code == 200
        client.force_login(UserFactory())
        assert client.get(url).status_code == 404
        client.force_login(reg_event.organizer.user)
        assert client.get(url).status_code == 200

    def test_login_required(self, client, reg_event, free_option):
        response = client.get(reverse("registrations:register", args=[reg_event.slug]))
        assert response.status_code == 302 and "/accounts/login/" in response["Location"]

    def test_closed_when_not_on_sale(self, client, buyer, reg_event, free_option):
        Event.objects.filter(pk=reg_event.pk).update(status=Event.Status.ENDED)
        client.force_login(buyer)
        response = client.post(reverse("registrations:register", args=[reg_event.slug]), post_data(free_option))
        assert response.status_code == 200 and not Registration.objects.exists()

    def test_remembers_earlier_answers(self, buyer, reg_event, free_option):
        RegistrationFactory(user=buyer, answers={"q_inst": "Notre Dame College", "q_size": "o_l"})
        later = registration_form(question("q_new", label="institution"),
                                  question("q_sz", "dropdown", "T-shirt size", options=[{"id": "o_big", "label": {"en": "L"}}]))
        assert previous_answers(buyer, later["questions"]) == {"q_new": "Notre Dame College", "q_sz": "o_big"}


class TestReview:
    @pytest.fixture
    def review_event(self, reg_event):
        reg_event.registration_review = True
        reg_event.save()
        return reg_event

    def _submit(self, user, event, option):
        return submit_registration(user=user, event=event, option=option, name="Rahim", phone="01712345678",
                                   email=user.email, answers={"q_inst": "BUET"})

    def test_waits_for_review_and_free_approval_issues_the_pass(self, buyer, review_event, free_option):
        reg = self._submit(buyer, review_event, free_option)
        assert reg.status == Registration.Status.PENDING_REVIEW and reg.order is None
        assert any("received" in m.subject for m in mail.outbox)
        admin = UserFactory(is_staff=True)
        reg = approve(reg, by=admin)
        assert reg.status == Registration.Status.CONFIRMED and reg.order.status == Order.Status.PAID
        assert reg.reviewed_by == admin and Ticket.objects.filter(order=reg.order).exists()

    def test_paid_approval_asks_for_payment_even_after_sales_close(self, buyer, review_event, mock_payments):
        paid = TicketTypeFactory(event=review_event, price=Decimal("250"))
        reg = self._submit(buyer, review_event, paid)
        Event.objects.filter(pk=review_event.pk).update(sales_end_at=timezone.now() - timedelta(minutes=1))
        reg = approve(reg)
        assert reg.status == Registration.Status.APPROVED and reg.needs_payment
        assert any("approved" in m.subject for m in mail.outbox)
        order = order_for_payment(reg)
        assert order.total >= Decimal("250") and order.status == Order.Status.PENDING_PAYMENT
        assert order_for_payment(reg) == order  # still held: the same order
        mark_succeeded(new_attempt(order, "mock"), "REV-1")
        reg.refresh_from_db()
        assert reg.status == Registration.Status.CONFIRMED and not reg.needs_payment

    def test_pay_view(self, client, buyer, review_event, mock_payments):
        paid = TicketTypeFactory(event=review_event, price=Decimal("250"))
        reg = approve(self._submit(buyer, review_event, paid))
        client.force_login(buyer)
        page = client.get(reg.get_absolute_url()).content.decode()
        assert reverse("registrations:pay", args=[reg.reference]) in page
        response = client.post(reverse("registrations:pay", args=[reg.reference]), {"payment_method": "mock"})
        assert response.status_code == 302 and "/payments/" in response["Location"]

    def test_reject(self, buyer, review_event, free_option):
        reg = self._submit(buyer, review_event, free_option)
        assert reject(reg)
        reg.refresh_from_db()
        assert reg.status == Registration.Status.REJECTED
        assert any(m.subject.startswith("Your registration") for m in mail.outbox)
        confirmed = approve(self._submit(UserFactory(), review_event, free_option))
        assert not reject(confirmed)  # paid/confirmed ones are refunded through their order instead

    def test_review_queue_counter(self, buyer, review_event, free_option):
        from apps.core.admin_nav import registrations_to_review

        assert registrations_to_review(None) is None
        self._submit(buyer, review_event, free_option)
        assert registrations_to_review(None) == 1


# --- control room -------------------------------------------------------------------------

class TestAdmin:
    @pytest.fixture
    def admin_client(self, client):
        client.force_login(UserFactory(is_staff=True, is_superuser=True))
        return client

    def _event_post(self, organizer, category, **extra):
        data = {
            "organizer": organizer.pk, "title_en": "Dhaka Science Olympiad", "title_bn": "", "slug": "",
            "summary_en": "", "categories": [category.pk], "status": "draft", "kind": "registration",
            "featured_rank": 0, "starts_at_0": "2027-03-01", "starts_at_1": "10:00:00",
            "max_tickets_per_order": 10, "city": "Dhaka", "registration_form": json.dumps(registration_form(
                question("q_school", label="School", required=True))),
            "ticket_types-TOTAL_FORMS": 1, "ticket_types-INITIAL_FORMS": 0,
            "ticket_types-0-name_en": "Participant", "ticket_types-0-price": "0", "ticket_types-0-stock": 100,
            "ticket_types-0-is_available": "on", "ticket_types-0-max_per_order": 1, "ticket_types-0-sort_order": 0,
        }
        data.update(extra)
        return data

    def test_add_page_has_the_builder_and_slug_prefill(self, admin_client):
        html = admin_client.get(reverse("admin:events_event_add")).content.decode()
        assert 'data-config="id_registration_form_config"' in html and "form-builder.js" in html
        assert "prepopulated" in html and "title_en" in html

    def test_slug_is_made_from_the_english_title(self, admin_client, organizer):
        from apps.events.models import Category

        category = Category.objects.first()
        EventFactory(slug="dhaka-science-olympiad")
        response = admin_client.post(reverse("admin:events_event_add"), self._event_post(organizer, category))
        assert response.status_code == 302, response.context["adminform"].form.errors if response.context else ""
        event = Event.objects.get(title_en="Dhaka Science Olympiad")
        assert event.slug == "dhaka-science-olympiad-2"  # free address, no "already exists" error
        assert event.is_registration and event.registration_form["questions"][0]["id"] == "q_school"

    def test_unfinished_form_blocks_a_registration_event_only(self, admin_client, organizer):
        from apps.events.models import Category

        category = Category.objects.first()
        broken = json.dumps(registration_form(question("q_x", label="")))
        response = admin_client.post(reverse("admin:events_event_add"),
                                     self._event_post(organizer, category, registration_form=broken))
        assert response.status_code == 200 and "has no question text" in response.content.decode()
        response = admin_client.post(reverse("admin:events_event_add"),
                                     self._event_post(organizer, category, registration_form=broken, kind="tickets"))
        assert response.status_code == 302

    def test_registration_screens_and_review_actions(self, admin_client, reg_event, free_option):
        reg_event.registration_review = True
        reg_event.save()
        reg = RegistrationFactory(event=reg_event, ticket_type=free_option)
        assert admin_client.get(reverse("admin:registrations_registration_changelist")).status_code == 200
        url = reverse("admin:registrations_registration_change", args=[reg.pk])
        page = admin_client.get(url).content.decode()
        assert "Dhaka College" in page and "Save and approve" in page and "Waiting for review" in page
        # The note is saved first, then the approval runs (and the pass goes out).
        admin_client.post(url, {"review_note": "See you at 9!", "registrations_registration_save_and_approve": "1"})
        reg.refresh_from_db()
        assert reg.status == Registration.Status.CONFIRMED and reg.review_note == "See you at 9!"
        assert "Save and approve" not in admin_client.get(url).content.decode()  # nothing left to approve

    def test_reject_from_the_page_emails_the_note(self, admin_client, reg_event, free_option):
        reg_event.registration_review = True
        reg_event.save()
        reg = RegistrationFactory(event=reg_event, ticket_type=free_option)
        url = reverse("admin:registrations_registration_change", args=[reg.pk])
        admin_client.post(url, {"review_note": "Places are for Dhaka schools only.",
                                "registrations_registration_save_and_reject": "1"})
        reg.refresh_from_db()
        assert reg.status == Registration.Status.REJECTED
        assert "Places are for Dhaka schools only." in mail.outbox[-1].body

    def test_export_has_a_column_per_question(self, admin_client, reg_event, free_option):
        reg = RegistrationFactory(event=reg_event, ticket_type=free_option, answers={"q_inst": "BUET", "q_size": "o_l"})
        response = admin_client.post(reverse("admin:registrations_registration_changelist"),
                                     {"action": "export_answers", "_selected_action": [reg.pk]})
        rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
        assert rows[0][-2:] == ["Institution", "T-shirt size"]
        assert rows[1][-2:] == ["BUET", "L"]

    def test_duplicate_keeps_questions_tied_to_the_copied_options(self, reg_event, free_option):
        reg_event.registration_form = registration_form(question("q_t", for_options=[free_option.pk]))
        reg_event.save()
        copy = duplicate_event(reg_event)
        new_option = copy.ticket_types.get()
        assert copy.registration_form["questions"][0]["for_options"] == [new_option.pk]


# --- event page ---------------------------------------------------------------------------

class TestEventPage:
    def test_floating_register_button_and_panel(self, client, reg_event, free_option):
        html = client.get(reg_event.get_absolute_url()).content.decode()
        register_url = reverse("registrations:register", args=[reg_event.slug])
        assert html.count(f'href="{register_url}"') >= 2  # phone bar + corner pill
        assert "Get tickets" not in html
        panel = client.get(reverse("events:ticket_panel", args=[reg_event.slug])).content.decode()
        assert f"{register_url}?option={free_option.pk}" in panel and "Register now" in panel

    def test_custom_button_text(self, client, reg_event, free_option):
        reg_event.register_button_text_en = "Apply now"
        reg_event.save()
        assert "Apply now" in client.get(reg_event.get_absolute_url()).content.decode()

    def test_ticketed_events_unchanged(self, client, event, ticket_type):
        html = client.get(event.get_absolute_url()).content.decode()
        assert "Get tickets" in html and "/register/" not in html

    def test_organizer_csv_has_answers(self, client, reg_event, free_option):
        reg = submit_registration(user=UserFactory(), event=reg_event, option=free_option, name="Karim",
                                  phone="01812345678", email="karim@example.com",
                                  answers={"q_inst": "RUET", "q_size": "o_m"})
        client.force_login(reg_event.organizer.user)
        response = client.get(reverse("organizers:attendees_csv", args=[reg_event.slug]))
        rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
        assert rows[0][-2:] == ["Institution", "T-shirt size"] and rows[1][-2:] == ["RUET", "M"]
        assert reg.order.tickets.count() == 1
