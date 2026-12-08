from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import render, redirect
from django.urls import reverse

from pawns.models import Loan, PawnedItem, Payment

from .decorators import role_required
from .forms import ProfileUpdateForm, RegistrationForm
from .models import User

def register(request):
    if request.user.is_authenticated:
        return redirect(request.user.get_dashboard_url())
    form = RegistrationForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            messages.success(request, 'Account created! You can now log in.')
            return redirect('login')
        messages.error(request, 'Please correct the errors below.')
    return render(request, 'accounts/register.html', {'form': form})


class CustomLoginView(LoginView):
    template_name = 'accounts/login.html'
    redirect_authenticated_user = True

    def form_valid(self, form):
        user = form.get_user()
        messages.success(self.request, f'Welcome back, {user.first_name or user.username}!')
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, 'Invalid username or password.')
        return super().form_invalid(form)

    def get_success_url(self):
        return reverse(self.request.user.get_dashboard_url())


@login_required
def dashboard_redirect(request):
    return redirect(request.user.get_dashboard_url())


def _item_breakdown(queryset):
    total = queryset.count()
    appraised = queryset.filter(status=PawnedItem.Status.APPRAISED).count()
    pawned = queryset.filter(status=PawnedItem.Status.PAWNED).count()
    redeemed = queryset.filter(status=PawnedItem.Status.REDEEMED).count()
    pct = lambda n: round((n / total) * 100, 1) if total else 0
    return {
        'total': total,
        'appraised': appraised,
        'pawned': pawned,
        'redeemed': redeemed,
        'appraised_pct': pct(appraised),
        'pawned_pct': pct(pawned),
        'redeemed_pct': pct(redeemed),
    }


@role_required(User.Role.ADMIN)
def admin_dashboard(request):
    items = PawnedItem.objects.all()
    active_loans = Loan.objects.filter(status=Loan.Status.ACTIVE).select_related('item', 'item__customer')
    overdue_count = sum(1 for loan in active_loans if loan.is_overdue)
    return render(request, 'dashboards/admin.html', {
        'breakdown': _item_breakdown(items),
        'active_loans_count': active_loans.count(),
        'overdue_loans_count': overdue_count,
        'payments_count': Payment.objects.count(),
        'recent_loans': Loan.objects.select_related('item', 'item__customer')[:5],
    })


@role_required(User.Role.APPRAISER)
def appraiser_dashboard(request):
    items = PawnedItem.objects.filter(appraised_by=request.user).select_related('customer')
    return render(request, 'dashboards/appraiser.html', {
        'breakdown': _item_breakdown(items),
        'recent_items': items[:5],
    })


@role_required(User.Role.CASHIER)
def cashier_dashboard(request):
    ready_items_count = PawnedItem.objects.filter(status=PawnedItem.Status.APPRAISED).count()
    active_loans = Loan.objects.filter(status=Loan.Status.ACTIVE).select_related('item', 'item__customer')
    overdue_count = sum(1 for loan in active_loans if loan.is_overdue)
    return render(request, 'dashboards/cashier.html', {
        'ready_items_count': ready_items_count,
        'active_loans_count': active_loans.count(),
        'overdue_loans_count': overdue_count,
        'payments_count': Payment.objects.count(),
        'active_loans': active_loans[:5],
    })


@role_required(User.Role.CUSTOMER)
def customer_dashboard(request):
    items = PawnedItem.objects.filter(customer=request.user)
    active_loans = Loan.objects.filter(
        item__customer=request.user, status=Loan.Status.ACTIVE
    ).select_related('item')
    payments_count = Payment.objects.filter(loan__item__customer=request.user).count()
    return render(request, 'dashboards/customer.html', {
        'breakdown': _item_breakdown(items),
        'active_loans_count': active_loans.count(),
        'payments_count': payments_count,
        'active_loans': active_loans[:5],
    })


@login_required
def profile(request):
    return render(request, 'accounts/profile.html', {'profile_user': request.user})


@login_required
def edit_profile(request):
    form = ProfileUpdateForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile updated successfully.')
            return redirect('profile')
        messages.error(request, 'Please correct the errors below.')
    return render(request, 'accounts/edit_profile.html', {'form': form})