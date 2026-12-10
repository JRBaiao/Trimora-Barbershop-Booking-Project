"""Uploaded photos, prepared for the web.

Photos uploaded in the admin often come straight from a phone: several
megabytes, 4000+ pixels wide, sideways (rotation stored as metadata) and with
metadata such as the GPS position where they were taken. Every photo saved
through `OptimizedImageField` is therefore rotated upright, scaled down to at
most `max_edge` pixels, stripped of metadata and stored as WebP.
"""

from __future__ import annotations

import logging
from io import BytesIO
from pathlib import PurePath

from django.core.files.base import ContentFile
from django.db import models
from django.db.models.fields.files import ImageFieldFile
from PIL import Image, ImageOps, UnidentifiedImageError

logger = logging.getLogger("trimora")

DEFAULT_MAX_EDGE = 1600
WEBP_QUALITY = 82


def optimize_image(content, max_edge: int = DEFAULT_MAX_EDGE) -> ContentFile | None:
    """Return an upright, metadata-free WebP copy at most `max_edge` px, or None if unreadable."""
    try:
        content.seek(0)
        with Image.open(content) as original:
            image = ImageOps.exif_transpose(original)
            icc_profile = original.info.get("icc_profile")
            has_alpha = image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info)
            image = image.convert("RGBA" if has_alpha else "RGB")
            image.thumbnail((max_edge, max_edge), Image.LANCZOS)
            buffer = BytesIO()
            # No `exif=`: metadata (camera, GPS position, …) is dropped. The colour
            # profile is kept so photos from wide-gamut phone cameras look right.
            image.save(buffer, "WEBP", quality=WEBP_QUALITY, method=6, icc_profile=icc_profile)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        logger.warning("Could not optimise an uploaded image; storing it unchanged.")
        return None
    finally:
        content.seek(0)
    return ContentFile(buffer.getvalue())


def needs_optimizing(file, max_edge: int = DEFAULT_MAX_EDGE) -> bool:
    """True if a stored image is not yet a metadata-free WebP within the size limit."""
    try:
        file.seek(0)
        with Image.open(file) as image:
            return image.format != "WEBP" or max(image.size) > max_edge or bool(image.getexif())
    except (UnidentifiedImageError, OSError, ValueError):
        return False
    finally:
        file.seek(0)


class OptimizedImageFieldFile(ImageFieldFile):
    def save(self, name, content, save=True):
        optimized = optimize_image(content, self.field.max_edge)
        if optimized is not None:
            name = str(PurePath(name).with_suffix(".webp"))
            content = optimized
        super().save(name, content, save)


class OptimizedImageField(models.ImageField):
    """An ImageField that stores every new image web-optimised (see module docstring)."""

    attr_class = OptimizedImageFieldFile

    def __init__(self, *args, max_edge: int = DEFAULT_MAX_EDGE, **kwargs):
        self.max_edge = max_edge
        super().__init__(*args, **kwargs)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        if self.max_edge != DEFAULT_MAX_EDGE:
            kwargs["max_edge"] = self.max_edge
        return name, path, args, kwargs
