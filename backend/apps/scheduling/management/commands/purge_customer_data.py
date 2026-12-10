"""Apply the data retention period (Business settings → Data retention days).

* Anonymises customer details on appointments that ended before it.
* Deletes customer accounts that nobody has logged in to for that long
  (accounts with an upcoming appointment are kept).

Run daily, e.g. from cron or a scheduled container:

    python manage.py purge_customer_data
    python manage.py purge_customer_data --dry-run
"""

from django.core.management.base import BaseCommand

from apps.accounts.privacy import inactive_customer_accounts
from apps.core.models import BusinessSettings
from apps.scheduling.privacy import anonymize_appointments, appointments_past_retention


class Command(BaseCommand):
    help = "Anonymise old appointments and delete unused customer accounts past the retention period."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Only report what would change.")

    def handle(self, *args, **options):
        days = BusinessSettings.load().data_retention_days
        appointments = appointments_past_retention()
        accounts = inactive_customer_accounts()
        if options["dry_run"]:
            self.stdout.write(f"{appointments.count()} appointment(s) older than {days} days would be anonymised.")
            self.stdout.write(f"{accounts.count()} customer account(s) unused for {days} days would be deleted.")
            return
        updated = anonymize_appointments(appointments)
        self.stdout.write(self.style.SUCCESS(f"Anonymised {updated} appointment(s) older than {days} days."))
        # Deleting the user also deletes its profile; its appointments stay, unlinked.
        deleted = accounts.count()
        accounts.delete()
        self.stdout.write(self.style.SUCCESS(f"Deleted {deleted} customer account(s) unused for {days} days."))
