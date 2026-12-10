from datetime import timedelta

from django.db.models import Q
from django.utils import timezone
from django.utils.text import slugify

from .models import Event

# Events without an explicit end are treated as over this long after they start.
DEFAULT_DURATION = timedelta(hours=6)


def unique_event_slug(text: str, exclude_pk=None) -> str:
    """A free web address made from `text` (usually the English title): "dhaka-food-fest", or
    "dhaka-food-fest-2" when that one is taken by another event."""
    base = slugify(text or "")[:200].strip("-") or "event"
    taken = Event.objects.filter(slug__startswith=base)
    if exclude_pk:
        taken = taken.exclude(pk=exclude_pk)
    taken = set(taken.values_list("slug", flat=True))
    slug, n = base, 2
    while slug in taken:
        slug, n = f"{base}-{n}", n + 1
    return slug


def advance_event_statuses() -> dict:
    """Open sales at sales_start_at and close events once they are over. Run from cron."""
    now = timezone.now()
    opened = 0
    for event in Event.objects.filter(status=Event.Status.COMING_SOON, sales_start_at__isnull=False, sales_start_at__lte=now):
        event.status = Event.Status.ON_SALE
        event.save(update_fields=["status", "updated_at"])
        event.refresh_sold_out_status()
        opened += 1

    over = Q(ends_at__isnull=False, ends_at__lt=now) | Q(ends_at__isnull=True, starts_at__lt=now - DEFAULT_DURATION)
    ended = 0
    for event in Event.objects.filter(over, status__in=(Event.Status.COMING_SOON, Event.Status.ON_SALE, Event.Status.SOLD_OUT)):
        event.status = Event.Status.ENDED
        event.save(update_fields=["status", "updated_at"])
        ended += 1
    return {"opened": opened, "ended": ended}
