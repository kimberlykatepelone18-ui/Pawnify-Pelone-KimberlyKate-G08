from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from accounts.decorators import role_required
from accounts.models import User
from .forms import LoanForm, PawnedItemForm, PaymentForm
from .models import Loan, PawnedItem, max_loan_for, Payment


Role = User.Role

def paginate(request, queryset, per_page=10):
    return Paginator(queryset, per_page).get_page(request.GET.get('page'))



def visible_items(user):
    """Each role only sees the items it is allowed to see."""
    items = PawnedItem.objects.select_related('customer', 'appraised_by')
    if user.role in (Role.ADMIN, Role.CASHIER):
        return items
    if user.role == Role.APPRAISER:
        return items.filter(appraised_by=user)
    return items.filter(customer=user)


def can_edit_item(user, item):
    if item.status != PawnedItem.Status.APPRAISED:
        return False
    return user.role == Role.ADMIN or (
        user.role == Role.APPRAISER and item.appraised_by_id == user.id)


@login_required
def item_list(request):
    items = visible_items(request.user)
    status = request.GET.get('status', '')
    if status in PawnedItem.Status.values:
        items = items.filter(status=status)
    else:
        status = ''
    page_obj = paginate(request, items)
    return render(request, 'pawns/item_list.html', {
        'items': page_obj,
        'page_obj': page_obj,
        'status_choices': PawnedItem.Status.choices,
        'current_status': status,
    })
@role_required(Role.APPRAISER, Role.ADMIN)
def item_create(request):
    form = PawnedItemForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            item = form.save(commit=False)
            item.appraised_by = request.user
            item.save()
            messages.success(request, f'"{item.name}" was appraised and saved.')
            return redirect('item_detail', pk=item.pk)
        messages.error(request, 'Please correct the errors below.')
    return render(request, 'pawns/form.html', {
        'form': form, 'title': 'Appraise an item',
        'submit_label': 'Save appraisal', 'cancel_url': reverse('item_list')})


@login_required
def item_detail(request, pk):
    item = get_object_or_404(visible_items(request.user), pk=pk)
    can_release = (request.user.role in (Role.CASHIER, Role.ADMIN)
                   and item.status == PawnedItem.Status.APPRAISED)
    return render(request, 'pawns/item_detail.html', {
        'item': item,
        'can_edit': can_edit_item(request.user, item),
        'can_release': can_release})


@role_required(Role.APPRAISER, Role.ADMIN)
def item_update(request, pk):
    item = get_object_or_404(visible_items(request.user), pk=pk)
    if not can_edit_item(request.user, item):
        messages.error(request, 'This item already has a loan and can no longer be edited.')
        return redirect('item_detail', pk=pk)
    form = PawnedItemForm(request.POST or None, instance=item)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            messages.success(request, 'Appraisal updated.')
            return redirect('item_detail', pk=pk)
        messages.error(request, 'Please correct the errors below.')
    return render(request, 'pawns/form.html', {
        'form': form, 'title': 'Edit appraisal', 'submit_label': 'Save changes',
        'cancel_url': reverse('item_detail', args=[pk])})


@role_required(Role.APPRAISER, Role.ADMIN)
def item_delete(request, pk):
    item = get_object_or_404(visible_items(request.user), pk=pk)
    if not can_edit_item(request.user, item):
        messages.error(request, 'This item already has a loan and cannot be deleted.')
        return redirect('item_detail', pk=pk)
    if request.method == 'POST':
        name = item.name
        try:
            item.delete()
        except ProtectedError:
            messages.error(request, 'This item has a loan and cannot be deleted.')
            return redirect('item_detail', pk=pk)
        messages.success(request, f'"{name}" was deleted.')
        return redirect('item_list')
    return render(request, 'pawns/confirm_delete.html', {
        'heading': 'Delete this appraisal?',
        'message': f'"{item.name}" will be permanently removed.',
        'confirm_label': 'Delete appraisal',
        'cancel_url': reverse('item_detail', args=[pk])})

def visible_loans(user):
    loans = Loan.objects.select_related(
    'item', 'item__customer', 'released_by', 'payment', 'payment__received_by')
    if user.role in (Role.ADMIN, Role.CASHIER):
        return loans
    return loans.filter(item__customer=user)


@role_required(Role.CASHIER, Role.ADMIN, Role.CUSTOMER)
def loan_list(request):
    loans = visible_loans(request.user)
    status = request.GET.get('status')
    if status in (Loan.Status.ACTIVE, Loan.Status.PAID):
        loans = loans.filter(status=status)
    page_obj = paginate(request, loans)
    return render(request, 'pawns/loan_list.html', {
        'loans': page_obj,
        'page_obj': page_obj,
    })


@role_required(Role.CASHIER, Role.ADMIN)
def loan_create(request, item_pk):
    item = get_object_or_404(PawnedItem, pk=item_pk)
    if item.status != PawnedItem.Status.APPRAISED:
        messages.error(request, 'A loan has already been released for this item.')
        return redirect('item_detail', pk=item.pk)
    form = LoanForm(request.POST or None, item=item)
    if request.method == 'POST':
        if form.is_valid():
            with transaction.atomic():
                loan = form.save(commit=False)
                locked = PawnedItem.objects.select_for_update().get(pk=item.pk)
                if locked.status != PawnedItem.Status.APPRAISED:
                    messages.error(request, 'A loan has already been released for this item.')
                    return redirect('item_detail', pk=item.pk)
                loan.item = locked
                loan.released_by = request.user
                loan.save()
                locked.status = PawnedItem.Status.PAWNED
                locked.save(update_fields=['status', 'updated_at'])
            messages.success(request, f'Loan #{loan.pk} released for "{item.name}".')
            return redirect('loan_detail', pk=loan.pk)
        messages.error(request, 'Please correct the errors below.')
    return render(request, 'pawns/form.html', {
        'form': form, 'item': item, 'max_loan': max_loan_for(item),
        'title': 'Release a loan', 'submit_label': 'Release loan',
        'cancel_url': reverse('item_detail', args=[item.pk])})


@role_required(Role.CASHIER, Role.ADMIN, Role.CUSTOMER)
def loan_detail(request, pk):
    loan = get_object_or_404(visible_loans(request.user), pk=pk)
    active = loan.status == Loan.Status.ACTIVE
    return render(request, 'pawns/loan_detail.html', {
        'loan': loan,
        'can_manage': request.user.role in (Role.CASHIER, Role.ADMIN) and active,
        'can_cancel': request.user.role == Role.ADMIN and active})


@role_required(Role.CASHIER, Role.ADMIN)
def loan_update(request, pk):
    loan = get_object_or_404(Loan, pk=pk)
    if loan.status != Loan.Status.ACTIVE:
        messages.error(request, 'Only active loans can be edited.')
        return redirect('loan_detail', pk=pk)
    form = LoanForm(request.POST or None, instance=loan, item=loan.item)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            messages.success(request, 'Loan updated.')
            return redirect('loan_detail', pk=pk)
        messages.error(request, 'Please correct the errors below.')
    return render(request, 'pawns/form.html', {
        'form': form, 'item': loan.item, 'max_loan': max_loan_for(loan.item),
        'title': f'Edit loan #{loan.pk}', 'submit_label': 'Save changes',
        'cancel_url': reverse('loan_detail', args=[pk])})


@role_required(Role.ADMIN)
@require_http_methods(['GET', 'POST'])
def loan_delete(request, pk):
    loan = get_object_or_404(Loan, pk=pk)
    if loan.status != Loan.Status.ACTIVE:
        messages.error(request, 'Only active loans can be cancelled.')
        return redirect('loan_detail', pk=pk)
    if request.method == 'POST':
        with transaction.atomic():
            item = loan.item
            loan.delete()
            item.status = PawnedItem.Status.APPRAISED
            item.save(update_fields=['status', 'updated_at'])
        messages.success(request, 'Loan cancelled. The item is ready for a new loan.')
        return redirect('item_detail', pk=item.pk)
    return render(request, 'pawns/confirm_delete.html', {
        'heading': 'Cancel this loan?',
        'message': f'Loan #{loan.pk} will be removed and "{loan.item.name}" goes back to Appraised.',
        'confirm_label': 'Cancel loan',
        'cancel_url': reverse('loan_detail', args=[pk])})
    
@role_required(Role.CASHIER, Role.ADMIN)
def payment_create(request, loan_pk):
    loan = get_object_or_404(
        Loan.objects.select_related('item', 'item__customer'), pk=loan_pk)
    if loan.status != Loan.Status.ACTIVE:
        messages.error(request, 'This loan has already been paid.')
        return redirect('loan_detail', pk=loan.pk)

    form = PaymentForm(request.POST or None, loan=loan)
    if request.method == 'POST':
        if form.is_valid():
            with transaction.atomic():
                locked = Loan.objects.select_for_update().select_related('item').get(pk=loan.pk)
                if locked.status != Loan.Status.ACTIVE:
                    messages.error(request, 'This loan has already been paid.')
                    return redirect('loan_detail', pk=loan.pk)
                payment = form.save(commit=False)
                payment.loan = locked
                payment.received_by = request.user
                payment.save()
                locked.status = Loan.Status.PAID
                locked.save(update_fields=['status'])
                locked.item.status = PawnedItem.Status.REDEEMED
                locked.item.save(update_fields=['status', 'updated_at'])
            messages.success(
                request,
                f'Payment recorded. Loan #{loan.pk} is now Paid and "{loan.item.name}" is Redeemed.')
            return redirect('loan_detail', pk=loan.pk)
        messages.error(request, 'Please correct the errors below.')

    return render(request, 'pawns/payment_form.html', {
        'form': form,
        'loan': loan,
        'cancel_url': reverse('loan_detail', args=[loan.pk]),
    })


@role_required(Role.CASHIER, Role.ADMIN, Role.CUSTOMER)
def payment_list(request):
    payments = Payment.objects.select_related(
        'loan', 'loan__item', 'loan__item__customer', 'received_by')
    active_loans = None
    if request.user.role in (Role.CASHIER, Role.ADMIN):
        active_loans = Loan.objects.filter(
            status=Loan.Status.ACTIVE).select_related('item', 'item__customer')
    else:
        payments = payments.filter(loan__item__customer=request.user)
    page_obj = paginate(request, payments)
    return render(request, 'pawns/payment_list.html', {
        'payments': page_obj,
        'page_obj': page_obj,
        'active_loans': active_loans,
    })