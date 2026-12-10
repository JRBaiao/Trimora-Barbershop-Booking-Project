"""Web-optimise service and barber photos stored before automatic optimisation.

New uploads are optimised when saved (see apps/core/images.py). This command
does the same for existing files: rotates them upright, scales them down,
strips metadata and converts them to WebP. Safe to run more than once.
"""

from pathlib import PurePath

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand

from apps.catalog.models import Barber, Service
from apps.core.images import needs_optimizing


class Command(BaseCommand):
    help = "Resize, rotate and strip metadata from existing service and barber photos."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Only report which photos would change.")

    def handle(self, *args, dry_run: bool, **options):
        changed = 0
        for model, field_name in ((Service, "image"), (Barber, "photo")):
            for obj in model.objects.exclude(**{field_name: ""}):
                field = getattr(obj, field_name)
                try:
                    with field.open("rb") as handle:
                        data = ContentFile(handle.read())
                except FileNotFoundError:
                    self.stderr.write(f"Missing file for {obj}: {field.name}")
                    continue
                if not needs_optimizing(data, field.field.max_edge):
                    continue
                changed += 1
                if dry_run:
                    self.stdout.write(f"Would optimise {obj}: {field.name}")
                    continue
                old_name, old_size = field.name, data.size
                field.save(PurePath(old_name).name, data, save=True)
                field.storage.delete(old_name)
                self.stdout.write(f"{obj}: {old_size // 1024} KB → {field.size // 1024} KB")
        verb = "would be optimised" if dry_run else "optimised"
        self.stdout.write(self.style.SUCCESS(f"{changed} photo(s) {verb}."))
