import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import translation
from django.utils.translation import gettext_noop
from django_tasks import task

logger = logging.getLogger(__name__)

SUBJECTS = {
    "received": gettext_noop("We received your registration for %(event)s"),
    "approved": gettext_noop("You're approved for %(event)s: complete your registration"),
    "rejected": gettext_noop("Your registration for %(event)s"),
}


@task()
def send_registration_email(registration_id: int, kind: str) -> None:
    """Tell a registrant what happened: received (waiting for review), approved (pay to finish)
    or not approved. A confirmed registration gets the usual ticket email with its pass."""
    from apps.cms.models import SiteSettings
    from apps.cms.sitetext import ensure_applied
    from apps.tickets.tasks import email_logo_url

    from .models import Registration

    ensure_applied()
    reg = Registration.objects.select_related("event", "ticket_type").get(pk=registration_id)
    if kind not in SUBJECTS:
        return
    with translation.override(reg.language):
        context = {
            "reg": reg, "event": reg.event, "kind": kind, "site_url": settings.SITE_URL,
            "sitecfg": SiteSettings.load(), "logo_url": email_logo_url(),
            "link": settings.SITE_URL + reg.get_absolute_url(), "rows": reg.answer_rows(reg.language),
        }
        subject = translation.gettext(SUBJECTS[kind]) % {"event": reg.event.title}
        message = EmailMultiAlternatives(subject, render_to_string("emails/registration.txt", context), to=[reg.email])
        message.attach_alternative(render_to_string("emails/registration.html", context), "text/html")
        message.send()
    logger.info("Registration email %s for %s sent to %s", kind, reg.reference, reg.email)
