from datetime import date
from decimal import Decimal

from django.test import TestCase

from accounts.models import User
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
