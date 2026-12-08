from django import forms
from django.utils import timezone

from accounts.forms import BootstrapFormMixin
from accounts.models import User
from .models import Loan, PawnedItem, max_loan_for
from .models import Loan, PawnedItem, Payment, max_loan_for

class PawnedItemForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = PawnedItem
        fields = ('customer', 'name', 'category', 'description', 'condition', 'estimated_value')
        widgets = {'description': forms.Textarea(attrs={'rows': 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        customers = User.objects.filter(role=User.Role.CUSTOMER, is_active=True)
        self.fields['customer'].queryset = customers.order_by('first_name', 'username')
        self.fields['customer'].label_from_instance = (
            lambda u: f'{u.get_full_name() or u.username} ({u.username})')
        self.fields['customer'].empty_label = 'Select a customer'

    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        if len(name) < 2:
            raise forms.ValidationError('Enter the item name.')
        return name

    def clean_description(self):
        description = self.cleaned_data['description'].strip()
        if len(description) < 10:
            raise forms.ValidationError(
                'Describe the item in at least 10 characters so it can be identified later.')
        return description

class LoanForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Loan
        fields = ('principal', 'interest_rate', 'term_months', 'loan_date')
        widgets = {'loan_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d')}

    def __init__(self, *args, item, **kwargs):
        super().__init__(*args, **kwargs)
        self.item = item

    def clean_principal(self):
        principal = self.cleaned_data['principal']
        maximum = max_loan_for(self.item)
        if principal > maximum:
            raise forms.ValidationError(
                f'The loan cannot be more than 70% of the appraised value (maximum ₱{maximum:,.2f}).')
        return principal

    def clean_loan_date(self):
        loan_date = self.cleaned_data['loan_date']
        if loan_date > timezone.localdate():
            raise forms.ValidationError('The loan date cannot be in the future.')
        appraised_on = timezone.localtime(self.item.created_at).date()
        if loan_date < appraised_on:
            raise forms.ValidationError(
                'The loan date cannot be earlier than the date the item was appraised.')
        return loan_date

class PaymentForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Payment
        fields = ('amount', 'payment_method', 'payment_date', 'notes')
        widgets = {
            'payment_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
        }

    def __init__(self, *args, loan, **kwargs):
        super().__init__(*args, **kwargs)
        self.loan = loan
        self.fields['amount'].initial = loan.total_payable
        self.fields['payment_method'].initial = Payment.Method.CASH

    def clean_amount(self):
        amount = self.cleaned_data['amount']
        if amount != self.loan.total_payable:
            raise forms.ValidationError(
                f'Partial payments are not allowed. Full payoff is ₱{self.loan.total_payable:,.2f}.')
        return amount

    def clean_payment_date(self):
        payment_date = self.cleaned_data['payment_date']
        if payment_date > timezone.localdate():
            raise forms.ValidationError('The payment date cannot be in the future.')
        if payment_date < self.loan.loan_date:
            raise forms.ValidationError(
                'The payment date cannot be earlier than the loan date.')
        return payment_date