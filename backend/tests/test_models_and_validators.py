"""Upload validation, input validators, model rules and management commands."""

import io
import os
from io import StringIO

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from PIL import Image

from apps.catalog.models import Barber, Service
from apps.core.models import BusinessSettings
from apps.core.validators import (
    RandomisedUploadPath,
    validate_image_file,
    validate_person_name,
    validate_phone_number,
)
from apps.scheduling.models import REFERENCE_ALPHABET, Appointment, generate_reference


def image_upload(name="photo.png", fmt="PNG", size=(40, 40)):
    buffer = io.BytesIO()
    Image.new("RGB", size, "#c6a15b").save(buffer, format=fmt)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type=f"image/{fmt.lower()}")


# ------------------------------------------------------------- image uploads
def test_valid_images_are_accepted():
    validate_image_file(image_upload("a.png", "PNG"))
    validate_image_file(image_upload("b.jpg", "JPEG"))
    validate_image_file(image_upload("c.webp", "WEBP"))


def test_disguised_files_are_rejected():
    fake = SimpleUploadedFile("photo.jpg", b"<?php system($_GET['c']); ?>", content_type="image/jpeg")
    with pytest.raises(ValidationError):
        validate_image_file(fake)


def test_disallowed_extensions_are_rejected():
    with pytest.raises(ValidationError):
        validate_image_file(image_upload("photo.svg", "PNG"))


def test_disallowed_image_formats_are_rejected():
    with pytest.raises(ValidationError):
        validate_image_file(image_upload("photo.png", "GIF"))


def test_oversized_uploads_are_rejected():
    big = SimpleUploadedFile("big.jpg", b"0" * (5 * 1024 * 1024 + 1), content_type="image/jpeg")
    with pytest.raises(ValidationError) as exc:
        validate_image_file(big)
    assert "5 MB" in str(exc.value)


def test_uploads_get_random_file_names():
    path = RandomisedUploadPath("barbers")(None, "../../etc/My Photo.PNG")
    folder, filename = path.split("/")
    assert folder == "barbers"
    assert filename.endswith(".png") and len(filename) == 36
    assert ".." not in path
    assert RandomisedUploadPath("x")(None, "evil.php").endswith(".jpg")


@pytest.mark.django_db
def test_model_full_clean_validates_images():
    service = Service(name="Test", slug="test", description="d", price=10, duration_minutes=30)
    service.image = SimpleUploadedFile("x.jpg", b"not an image", content_type="image/jpeg")
    with pytest.raises(ValidationError) as exc:
        service.full_clean()
    assert "image" in exc.value.message_dict


# ------------------------------------------------------------ customer input
@pytest.mark.parametrize("value", ["+32 470 12 34 56", "0470123456", "+33 (0)1 23 45 67 89", "02/123.45.67"])
def test_valid_phone_numbers(value):
    assert validate_phone_number(value)


@pytest.mark.parametrize("value", ["abc", "12", "+32 470 12 34 56 78 90 12 34", "0470<script>"])
def test_invalid_phone_numbers(value):
    with pytest.raises(ValidationError):
        validate_phone_number(value)


@pytest.mark.parametrize("value", ["Jan Janssens", "Zoë D'Hondt", "Jean-Luc Van den Berghe", "  Ana   Silva  "])
def test_valid_names(value):
    assert validate_person_name(value) == " ".join(value.split())


@pytest.mark.parametrize("value", ["J", "<b>Bold</b>", "name@example.com", "   "])
def test_invalid_names(value):
    with pytest.raises(ValidationError):
        validate_person_name(value)


# ------------------------------------------------------------------- models
def test_booking_references_are_readable_and_unambiguous():
    references = {generate_reference() for _ in range(200)}
    assert len(references) == 200
    for reference in references:
        assert reference.startswith("TRM-") and len(reference) == 12
        assert set(reference[4:]) <= set(REFERENCE_ALPHABET)
        assert not set(reference[4:]) & set("0O1IL")


@pytest.mark.django_db
def test_business_settings_is_a_singleton():
    first = BusinessSettings.load()
    second = BusinessSettings(name="Another", address_line="x", postal_code="1", city="y", email="a@b.c", phone="1")
    second.save()
    assert BusinessSettings.objects.count() == 1
    assert first.pk == second.pk == 1


@pytest.mark.django_db
def test_invalid_timezone_is_rejected():
    settings_obj = BusinessSettings.load()
    settings_obj.timezone = "Mars/Olympus_Mons"
    with pytest.raises(ValidationError):
        settings_obj.full_clean()


# --------------------------------------------------------- management commands
@pytest.mark.django_db
def test_seed_demo_creates_consistent_data():
    call_command("seed_demo", "--no-images", stdout=StringIO())
    assert Service.objects.count() == 5
    assert set(Service.objects.values_list("name", "price", "duration_minutes")) == {
        ("Classic Haircut", 25, 30),
        ("Skin Fade", 30, 45),
        ("Beard Trim", 15, 20),
        ("Haircut and Beard", 40, 60),
        ("Premium Grooming", 65, 90),
    }
    assert Barber.objects.count() == 4
    assert Appointment.objects.exists()
    # Running it again is a no-op.
    out = StringIO()
    call_command("seed_demo", stdout=out)
    assert "skipping" in out.getvalue()
    assert Service.objects.count() == 5


@pytest.mark.django_db
def test_ensure_superuser(monkeypatch):
    from django.contrib.auth import get_user_model

    monkeypatch.setitem(os.environ, "DJANGO_SUPERUSER_USERNAME", "boss")
    monkeypatch.setitem(os.environ, "DJANGO_SUPERUSER_EMAIL", "boss@trimora.test")
    monkeypatch.setitem(os.environ, "DJANGO_SUPERUSER_PASSWORD", "a-Very-strong-passw0rd")
    call_command("ensure_superuser", stdout=StringIO())
    call_command("ensure_superuser", stdout=StringIO())  # idempotent
    user = get_user_model().objects.get(username="boss")
    assert user.is_superuser and user.is_staff


@pytest.mark.django_db
def test_ensure_superuser_rejects_weak_passwords_and_never_overwrites(monkeypatch):
    from django.contrib.auth import get_user_model
    from django.core.management.base import CommandError

    monkeypatch.setitem(os.environ, "DJANGO_SUPERUSER_USERNAME", "boss")
    monkeypatch.setitem(os.environ, "DJANGO_SUPERUSER_PASSWORD", "short")
    with pytest.raises(CommandError, match="too weak"):
        call_command("ensure_superuser", stdout=StringIO())
    assert not get_user_model().objects.filter(username="boss").exists()

    get_user_model().objects.create_superuser("boss", "", "original-Strong-passw0rd")
    monkeypatch.setitem(os.environ, "DJANGO_SUPERUSER_PASSWORD", "another-Strong-passw0rd")
    call_command("ensure_superuser", stdout=StringIO())
    assert get_user_model().objects.get(username="boss").check_password("original-Strong-passw0rd")


@pytest.mark.django_db
def test_wait_for_db_returns_when_database_is_up():
    out = StringIO()
    call_command("wait_for_db", "--timeout", "1", stdout=out)
    assert "Database is ready" in out.getvalue()


# ------------------------------------------------------------ photo optimisation
@pytest.fixture
def media_root(settings, tmp_path):
    """Keep test uploads out of the real media folder."""
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def phone_photo(size=(3000, 2000)):
    """A JPEG like a phone camera makes: stored sideways, with an orientation tag and metadata."""
    from io import BytesIO

    from PIL import Image

    image = Image.new("RGB", size, (180, 40, 40))
    exif = Image.Exif()
    exif[0x0112] = 6  # Orientation: rotate 90° clockwise to display
    exif[0x010F] = "PhoneMaker"  # Make
    exif[0x0110] = "Model X"  # Model
    buffer = BytesIO()
    image.save(buffer, "JPEG", exif=exif, quality=90)
    return SimpleUploadedFile("IMG_1234.jpg", buffer.getvalue(), content_type="image/jpeg")


@pytest.mark.django_db
def test_uploaded_photos_are_rotated_resized_and_stripped(media_root, haircut):
    from PIL import Image

    haircut.image = phone_photo()
    haircut.save()
    haircut.refresh_from_db()

    assert haircut.image.name.startswith("services/") and haircut.image.name.endswith(".webp")
    with Image.open(haircut.image.path) as stored:
        assert stored.format == "WEBP"
        width, height = stored.size
        assert height == 1600 and width < height  # upright (portrait) and scaled down
        assert not stored.getexif()  # camera metadata removed


@pytest.mark.django_db
def test_small_transparent_images_keep_their_size_and_transparency(media_root, barber):
    from io import BytesIO

    from PIL import Image

    buffer = BytesIO()
    Image.new("RGBA", (300, 200), (0, 0, 0, 0)).save(buffer, "PNG")
    barber.photo = SimpleUploadedFile("cutout.png", buffer.getvalue(), content_type="image/png")
    barber.save()

    with Image.open(barber.photo.path) as stored:
        assert stored.size == (300, 200)
        assert stored.mode == "RGBA"


@pytest.mark.django_db
def test_optimize_media_converts_photos_stored_before_optimisation(media_root, haircut):
    from django.core.files.base import ContentFile
    from django.core.files.storage import default_storage

    from apps.catalog.models import Service

    legacy = default_storage.save("services/legacy.jpg", ContentFile(phone_photo().read()))
    Service.objects.filter(pk=haircut.pk).update(image=legacy)

    out = StringIO()
    call_command("optimize_media", stdout=out)
    haircut.refresh_from_db()
    assert haircut.image.name.endswith(".webp")
    assert not default_storage.exists(legacy)  # the original is removed
    assert "1 photo(s) optimised" in out.getvalue()

    out = StringIO()
    call_command("optimize_media", stdout=out)  # idempotent
    assert "0 photo(s) optimised" in out.getvalue()
