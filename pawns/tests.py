from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.models import User
from .forms import LoanForm
from .models import Loan, PawnedItem, max_loan_for


class LoanModelTests(TestCase):
    def setUp(self):
        self.appraiser = User.objects.create_user(
            username='appraiser', email='appraiser@example.com', password='test',
            role=User.Role.APPRAISER)
        self.customer = User.objects.create_user(
            username='customer', email='customer@example.com', password='test',
            role=User.Role.CUSTOMER)
        self.item = PawnedItem.objects.create(
            customer=self.customer,
            appraised_by=self.appraiser,
            name='Watch',
            description='Silver watch with a black leather strap.',
            condition='Good',
            estimated_value=Decimal('1000.00'),
        )

    def test_loan_calculations_and_maturity_date(self):
        loan = Loan(
            item=self.item,
            released_by=self.appraiser,
            principal=Decimal('700.00'),
            interest_rate=Decimal('5.00'),
            term_months=3,
            loan_date=date(2026, 1, 31),
        )

        self.assertEqual(max_loan_for(self.item), Decimal('700.00'))
        self.assertEqual(loan.interest_amount, Decimal('105.00'))
        self.assertEqual(loan.total_payable, Decimal('805.00'))
        self.assertEqual(loan.maturity_date, date(2026, 4, 30))

    def make_loan_form(self, loan_date, principal='700.00'):
        return LoanForm(data={
            'principal': principal,
            'interest_rate': '5.00',
            'term_months': '3',
            'loan_date': loan_date.isoformat(),
        }, item=self.item)

    def test_loan_form_rejects_principal_above_70_percent(self):
        appraised_on = timezone.localtime(self.item.created_at).date()
        form = self.make_loan_form(appraised_on, principal='700.01')

        self.assertFalse(form.is_valid())
        self.assertIn('principal', form.errors)
        self.assertEqual(Loan.objects.count(), 0)

    def test_loan_form_rejects_future_loan_date(self):
        future_date = timezone.localdate() + timedelta(days=1)
        form = self.make_loan_form(future_date)

        self.assertFalse(form.is_valid())
        self.assertIn('loan_date', form.errors)
        self.assertEqual(Loan.objects.count(), 0)

    def test_loan_form_rejects_date_before_appraisal(self):
        appraised_on = timezone.localtime(self.item.created_at).date()
        form = self.make_loan_form(appraised_on - timedelta(days=1))

        self.assertFalse(form.is_valid())
        self.assertIn('loan_date', form.errors)
        self.assertEqual(Loan.objects.count(), 0)

    def assert_loan_constraint_rejects(self, **overrides):
        values = {
            'principal': Decimal('100.00'),
            'interest_rate': Decimal('5.00'),
            'term_months': 3,
        }
        values.update(overrides)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Loan.objects.create(
                    item=self.item,
                    released_by=self.appraiser,
                    loan_date=timezone.localdate(),
                    **values,
                )

    def test_database_rejects_invalid_loan_values(self):
        for invalid_value in (
            {'principal': Decimal('0.00')},
            {'interest_rate': Decimal('10.01')},
            {'term_months': 5},
        ):
            with self.subTest(invalid_value=invalid_value):
                self.assert_loan_constraint_rejects(**invalid_value)

    def test_database_rejects_nonpositive_item_value(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PawnedItem.objects.create(
                    customer=self.customer,
                    appraised_by=self.appraiser,
                    name='Invalid item',
                    description='Description long enough for an item record.',
                    condition='Good',
                    estimated_value=Decimal('0.00'),
                )
