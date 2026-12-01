from django import forms
from django.utils import timezone

from accounts.forms import BootstrapFormMixin
from accounts.models import User
from .models import Loan, PawnedItem, max_loan_for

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
        return loan_date