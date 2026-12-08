from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.models import User
from .forms import LoanForm
from .models import Loan, PawnedItem, Payment, max_loan_for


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


PASSWORD = 'TestPass123!'


def make_user(username, role):
    return User.objects.create_user(
        username=username, email=f'{username}@example.com',
        password=PASSWORD, role=role)


class PawnsTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user('t_admin', User.Role.ADMIN)
        cls.appraiser = make_user('t_appraiser', User.Role.APPRAISER)
        cls.other_appraiser = make_user('t_appraiser2', User.Role.APPRAISER)
        cls.cashier = make_user('t_cashier', User.Role.CASHIER)
        cls.customer = make_user('t_customer', User.Role.CUSTOMER)
        cls.other_customer = make_user('t_customer2', User.Role.CUSTOMER)
        cls.item = PawnedItem.objects.create(
            customer=cls.customer, appraised_by=cls.appraiser, name='Gold Ring',
            category='jewelry', description='18K gold ring with small diamond',
            condition='Good', estimated_value=Decimal('10000.00'))

    def login(self, user):
        self.assertTrue(self.client.login(username=user.username, password=PASSWORD))

    def make_loan(self):
        loan = Loan.objects.create(
            item=self.item, released_by=self.cashier, principal=Decimal('5000.00'),
            interest_rate=Decimal('3.00'), term_months=2, loan_date=timezone.localdate())
        self.item.status = PawnedItem.Status.PAWNED
        self.item.save()
        return loan


class ItemTests(PawnsTestBase):
    def item_data(self, **overrides):
        data = {'customer': self.customer.pk, 'name': 'Silver Watch', 'category': 'watch',
                'description': 'Silver wristwatch with a leather strap',
                'condition': 'Good', 'estimated_value': '5000.00'}
        data.update(overrides)
        return data

    def test_item_list_requires_login(self):
        url = reverse('item_list')
        response = self.client.get(url)
        self.assertRedirects(response, f"{reverse('login')}?next={url}")

    def test_create_item_valid(self):
        self.login(self.appraiser)
        response = self.client.post(reverse('item_create'), self.item_data())
        item = PawnedItem.objects.get(name='Silver Watch')
        self.assertRedirects(response, reverse('item_detail', args=[item.pk]))
        self.assertEqual(item.appraised_by, self.appraiser)
        self.assertEqual(item.status, PawnedItem.Status.APPRAISED)

    def test_create_item_short_description_rejected(self):
        self.login(self.appraiser)
        response = self.client.post(reverse('item_create'), self.item_data(description='Gold'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'at least 10 characters')
        self.assertEqual(PawnedItem.objects.count(), 1)

    def test_create_item_negative_value_rejected(self):
        self.login(self.appraiser)
        response = self.client.post(reverse('item_create'), self.item_data(estimated_value='-50'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(PawnedItem.objects.count(), 1)

    def test_customer_cannot_create_item(self):
        self.login(self.customer)
        response = self.client.post(reverse('item_create'), self.item_data())
        self.assertRedirects(response, reverse('customer_dashboard'))
        self.assertEqual(PawnedItem.objects.count(), 1)

    def test_customer_cannot_view_another_customers_item(self):
        self.login(self.other_customer)
        response = self.client.get(reverse('item_detail', args=[self.item.pk]))
        self.assertEqual(response.status_code, 404)

    def test_appraiser_cannot_edit_another_appraisers_item(self):
        self.login(self.other_appraiser)
        response = self.client.post(
            reverse('item_update', args=[self.item.pk]), self.item_data(name='Hacked'))
        self.assertEqual(response.status_code, 404)
        self.item.refresh_from_db()
        self.assertEqual(self.item.name, 'Gold Ring')

    def test_customer_list_shows_only_own_items(self):
        PawnedItem.objects.create(
            customer=self.other_customer, appraised_by=self.appraiser, name='Secret Laptop',
            category='gadget', description='Laptop with 16GB RAM and 512GB SSD',
            condition='Good', estimated_value=Decimal('20000.00'))
        self.login(self.customer)
        response = self.client.get(reverse('item_list'))
        self.assertContains(response, 'Gold Ring')
        self.assertNotContains(response, 'Secret Laptop')

    def test_get_request_does_not_delete_item(self):
        self.login(self.appraiser)
        response = self.client.get(reverse('item_delete', args=[self.item.pk]))
        self.assertContains(response, 'Delete this appraisal?')
        self.assertTrue(PawnedItem.objects.filter(pk=self.item.pk).exists())

    def test_post_after_confirmation_deletes_item(self):
        self.login(self.appraiser)
        response = self.client.post(reverse('item_delete', args=[self.item.pk]))
        self.assertRedirects(response, reverse('item_list'))
        self.assertFalse(PawnedItem.objects.filter(pk=self.item.pk).exists())

    def test_unknown_item_id_shows_custom_404(self):
        self.login(self.admin)
        response = self.client.get(reverse('item_detail', args=[99999]))
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, '404.html')

    def test_item_list_is_paginated_and_bad_page_does_not_crash(self):
        for i in range(12):
            PawnedItem.objects.create(
                customer=self.customer, appraised_by=self.appraiser, name=f'Item {i}',
                category='other', description='Test item for pagination',
                condition='Good', estimated_value=Decimal('100.00'))
        self.login(self.admin)
        response = self.client.get(reverse('item_list'), {'page': 'abc'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['items']), 10)


class LoanTests(PawnsTestBase):
    def loan_data(self, **overrides):
        data = {'principal': '7000.00', 'interest_rate': '3.00', 'term_months': '2',
                'loan_date': timezone.localdate().isoformat()}
        data.update(overrides)
        return data

    def test_cashier_releases_loan_valid(self):
        self.login(self.cashier)
        response = self.client.post(reverse('loan_create', args=[self.item.pk]), self.loan_data())
        loan = Loan.objects.get(item=self.item)
        self.assertRedirects(response, reverse('loan_detail', args=[loan.pk]))
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, PawnedItem.Status.PAWNED)
        self.assertEqual(loan.released_by, self.cashier)
        month_index = loan.loan_date.month - 1 + loan.term_months
        expected_month = (loan.loan_date.year + month_index // 12, month_index % 12 + 1)
        self.assertEqual((loan.maturity_date.year, loan.maturity_date.month), expected_month)

    def test_loan_computes_interest_and_total(self):
        loan = self.make_loan()
        self.assertEqual(loan.interest_amount, Decimal('300.00'))
        self.assertEqual(loan.total_payable, Decimal('5300.00'))

    def test_loan_above_70_percent_rejected(self):
        self.login(self.cashier)
        response = self.client.post(
            reverse('loan_create', args=[self.item.pk]), self.loan_data(principal='7000.01'))
        self.assertContains(response, 'cannot be more than 70%')
        self.assertEqual(Loan.objects.count(), 0)

    def test_loan_with_future_date_rejected(self):
        tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()
        self.login(self.cashier)
        response = self.client.post(
            reverse('loan_create', args=[self.item.pk]), self.loan_data(loan_date=tomorrow))
        self.assertContains(response, 'cannot be in the future')
        self.assertEqual(Loan.objects.count(), 0)

    def test_loan_date_before_appraisal_rejected(self):
        yesterday = (timezone.localdate() - timedelta(days=1)).isoformat()
        self.login(self.cashier)
        response = self.client.post(
            reverse('loan_create', args=[self.item.pk]), self.loan_data(loan_date=yesterday))
        self.assertContains(response, 'earlier than the date the item was appraised')
        self.assertEqual(Loan.objects.count(), 0)

    def test_cannot_release_second_loan_for_same_item(self):
        self.make_loan()
        self.login(self.cashier)
        response = self.client.post(reverse('loan_create', args=[self.item.pk]), self.loan_data())
        self.assertRedirects(response, reverse('item_detail', args=[self.item.pk]))
        self.assertEqual(Loan.objects.count(), 1)

    def test_appraiser_cannot_open_loans(self):
        self.login(self.appraiser)
        response = self.client.get(reverse('loan_list'))
        self.assertRedirects(response, reverse('appraiser_dashboard'))

    def test_customer_cannot_view_another_customers_loan(self):
        loan = self.make_loan()
        self.login(self.other_customer)
        response = self.client.get(reverse('loan_detail', args=[loan.pk]))
        self.assertEqual(response.status_code, 404)

    def test_customer_can_view_own_loan(self):
        loan = self.make_loan()
        self.login(self.customer)
        response = self.client.get(reverse('loan_detail', args=[loan.pk]))
        self.assertEqual(response.status_code, 200)

    def test_cashier_cannot_cancel_loan(self):
        loan = self.make_loan()
        self.login(self.cashier)
        response = self.client.post(reverse('loan_delete', args=[loan.pk]))
        self.assertRedirects(response, reverse('cashier_dashboard'))
        self.assertTrue(Loan.objects.filter(pk=loan.pk).exists())

    def test_admin_cancels_loan_and_item_returns_to_appraised(self):
        loan = self.make_loan()
        self.login(self.admin)
        response = self.client.post(reverse('loan_delete', args=[loan.pk]))
        self.assertRedirects(response, reverse('item_detail', args=[self.item.pk]))
        self.assertFalse(Loan.objects.filter(pk=loan.pk).exists())
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, PawnedItem.Status.APPRAISED)

    def test_item_with_loan_cannot_be_deleted(self):
        self.make_loan()
        self.login(self.appraiser)
        response = self.client.post(reverse('item_delete', args=[self.item.pk]))
        self.assertRedirects(response, reverse('item_detail', args=[self.item.pk]))
        self.assertTrue(PawnedItem.objects.filter(pk=self.item.pk).exists())

    def test_loan_past_maturity_is_overdue(self):
        loan = Loan.objects.create(
            item=self.item, released_by=self.cashier, principal=Decimal('1000.00'),
            interest_rate=Decimal('3.00'), term_months=1,
            loan_date=timezone.localdate() - timedelta(days=90))
        self.assertTrue(loan.is_overdue)

    def test_database_rejects_negative_principal(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Loan.objects.create(
                    item=self.item, released_by=self.cashier, principal=Decimal('-5.00'),
                    interest_rate=Decimal('3.00'), term_months=1,
                    loan_date=timezone.localdate())


class PaymentTests(PawnsTestBase):
    def payment_data(self, loan, **overrides):
        data = {
            'amount': str(loan.total_payable),
            'payment_method': Payment.Method.CASH,
            'payment_date': timezone.localdate().isoformat(),
            'notes': '',
        }
        data.update(overrides)
        return data

    def test_cashier_and_admin_record_full_payment_and_redeem_item(self):
        for receiver in (self.cashier, self.admin):
            with self.subTest(role=receiver.role):
                item = PawnedItem.objects.create(
                    customer=self.customer, appraised_by=self.appraiser,
                    name=f'{receiver.role} payment test item', category='jewelry',
                    description='Test item for full-payment behavior',
                    condition='Good', estimated_value=Decimal('10000.00'),
                    status=PawnedItem.Status.PAWNED)
                loan = Loan.objects.create(
                    item=item, released_by=receiver, principal=Decimal('5000.00'),
                    interest_rate=Decimal('3.00'), term_months=2,
                    loan_date=timezone.localdate())

                self.login(receiver)
                response = self.client.post(
                    reverse('payment_create', args=[loan.pk]),
                    self.payment_data(loan))

                self.assertRedirects(response, reverse('loan_detail', args=[loan.pk]))
                payment = Payment.objects.get(loan=loan)
                self.assertEqual(payment.amount, loan.total_payable)
                self.assertEqual(payment.received_by, receiver)
                loan.refresh_from_db()
                item.refresh_from_db()
                self.assertEqual(loan.status, Loan.Status.PAID)
                self.assertEqual(item.status, PawnedItem.Status.REDEEMED)

    def test_partial_payment_is_rejected(self):
        loan = self.make_loan()
        self.login(self.cashier)

        response = self.client.post(
            reverse('payment_create', args=[loan.pk]),
            self.payment_data(loan, amount=str(loan.total_payable - Decimal('1.00'))))

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            'Partial payments are not allowed.',
            response.context['form'].errors['amount'][0])
        self.assertFalse(Payment.objects.filter(loan=loan).exists())
        loan.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(loan.status, Loan.Status.ACTIVE)
        self.assertEqual(self.item.status, PawnedItem.Status.PAWNED)

    def test_already_paid_loan_cannot_be_paid_again(self):
        loan = self.make_loan()
        self.login(self.cashier)
        url = reverse('payment_create', args=[loan.pk])
        self.client.post(url, self.payment_data(loan))

        response = self.client.post(url, self.payment_data(loan))

        self.assertRedirects(response, reverse('loan_detail', args=[loan.pk]))
        self.assertEqual(Payment.objects.filter(loan=loan).count(), 1)

    def test_customer_cannot_access_payment_create(self):
        loan = self.make_loan()
        self.login(self.customer)
        url = reverse('payment_create', args=[loan.pk])

        get_response = self.client.get(url)
        post_response = self.client.post(url, self.payment_data(loan))

        self.assertRedirects(get_response, reverse('customer_dashboard'))
        self.assertRedirects(post_response, reverse('customer_dashboard'))
        self.assertFalse(Payment.objects.filter(loan=loan).exists())

    def test_payment_list_shows_active_loans_to_cashier_and_own_payments_to_customer(self):
        loan = self.make_loan()
        self.login(self.cashier)
        cashier_response = self.client.get(reverse('payment_list'))
        self.assertContains(cashier_response, 'Record payment')

        Payment.objects.create(
            loan=loan, received_by=self.cashier, amount=loan.total_payable,
            payment_method=Payment.Method.CASH, payment_date=timezone.localdate())
        self.login(self.customer)
        customer_response = self.client.get(reverse('payment_list'))
        self.assertContains(customer_response, self.item.name)

        self.login(self.other_customer)
        other_response = self.client.get(reverse('payment_list'))
        self.assertNotContains(other_response, self.item.name)
