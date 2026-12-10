"""Create the default staff roles after migrations.

Staff accounts can be put in the "Front desk" group to manage the daily
schedule without being able to change prices, users or business settings.

Barbers' own accounts go in the "Barber" group: they can look at their own
appointments (who is coming, and when) and nothing else. Which appointments
they see is narrowed in the appointment admin (apps.scheduling.staff).
"""

from django.db.models.signals import post_migrate
from django.dispatch import receiver

FRONT_DESK_GROUP = "Front desk"
BARBER_GROUP = "Barber"

STAFF_ROLES = {
    FRONT_DESK_GROUP: {
        "scheduling": {
            "appointment": ["view", "add", "change"],
            "blockedtimeslot": ["view", "add", "change", "delete"],
            "workinghours": ["view", "add", "change"],
        },
        "catalog": {"service": ["view"], "barber": ["view"]},
        "core": {"businesssettings": ["view"], "openinghours": ["view"]},
    },
    BARBER_GROUP: {
        "scheduling": {"appointment": ["view"]},
    },
}
ROLE_APP_LABELS = {label for role in STAFF_ROLES.values() for label in role}


@receiver(post_migrate)
def ensure_staff_roles(sender, app_config=None, using="default", apps=None, **kwargs):
    # post_migrate fires once per app that has models; this is idempotent.
    if app_config is None or app_config.label not in ROLE_APP_LABELS:
        return

    from django.apps import apps as global_apps
    from django.contrib.auth.management import create_permissions
    from django.contrib.auth.models import Group, Permission

    # Don't depend on signal receiver order: make sure the permissions exist.
    for label in ROLE_APP_LABELS:
        create_permissions(
            global_apps.get_app_config(label), verbosity=0, using=using, apps=apps or global_apps
        )

    available = {
        (perm.content_type.app_label, perm.codename): perm
        for perm in Permission.objects.select_related("content_type").filter(
            content_type__app_label__in=ROLE_APP_LABELS
        )
    }
    for name, role in STAFF_ROLES.items():
        group, _ = Group.objects.get_or_create(name=name)
        wanted = [
            available[(app_label, f"{action}_{model}")]
            for app_label, models in role.items()
            for model, actions in models.items()
            for action in actions
            if (app_label, f"{action}_{model}") in available
        ]
        group.permissions.add(*wanted)
