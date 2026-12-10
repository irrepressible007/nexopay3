import csv

from django.contrib import admin, messages
from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html, format_html_join
from django.utils.translation import gettext_lazy as _
from unfold.admin import ModelAdmin
from unfold.contrib.filters.admin import AutocompleteSelectFilter, RangeDateTimeFilter
from unfold.decorators import action, display

from apps.core.admin_utils import csv_safe

from .models import Registration
from .schema import answer_cell, answer_columns, tr
from .services import RegistrationError, approve, file_link, reject


@admin.register(Registration)
class RegistrationAdmin(ModelAdmin):
    list_display = ["person", "event", "option", "status_badge", "payment", "created_at"]
    list_filter = ["status", ("event", AutocompleteSelectFilter), ("created_at", RangeDateTimeFilter)]
    list_filter_submit = True
    search_fields = ["reference", "name", "email", "phone", "event__title_en", "event__title_bn"]
    list_select_related = ["event", "ticket_type", "order", "user"]
    date_hierarchy = "created_at"
    actions = ["approve_selected", "reject_selected", "export_answers"]
    actions_detail = ["detail_view_on_site"]
    # In the save bar, so a note typed for the person is saved before the email goes out.
    actions_submit_line = ["save_and_approve", "save_and_reject"]
    readonly_fields = ["reference", "status_text", "event_link", "option", "name", "phone", "email",
                       "account", "order_link", "created_at", "reviewed_at", "reviewed_by", "answers_table"]
    fieldsets = (
        (_("Answers"), {"fields": ("answers_table",)}),
        (_("Person"), {"fields": ("reference", "status_text", "event_link", "option", "name", "phone", "email",
                                  "account", "order_link", "created_at")}),
        (_("Review"), {"fields": ("review_note", "reviewed_at", "reviewed_by")}),
    )

    def has_add_permission(self, request):
        return False  # registrations come from the event's form

    def has_review_permission(self, request, object_id=None):
        return self.has_change_permission(request)

    def get_actions_submit_line(self, request, object_id=None):
        """Approve only while waiting for review; reject until the registration is paid for."""
        status = Registration.objects.filter(pk=object_id).values_list("status", flat=True).first() if object_id else None
        allowed = {Registration.Status.PENDING_REVIEW: ("save_and_approve", "save_and_reject"),
                   Registration.Status.APPROVED: ("save_and_reject",)}.get(status, ())
        return [a for a in super().get_actions_submit_line(request, object_id)
                if a.action_name.endswith(tuple("_" + name for name in allowed))]

    # --- columns -----------------------------------------------------------------------
    @display(description=_("Person"), header=True, ordering="name")
    def person(self, obj):
        return [obj.name, f"{obj.email} · {obj.reference}", obj.name[:1].upper()]

    @display(description=_("Status"), ordering="status",
             label={"pending_review": "warning", "approved": "info", "confirmed": "success", "rejected": "danger",
                    "cancelled": "secondary"})
    def status_badge(self, obj):
        return obj.status, obj.get_status_display()

    @display(description=_("Status"))
    def status_text(self, obj):  # the change page shows plain text; list badges need the (value, text) pair
        return obj.get_status_display()

    @display(description=_("Option"), ordering="ticket_type__name")
    def option(self, obj):
        return obj.ticket_type.name

    @display(description=_("Payment"))
    def payment(self, obj):
        if (obj.order_id and obj.order.total == 0) or (not obj.order_id and not obj.ticket_type.price):
            return _("Free")
        return obj.order.get_status_display() if obj.order_id else "-"

    @display(description=_("Event"))
    def event_link(self, obj):
        return format_html('<a href="{}">{}</a>', reverse("admin:events_event_change", args=[obj.event_id]), obj.event)

    @display(description=_("Account"))
    def account(self, obj):
        return format_html('<a href="{}">{}</a>', reverse("admin:accounts_user_change", args=[obj.user_id]), obj.user)

    @display(description=_("Order"))
    def order_link(self, obj):
        if not obj.order_id:
            return "-"
        return format_html('<a href="{}">{}</a> · {}', reverse("admin:orders_order_change", args=[obj.order_id]),
                           obj.order.reference, obj.order.get_status_display())

    @display(description=_("Answers"))
    def answers_table(self, obj):
        rows = obj.answer_rows()
        if not rows:
            return _("No answers to the event's own questions.")

        def cell(row):
            if row["is_file"]:
                url = reverse("registrations:file", kwargs={"reference": obj.reference, "qid": row["question"]["id"]})
                return format_html('<a href="{}" target="_blank" rel="noopener">{}</a>', url, row["text"])
            return format_html('<span style="white-space:pre-line">{}</span>', row["text"])

        body = format_html_join(
            "", '<tr><th style="text-align:left;vertical-align:top;padding:.5rem 1.5rem .5rem 0;font-weight:600;'
                'opacity:.7;width:34%">{}</th><td style="padding:.5rem 0;overflow-wrap:anywhere">{}</td></tr>',
            ((row["label"], cell(row)) for row in rows),
        )
        return format_html('<table style="width:100%;max-width:56rem;border-collapse:collapse">{}</table>', body)

    # --- review --------------------------------------------------------------------------
    def _approve(self, request, registrations):
        done, problems = 0, []
        for reg in registrations:
            if reg.status != Registration.Status.PENDING_REVIEW:
                continue
            try:
                approve(reg, by=request.user)
                done += 1
            except RegistrationError as exc:
                problems.append(f"{reg.reference} ({reg.name}): {exc}")
        if done:
            messages.success(request, _("%(n)s registration(s) approved. Free ones got their pass; paid ones were "
                                        "emailed a link to pay.") % {"n": done})
        for problem in problems:
            messages.error(request, problem)
        if not done and not problems:
            messages.info(request, _("Nothing to approve: only registrations waiting for review can be approved."))

    def _reject(self, request, registrations):
        done = sum(1 for reg in registrations if reject(reg, by=request.user))
        if done:
            messages.success(request, _("%(n)s registration(s) rejected and emailed.") % {"n": done})
        else:
            messages.info(request, _("Nothing to reject. Confirmed (paid) registrations are cancelled by refunding "
                                     "their order."))

    @action(description=_("Approve selected"), permissions=["change"])
    def approve_selected(self, request, queryset):
        self._approve(request, queryset.select_related("ticket_type"))

    @action(description=_("Reject selected"), permissions=["change"])
    def reject_selected(self, request, queryset):
        self._reject(request, queryset)

    @action(description=_("Save and approve"), permissions=["review"])
    def save_and_approve(self, request, obj):
        self._approve(request, Registration.objects.filter(pk=obj.pk).select_related("ticket_type"))

    @action(description=_("Save and reject"), permissions=["review"])
    def save_and_reject(self, request, obj):
        self._reject(request, Registration.objects.filter(pk=obj.pk))

    @action(description=_("View as the person sees it"), url_path="view-on-site", icon="open_in_new")
    def detail_view_on_site(self, request, object_id):
        return redirect(Registration.objects.get(pk=object_id).get_absolute_url())

    # --- export --------------------------------------------------------------------------
    @action(description=_("Export answers to CSV (opens in Excel)"))
    def export_answers(self, request, queryset):
        registrations = list(queryset.select_related("event", "ticket_type", "order").order_by("event_id", "created_at"))
        columns = answer_columns(registrations)
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = (f'attachment; filename="nexopay-registrations-'
                                           f'{timezone.localdate():%Y-%m-%d}.csv"')
        response.write("﻿")  # BOM: Excel then reads Bangla correctly
        writer = csv.writer(response)
        writer.writerow([str(_("Reference")), str(_("Event")), str(_("Option")), str(_("Status")), str(_("Name")),
                         str(_("Email")), str(_("Mobile number")), str(_("Registered at")), str(_("Payment"))]
                        + [tr(c.get("label")) for c in columns])
        for r in registrations:
            writer.writerow([csv_safe(v) for v in [
                r.reference, r.event.title, r.ticket_type.name, r.get_status_display(), r.name, r.email,
                r.phone, timezone.localtime(r.created_at).strftime("%Y-%m-%d %H:%M"),
                r.order.get_status_display() if r.order_id else "",
            ] + [answer_cell(r, c, file_url=file_link) for c in columns]])
        return response
