"""Which appointments a staff account may see in the admin.

Superusers and the front desk see every barber's appointments. A barber's own
account (in the Barber group, or linked to a barber profile) sees only that
barber's. A Barber-group account that is not linked to a barber yet sees
nothing rather than everything.
"""

from __future__ import annotations

from apps.catalog.models import Barber
from apps.core.signals import BARBER_GROUP, FRONT_DESK_GROUP


def own_schedule_only(user) -> bool:
    if not user.is_authenticated or user.is_superuser:
        return False
    cached = getattr(user, "_trimora_own_schedule_only", None)
    if cached is None:
        groups = set(user.groups.values_list("name", flat=True))
        cached = FRONT_DESK_GROUP not in groups and (
            BARBER_GROUP in groups or Barber.objects.filter(user=user).exists()
        )
        user._trimora_own_schedule_only = cached
    return cached


def barber_for(user) -> Barber | None:
    """The barber this account belongs to, if any."""
    if not user.is_authenticated:
        return None
    return Barber.objects.filter(user=user).first()
