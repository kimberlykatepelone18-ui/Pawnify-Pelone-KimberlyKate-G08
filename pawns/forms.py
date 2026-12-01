from django import forms

from accounts.forms import BootstrapFormMixin
from accounts.models import User
from .models import PawnedItem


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