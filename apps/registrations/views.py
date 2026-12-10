import mimetypes

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import get_language
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST
from django_ratelimit.decorators import ratelimit

from apps.core.http import private_no_store
from apps.core.utils import normalize_phone
from apps.events.views import _get_visible_event
from apps.orders.models import Order
from apps.orders.services import calculate_fees
from apps.payments.registry import enabled_methods
from apps.payments.views import start_payment

from .models import Registration, private_storage
from .schema import CHOICE_TYPES, TYPES, accept_attr, clean_answers, questions_of, tr
from .services import (
    RegistrationError,
    active_registrations,
    form_values,
    option_is_open,
    order_for_payment,
    previous_answers,
    registration_state,
    submit_registration,
)


def _question_views(questions, values, errors):
    """Everything the template needs per question, in the visitor's language."""
    views = []
    for q in questions:
        view = {
            "id": q["id"], "type": q["type"], "name": f"q_{q['id']}", "label": tr(q.get("label")),
            "help": tr(q.get("help")), "required": q.get("required", False), "error": errors.get(q["id"]),
            "for_options": ",".join(str(i) for i in q.get("for_options") or []),
            "state": values.get(q["id"], {}), "type_label": TYPES.get(q["type"], ""),
        }
        if q["type"] in CHOICE_TYPES:
            view["options"] = [{"id": o["id"], "label": tr(o.get("label"))} for o in q.get("options", [])]
            view["other"] = q.get("other", False)
        elif q["type"] == "short_text":
            view["validation"] = q.get("validation", "")
        elif q["type"] == "linear_scale":
            scale = q.get("scale") or {"min": 1, "max": 5}
            view["scale"] = list(range(scale["min"], scale["max"] + 1))
            view["min_label"], view["max_label"] = tr(scale.get("min_label")), tr(scale.get("max_label"))
        elif q["type"] == "file":
            spec = q.get("file") or {}
            view["accept"] = accept_attr(q)
            view["max_mb"] = spec.get("max_mb", 5)
            view["kinds"] = spec.get("kinds", [])
        views.append(view)
    return views


@login_required
@private_no_store
@ratelimit(key="user", rate="20/m", method="POST", block=True)
def register(request, slug):
    event, public = _get_visible_event(request, slug)
    if not event.is_registration:
        return redirect(event.get_absolute_url())
    user = request.user
    form = event.registration_form or {}
    questions = questions_of(form)
    mine = list(active_registrations(user, event))
    taken = {r.ticket_type_id for r in mine}
    options = list(event.ticket_types.all())
    for o in options:
        o.is_mine = o.pk in taken and not o.allow_quantity  # one per person: already theirs
        o.is_open = option_is_open(o) and not o.is_mine
        o.fees = calculate_fees(o.price, event.organizer)
    open_options = [o for o in options if o.is_open]
    state = registration_state(event) if public else "preview"
    methods = enabled_methods(user)

    errors, problems = {}, []
    contact = {"name": user.full_name, "phone": user.phone[3:] if (user.phone or "").startswith("+88") else "",
               "email": user.email}
    selected = request.POST.get("option") or request.GET.get("option") or ""
    if not selected and len(open_options) == 1:
        selected = str(open_options[0].pk)
    answer_errors = {}

    if request.method == "POST":
        data = request.POST
        contact = {k: data.get(k, "").strip() for k in ("name", "phone", "email")}
        option = next((o for o in open_options if str(o.pk) == data.get("option")), None)
        if state != "open":
            problems.append(_("Registration for this event isn't open."))
        if option is None:
            errors["option"] = (_("Choose an option.") if open_options
                                else _("You've already registered") if mine else _("Every option is full."))
        if not contact["name"]:
            errors["name"] = _("This field is required.")
        try:
            phone = normalize_phone(contact["phone"])
        except ValidationError as exc:
            errors["phone"] = exc.messages[0]
        try:
            validate_email(contact["email"])
        except ValidationError:
            errors["email"] = _("Enter a valid email address.")
        answers, uploads, answer_errors = clean_answers(questions, option.pk if option else None, data, request.FILES)
        must_pay = option is not None and not event.registration_review and option.fees.total > 0
        method = data.get("payment_method", "")
        if must_pay and method not in {m.provider for m in methods}:
            errors["payment_method"] = _("Choose a payment method.")
        if not data.get("agree"):
            errors["agree"] = _("Please accept the terms to continue.")

        if not errors and not answer_errors and not problems:
            try:
                reg = submit_registration(
                    user=user, event=event, option=option, name=contact["name"], phone=phone,
                    email=contact["email"], answers=answers, uploads=uploads, language=get_language(),
                )
            except RegistrationError as exc:
                problems.append(str(exc))
                if exc.registration and exc.registration.user_id == user.pk:
                    mine = [exc.registration] + [r for r in mine if r.pk != exc.registration.pk]
            else:
                if not user.phone and not type(user).objects.filter(phone=phone).exists():
                    user.phone = phone
                    user.save(update_fields=["phone"])
                order = reg.order
                if order and order.status == Order.Status.PENDING_PAYMENT:
                    return start_payment(request, order, method)
                return redirect(reg.get_absolute_url() + "?new=1")
        values = form_values(questions, data)
    else:
        values = form_values(questions, initial=previous_answers(user, questions))

    return render(request, "registrations/register.html", {
        "event": event,
        "form_title": tr(form.get("title")) or event.title,
        "form_description": tr(form.get("description")),
        "questions": _question_views(questions, values, answer_errors),
        "options": options,
        "open_options": open_options,
        "selected": selected,
        "state": state,
        "methods": methods,
        "contact": contact,
        "errors": errors,
        "problems": problems,
        "error_count": len(errors) + len(answer_errors),
        "mine": mine,
        "payment_method": request.POST.get("payment_method", ""),
        "selected_paid": any(str(o.pk) == str(selected) and o.fees.total > 0 for o in options),
        "has_files": any(q["type"] == "file" for q in questions),
    })


def _own(request, reference):
    reg = get_object_or_404(
        Registration.objects.select_related("event", "event__organizer", "ticket_type", "order"), reference=reference
    )
    if reg.user_id != request.user.pk and not request.user.is_staff:
        raise Http404
    return reg


@login_required
@private_no_store
def detail(request, reference):
    reg = _own(request, reference)
    paid = reg.order_id and reg.order.status in (Order.Status.PAID, Order.Status.PARTIALLY_REFUNDED)
    return render(request, "registrations/detail.html", {
        "reg": reg,
        "event": reg.event,
        "rows": reg.answer_rows(),
        "methods": enabled_methods(request.user),
        "fees": calculate_fees(reg.ticket_type.price, reg.event.organizer) if reg.needs_payment else None,
        "tickets": list(reg.order.tickets.all()) if paid else [],
        "pending_order": reg.order if reg.order_id and reg.order.status == Order.Status.PENDING_PAYMENT
        and not reg.order.is_hold_expired else None,
        "just_sent": request.GET.get("new") == "1",
    })


@login_required
@require_POST
@ratelimit(key="user", rate="10/m", method="POST", block=True)
def pay(request, reference):
    reg = get_object_or_404(Registration, reference=reference, user=request.user)
    method = request.POST.get("payment_method", "")
    if method not in {m.provider for m in enabled_methods(request.user)}:
        messages.error(request, _("Choose a payment method."))
        return redirect(reg.get_absolute_url())
    try:
        order = order_for_payment(reg)
    except RegistrationError as exc:
        messages.error(request, str(exc))
        return redirect(reg.get_absolute_url())
    if order.status != Order.Status.PENDING_PAYMENT:
        return redirect(reg.get_absolute_url())
    return start_payment(request, order, method)


@login_required
def answer_file(request, reference, qid):
    """A file someone uploaded with their registration: for them, the event's organizer and staff."""
    reg = get_object_or_404(Registration.objects.select_related("event__organizer"), reference=reference)
    user = request.user
    allowed = (reg.user_id == user.pk or reg.event.organizer.user_id == user.pk
               or (user.is_staff and user.has_perm("registrations.view_registration")))
    value = (reg.answers or {}).get(qid)
    if not allowed or not isinstance(value, dict) or not value.get("path"):
        raise Http404
    storage = private_storage()
    if getattr(storage, "querystring_auth", False):  # R2: a short-lived signed link
        return redirect(storage.url(value["path"]))
    if not storage.exists(value["path"]):
        raise Http404
    content_type, _encoding = mimetypes.guess_type(value["path"])
    response = FileResponse(storage.open(value["path"], "rb"), content_type=content_type or "application/octet-stream")
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "sandbox; default-src 'none'; img-src 'self'; style-src 'unsafe-inline'"
    if content_type not in ("application/pdf", "image/jpeg", "image/png", "image/webp"):
        response["Content-Disposition"] = "attachment"
    return response
