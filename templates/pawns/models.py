from datetime import timedelta
from decimal import Decimal
from django.core.validators import MaxValueValidator
from django.db import models
from django.utils import timezone

MAX_LOAN_TO_VALUE = Decimal('0.70')   # a loan can be at most 70% of the appraised value


def max_loan_for(item):
    return (item.estimated_value * MAX_LOAN_TO_VALUE).quantize(Decimal('0.01'))


class Loan(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'active', 'Active'
        PAID = 'paid', 'Paid'

    item = models.OneToOneField(PawnedItem, on_delete=models.PROTECT, related_name='loan')
    released_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='released_loans')
    principal = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('1.00'))])
    interest_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('3.00'),
        validators=[MinValueValidator(Decimal('0')), MaxValueValidator(Decimal('10'))],
        help_text='Percent per month (0 to 10)')
    term_months = models.PositiveSmallIntegerField(
        default=1, validators=[MinValueValidator(1), MaxValueValidator(4)],
        help_text='Number of months (1 to 4)')
    loan_date = models.DateField(default=timezone.localdate)
    maturity_date = models.DateField(editable=False)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        self.maturity_date = self.loan_date + timedelta(days=30 * self.term_months)
        super().save(*args, **kwargs)

    @property
    def interest_amount(self):
        return (self.principal * self.interest_rate / 100 * self.term_months).quantize(Decimal('0.01'))

    @property
    def total_payable(self):
        return self.principal + self.interest_amount

    @property
    def is_overdue(self):
        return self.status == self.Status.ACTIVE and self.maturity_date < timezone.localdate()

    def __str__(self):
        return f'Loan #{self.pk} for {self.item.name}'