"""
Registration flow. Seats, fees, payment and passes reuse checkout (apps.orders.services) and the
"payment succeeded" contract (apps.payments.services), so a registration behaves like a ticket
purchase from there on: stock can't be oversold, one person can't take the same option twice,
and the QR pass is scanned at the door the same way.
"""
import logging
import re

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.core.utils import normalize_phone
from apps.events.models import Event
from apps.orders.models import Order
from apps.orders.services import CheckoutError, release_order, start_checkout

from .models import Registration, private_storage, registration_file_path
from .schema import CHOICE_TYPES, OTHER, questions_of, tr

logger = logging.getLogger(__name__)
PAID_STATES = (Order.Status.PAID, Order.Status.PARTIALLY_REFUNDED)


class RegistrationError(Exception):
    """A reason, fit to show the person, why a registration step could not happen."""

    def __init__(self, message, registration=None):
        super().__init__(message)
        self.registration = registration


# --- what can be chosen right now ------------------------------------------------------------

def registration_state(event: Event) -> str:
    """open / soon / full / closed, for the event page and the form."""
    if event.is_purchasable:
        return "open"
    if event.status == Event.Status.SOLD_OUT:
        return "full"
    if event.status == Event.Status.COMING_SOON or (
        event.status == Event.Status.ON_SALE and event.sales_start_at and event.sales_start_at > timezone.now()
    ):
        return "soon"
    return "closed"


def option_is_open(option) -> bool:
    return option.is_on_sale_now and option.remaining > 0


def active_registrations(user, event):
    if not user.is_authenticated:
        return Registration.objects.none()
    return Registration.objects.filter(user=user, event=event, status__in=Registration.ACTIVE).select_related(
        "ticket_type", "order")


def _guard_duplicate(user, option):
    if option.allow_quantity:
        return
    existing = Registration.objects.filter(user=user, ticket_type=option, status__in=Registration.ACTIVE).first()
    if existing:
        raise RegistrationError(
            _("You have already registered for “%(name)s”.") % {"name": option.name}, registration=existing
        )


# --- submitting -----------------------------------------------------------------------------

def _store_uploads(registration: Registration, uploads: dict) -> None:
    if not uploads:
        return
    storage = private_storage()
    for qid, upload in uploads.items():
        path = storage.save(registration_file_path(registration, upload.name), upload)
        registration.answers[qid] = {"name": upload.name[:150], "path": path, "size": upload.size}
    registration.save(update_fields=["answers", "updated_at"])


def _order_for(registration: Registration, *, honour_sales_window: bool) -> Order:
    try:
        return start_checkout(
            user=registration.user,
            event=registration.event,
            quantities={registration.ticket_type_id: 1},
            buyer_name=registration.name,
            buyer_phone=registration.phone,
            delivery_email=registration.email,
            language=registration.language,
            honour_sales_window=honour_sales_window,
        )
    except CheckoutError as exc:
        raise RegistrationError(str(exc), registration=registration) from exc


@transaction.atomic
def submit_registration(*, user, event, option, name, phone, email, answers, uploads=None,
                        language="en") -> Registration:
    """Save someone's form. Without review this also makes their order (free: confirmed with
    the pass; paid: waiting for the payment the caller starts next)."""
    if option.event_id != event.pk:
        raise RegistrationError(_("Choose one of this event's options."))
    if not option_is_open(option):
        raise RegistrationError(_("“%(name)s” is full or closed.") % {"name": option.name})
    _guard_duplicate(user, option)

    registration = Registration(
        event=event, ticket_type=option, user=user, name=name.strip()[:150], phone=normalize_phone(phone),
        email=email.strip().lower(), language=language, answers=dict(answers),
        questions=questions_of(event.registration_form),
    )
    if event.registration_review:
        registration.status = Registration.Status.PENDING_REVIEW
        registration.save()
    else:
        registration.save()
        order = _order_for(registration, honour_sales_window=True)
        registration.order = order
        registration.status = (Registration.Status.CONFIRMED if order.status in PAID_STATES
                               else Registration.Status.APPROVED)
        registration.save(update_fields=["order", "status", "updated_at"])
    _store_uploads(registration, uploads or {})

    if registration.status == Registration.Status.PENDING_REVIEW:
        _notify(registration, "received")
    logger.info("Registration %s for %s (%s)", registration.reference, event.slug, registration.status)
    return registration


def _notify(registration: Registration, kind: str) -> None:
    from .tasks import send_registration_email

    pk = registration.pk
    transaction.on_commit(lambda: send_registration_email.enqueue(pk, kind))


# --- review ---------------------------------------------------------------------------------

def approve(registration: Registration, by=None) -> Registration:
    """Approve a waiting registration. A free option is confirmed now (the pass goes out with the
    usual ticket email); a paid one is emailed a link to pay."""
    with transaction.atomic():
        registration = Registration.objects.select_for_update().select_related(
            "ticket_type", "event__organizer", "user").get(pk=registration.pk)
        if registration.status != Registration.Status.PENDING_REVIEW:
            return registration
        registration.mark_reviewed(Registration.Status.APPROVED, by)
        if not registration.is_paid_option:
            registration.order = _order_for(registration, honour_sales_window=False)
            registration.status = Registration.Status.CONFIRMED
        registration.save()
        if registration.status == Registration.Status.APPROVED:
            _notify(registration, "approved")
    return registration


def reject(registration: Registration, by=None) -> bool:
    """Turn down a registration that isn't paid for. Paid ones are refunded through their order."""
    with transaction.atomic():
        registration = Registration.objects.select_for_update().get(pk=registration.pk)
        if registration.status not in (Registration.Status.PENDING_REVIEW, Registration.Status.APPROVED):
            return False
        if registration.order_id:
            order = Order.objects.select_for_update().get(pk=registration.order_id)
            if order.status in PAID_STATES:
                return False
            release_order(order, Order.Status.CANCELLED)
        registration.mark_reviewed(Registration.Status.REJECTED, by)
        registration.save()
        _notify(registration, "rejected")
    return True


def order_for_payment(registration: Registration) -> Order:
    """The order to pay for an approved registration: its unpaid one if still held, else a new one."""
    with transaction.atomic():
        registration = Registration.objects.select_for_update().select_related(
            "ticket_type", "event__organizer", "user", "order").get(pk=registration.pk)
        if not registration.needs_payment:
            raise RegistrationError(_("This registration doesn't need a payment."), registration=registration)
        order = registration.order
        if order and order.status == Order.Status.PENDING_PAYMENT and not order.is_hold_expired:
            return order
        order = _order_for(registration, honour_sales_window=False)
        registration.order = order
        if order.status in PAID_STATES:  # the option became free meanwhile
            registration.status = Registration.Status.CONFIRMED
        registration.save(update_fields=["order", "status", "updated_at"])
        return order


def file_link(registration: Registration, qid: str) -> str:
    """Absolute link to an uploaded answer (for CSV exports); it opens only for those allowed."""
    from django.conf import settings
    from django.urls import reverse

    return settings.SITE_URL + reverse("registrations:file", kwargs={"reference": registration.reference, "qid": qid})


def order_paid(order: Order) -> None:
    """Called by the payment contract once an order is paid: its registration is confirmed."""
    Registration.objects.filter(order=order, status=Registration.Status.APPROVED).update(
        status=Registration.Status.CONFIRMED)


# --- making the form quicker to fill ---------------------------------------------------------

_WORDS = re.compile(r"\W+")
_REUSABLE = ("short_text", "paragraph", "date", "time", "dropdown", "multiple_choice")


def _key(question) -> str:
    return _WORDS.sub(" ", tr(question.get("label"), "en").lower()).strip()


def previous_answers(user, questions) -> dict:
    """Answers this person gave to the same question (same English wording) on earlier forms,
    so a returning registrant doesn't type their institution, date of birth… again."""
    if not user.is_authenticated:
        return {}
    remembered = {}
    for reg in Registration.objects.filter(user=user).only("questions", "answers").order_by("-created_at")[:12]:
        for q in reg.questions or []:
            key = _key(q)
            if key and key not in remembered and q.get("id") in (reg.answers or {}) and q.get("type") in _REUSABLE:
                remembered[key] = (q, reg.answers[q["id"]])
    initial = {}
    for q in questions:
        hit = remembered.get(_key(q))
        if not hit or q["type"] not in _REUSABLE:
            continue
        old_q, value = hit
        if q["type"] in CHOICE_TYPES:
            if isinstance(value, dict) or old_q.get("type") not in CHOICE_TYPES:
                continue
            old_label = next((tr(o["label"], "en") for o in old_q.get("options", []) if o["id"] == value), None)
            match = next((o["id"] for o in q.get("options", []) if tr(o["label"], "en") == old_label), None)
            if match:
                initial[q["id"]] = match
        elif old_q.get("type") == q["type"] and isinstance(value, str):
            initial[q["id"]] = value
    return initial


def form_values(questions, data=None, initial=None) -> dict:
    """What each question's input should show: the posted values after an error, else the
    remembered ones. {qid: {"value": str, "values": [ids], "other": str}}"""
    values = {}
    for q in questions:
        key = f"q_{q['id']}"
        if data is not None:
            picked = data.getlist(key) if hasattr(data, "getlist") else [data.get(key, "")]
            values[q["id"]] = {"value": data.get(key, ""), "values": picked, "other": data.get(f"{key}_other", "")}
        else:
            value = (initial or {}).get(q["id"], "")
            values[q["id"]] = {"value": value, "values": [value] if value else [], "other": ""}
        values[q["id"]]["is_other"] = OTHER in values[q["id"]]["values"] or values[q["id"]]["value"] == OTHER
    return values
