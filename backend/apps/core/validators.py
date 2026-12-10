"""Reusable validators for uploads and customer input."""

from __future__ import annotations

import re
import uuid
import zoneinfo
from pathlib import PurePath

from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.utils.deconstruct import deconstructible

ALLOWED_IMAGE_EXTENSIONS = ("jpg", "jpeg", "png", "webp")
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000  # ~ 8000 x 5000

_PHONE_ALLOWED = re.compile(r"^\+?[0-9\s().\-/]{6,24}$")
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def validate_image_file(file) -> None:
    """Validate size, extension and real content of an uploaded image.

    The extension check alone is not trusted: the file is opened with Pillow to
    confirm it really is one of the allowed formats.
    """
    if file is None:
        return
    size = getattr(file, "size", 0) or 0
    if size > MAX_IMAGE_BYTES:
        raise ValidationError("Images must be 5 MB or smaller.", code="file_too_large")

    FileExtensionValidator(allowed_extensions=ALLOWED_IMAGE_EXTENSIONS)(file)

    from PIL import Image, UnidentifiedImageError

    try:
        position = file.tell() if hasattr(file, "tell") else 0
        file.seek(0)
        with Image.open(file) as image:
            image_format = image.format
            width, height = image.size
            image.verify()
        file.seek(position)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ValidationError("Upload a valid JPEG, PNG or WebP image.", code="invalid_image") from exc

    if image_format not in ALLOWED_IMAGE_FORMATS:
        raise ValidationError("Upload a valid JPEG, PNG or WebP image.", code="invalid_image")
    if width * height > MAX_IMAGE_PIXELS:
        raise ValidationError("This image's dimensions are too large.", code="image_too_large")


@deconstructible
class RandomisedUploadPath:
    """Store uploads under a random name so user-supplied file names never reach disk."""

    def __init__(self, folder: str):
        self.folder = folder

    def __call__(self, instance, filename: str) -> str:
        extension = PurePath(filename).suffix.lower()
        if extension.lstrip(".") not in ALLOWED_IMAGE_EXTENSIONS:
            extension = ".jpg"
        return f"{self.folder}/{uuid.uuid4().hex}{extension}"

    def __eq__(self, other) -> bool:
        return isinstance(other, RandomisedUploadPath) and other.folder == self.folder


def validate_timezone_name(value: str) -> None:
    try:
        zoneinfo.ZoneInfo(value)
    except (zoneinfo.ZoneInfoNotFoundError, ValueError) as exc:
        raise ValidationError(f"“{value}” is not a valid IANA timezone.") from exc


def validate_phone_number(value: str) -> str:
    """Accept common international formats and return a tidied version."""
    cleaned = " ".join(value.split())
    if not _PHONE_ALLOWED.match(cleaned):
        raise ValidationError("Enter a valid phone number, e.g. +32 470 12 34 56.")
    digits = re.sub(r"\D", "", cleaned)
    if not 6 <= len(digits) <= 15:
        raise ValidationError("Enter a valid phone number, e.g. +32 470 12 34 56.")
    return cleaned


def clean_free_text(value: str) -> str:
    """Strip control characters and surrounding whitespace from free text."""
    return _CONTROL_CHARS.sub("", value).strip()


def validate_person_name(value: str) -> str:
    cleaned = " ".join(clean_free_text(value).split())
    if len(cleaned) < 2:
        raise ValidationError("Please enter your full name.")
    if any(char in cleaned for char in "<>{}[]\\/@#$%^*=|~`"):
        raise ValidationError("Names may only contain letters, spaces, apostrophes and hyphens.")
    return cleaned
