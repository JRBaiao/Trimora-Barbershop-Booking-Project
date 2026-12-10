from decimal import Decimal

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from apps.core.images import OptimizedImageField
from apps.core.validators import RandomisedUploadPath, validate_image_file


class ActiveQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_active=True)


class Service(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(max_length=1000)
    price = models.DecimalField(
        "price (€)",
        max_digits=7,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    duration_minutes = models.PositiveSmallIntegerField(
        "duration (minutes)",
        validators=[MinValueValidator(5), MaxValueValidator(480)],
    )
    image = OptimizedImageField(
        upload_to=RandomisedUploadPath("services"),
        blank=True,
        validators=[validate_image_file],
        help_text="JPEG, PNG or WebP, max 5 MB. Landscape photos work best. Resized for the web automatically.",
    )
    is_featured = models.BooleanField("featured on homepage", default=False)
    display_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(
        "active",
        default=True,
        db_index=True,
        help_text="Inactive services are hidden from the website and cannot be booked.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ActiveQuerySet.as_manager()

    class Meta:
        ordering = ["display_order", "name"]
        constraints = [
            models.CheckConstraint(condition=Q(price__gte=0), name="service_price_non_negative"),
            models.CheckConstraint(condition=Q(duration_minutes__gt=0), name="service_duration_positive"),
        ]

    def __str__(self) -> str:
        return self.name


class Barber(models.Model):
    full_name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    title = models.CharField(max_length=80, default="Barber", help_text="e.g. Master Barber")
    bio = models.TextField("biography", max_length=2000)
    photo = OptimizedImageField(
        upload_to=RandomisedUploadPath("barbers"),
        blank=True,
        validators=[validate_image_file],
        help_text="JPEG, PNG or WebP, max 5 MB. Portrait (4:5) photos work best. Resized for the web automatically.",
    )
    years_experience = models.PositiveSmallIntegerField(
        "years of experience", default=0, validators=[MaxValueValidator(70)]
    )
    specialties = ArrayField(
        models.CharField(max_length=60),
        default=list,
        blank=True,
        size=10,
        help_text="Comma-separated, e.g. Skin fades, Hot towel shaves",
    )
    services = models.ManyToManyField(Service, related_name="barbers", blank=True)
    display_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(
        "active",
        default=True,
        db_index=True,
        help_text="Inactive barbers are hidden from the website and cannot be booked.",
    )
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="barber_profile",
        verbose_name="staff login",
        help_text=(
            "The account this barber signs in with to see their own schedule. Give it staff "
            "status and put it in the Barber group: it then sees only this barber's appointments."
        ),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ActiveQuerySet.as_manager()

    class Meta:
        ordering = ["display_order", "full_name"]

    def __str__(self) -> str:
        return self.full_name

    @property
    def first_name(self) -> str:
        return self.full_name.split(" ")[0]

    def offers(self, service: Service) -> bool:
        return self.services.filter(pk=service.pk).exists()
