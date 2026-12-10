from django.contrib.admin.apps import AdminConfig


class TrimoraAdminConfig(AdminConfig):
    """Uses the hardened admin site (login throttling, branding)."""

    default_site = "apps.core.admin_site.TrimoraAdminSite"
