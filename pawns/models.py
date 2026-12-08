from django.db import models

# Create your models here.
import calendar
from datetime import date
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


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
        indexes = [models.Index(fields=['status'])]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(estimated_value__gt=0),
                name='item_estimated_value_positive'),
        ]

    def __str__(self):
        return f'{self.name} ({self.customer})'


def max_loan_for(item):
    return (item.estimated_value * Decimal('0.70')).quantize(
        Decimal('0.01'), rounding=ROUND_DOWN)


class Loan(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'active', 'Active'
        PAID = 'paid', 'Paid'

    item = models.OneToOneField(
        PawnedItem, on_delete=models.PROTECT, related_name='loan')
    released_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='released_loans')
    principal = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal('1.00'))])
    interest_rate = models.DecimalField(
        max_digits=5, decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
        help_text='Monthly interest rate in percent.')
    term_months = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1)])
    loan_date = models.DateField(default=timezone.localdate)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.ACTIVE)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(principal__gt=0),
                name='loan_principal_positive'),
            models.CheckConstraint(
                condition=models.Q(interest_rate__gte=0, interest_rate__lte=10),
                name='loan_interest_rate_range'),
            models.CheckConstraint(
                condition=models.Q(term_months__gte=1, term_months__lte=4),
                name='loan_term_range'),
        ]

    @property
    def interest_amount(self):
        amount = self.principal * self.interest_rate * self.term_months / 100
        return amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    @property
    def total_payable(self):
        return self.principal + self.interest_amount

    @property
    def maturity_date(self):
        month_index = self.loan_date.month - 1 + self.term_months
        year = self.loan_date.year + month_index // 12
        month = month_index % 12 + 1
        day = min(self.loan_date.day, calendar.monthrange(year, month)[1])
        return date(year, month, day)

    @property
    def is_overdue(self):
        return self.status == self.Status.ACTIVE and self.maturity_date < timezone.localdate()

    def __str__(self):
        return f'Loan #{self.pk} for {self.item.name}'

class Payment(models.Model):
    class Method(models.TextChoices):
        CASH = 'cash', 'Cash'

    loan = models.OneToOneField(
        Loan, on_delete=models.PROTECT, related_name='payment')
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='received_payments')
    amount = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal('1.00'))])
    payment_method = models.CharField(
        max_length=10, choices=Method.choices, default=Method.CASH)
    payment_date = models.DateField(default=timezone.localdate)
    notes = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0),
                name='payment_amount_positive'),
        ]

    def __str__(self):
        return f'Payment for Loan #{self.loan_id} (₱{self.amount:,.2f})'