from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core.models import TimeStampedModel
from apps.core.utils import random_code

from .schema import answer_rows


def new_registration_reference() -> str:
    return f"REG{random_code(8)}"


def registration_file_path(instance, filename):
    """Namespaced by organizer and event, never by the uploaded name (claude.md conventions)."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
    return f"org/{instance.event.organizer_id}/event/{instance.event_id}/registrations/{random_code(16)}.{ext}"


def private_storage():
    from django.core.files.storage import storages

    return storages["private"]


class Registration(TimeStampedModel):
    """
    One person's answers to an event's registration form, for one option (a ticket type).

    Seats, fees, payment, the QR pass and refunds all come from the Order it leads to, exactly
    like a ticket purchase. Without review the Order is made at once; with review it is made
    when an admin approves (free options are then confirmed straight away, paid ones are asked
    to pay).
    """

    class Status(models.TextChoices):
        PENDING_REVIEW = "pending_review", _("Waiting for review")
        APPROVED = "approved", _("Awaiting payment")  # accepted (instantly, or by review); not paid yet
        CONFIRMED = "confirmed", _("Confirmed")
        REJECTED = "rejected", _("Not approved")
        CANCELLED = "cancelled", _("Cancelled")

    ACTIVE = (Status.PENDING_REVIEW, Status.APPROVED, Status.CONFIRMED)

    reference = models.CharField(
        _("reference"), max_length=20, unique=True, default=new_registration_reference, editable=False
    )
    event = models.ForeignKey("events.Event", on_delete=models.PROTECT, related_name="registrations",
                              verbose_name=_("event"))
    ticket_type = models.ForeignKey("events.TicketType", on_delete=models.PROTECT, related_name="registrations",
                                    verbose_name=_("option"))
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="registrations",
                             verbose_name=_("account"))
    order = models.OneToOneField("orders.Order", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="registration", verbose_name=_("order"))
    status = models.CharField(_("status"), max_length=20, choices=Status.choices, default=Status.PENDING_REVIEW,
                              db_index=True)

    name = models.CharField(_("name"), max_length=150)
    phone = models.CharField(_("mobile number"), max_length=16)
    email = models.EmailField(_("email"))
    language = models.CharField(max_length=5, default="en")

    answers = models.JSONField(_("answers"), default=dict, blank=True)
    questions = models.JSONField(default=list, blank=True, editable=False,
                                 help_text="The questions as they were when this person registered.")

    review_note = models.TextField(
        _("note to the person"), blank=True,
        help_text=_("Optional. Included in the email when you reject (or approve) this registration."),
    )
    reviewed_at = models.DateTimeField(_("reviewed"), null=True, blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+", verbose_name=_("reviewed by"))

    class Meta:
        verbose_name = _("registration")
        verbose_name_plural = _("registrations")
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["event", "status"])]

    def __str__(self):
        return self.reference

    def get_absolute_url(self):
        return reverse("registrations:detail", kwargs={"reference": self.reference})

    @property
    def is_paid_option(self) -> bool:
        return self.ticket_type.price > 0

    @property
    def needs_payment(self) -> bool:
        """Approved for a paid option, and no payment has gone through yet."""
        from apps.orders.models import Order

        if self.status != self.Status.APPROVED:
            return False
        return not (self.order_id and self.order.status in (Order.Status.PAID, Order.Status.PARTIALLY_REFUNDED))

    def answer_rows(self, lang=None):
        return answer_rows(self.questions, self.answers, lang)

    def mark_reviewed(self, status, by):
        self.status = status
        self.reviewed_at = timezone.now()
        self.reviewed_by = by if by and by.is_authenticated else None
