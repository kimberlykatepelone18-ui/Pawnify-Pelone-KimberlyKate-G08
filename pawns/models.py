from django.db import models

# Create your models here.
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class PawnedItem(models.Model):
    class Category(models.TextChoices):
        JEWELRY = 'jewelry', 'Jewelry'
        GADGET = 'gadget', 'Gadget / Electronics'
        APPLIANCE = 'appliance', 'Appliance'
        WATCH = 'watch', 'Watch'
        OTHER = 'other', 'Other'

    class Status(models.TextChoices):
        APPRAISED = 'appraised', 'Appraised'
        PAWNED = 'pawned', 'Pawned'
        REDEEMED = 'redeemed', 'Redeemed'

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='pawned_items', limit_choices_to={'role': 'customer'})
    appraised_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='appraisals')
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.OTHER)
    description = models.TextField(help_text='Brand, model, serial number, size, etc.')
    condition = models.CharField(max_length=120, help_text='Example: Good, minor scratches')
    estimated_value = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal('1.00'))])
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.APPRAISED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} ({self.customer})'