from django.shortcuts import render

# Create your views here.
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from accounts.decorators import role_required
from accounts.models import User
from .forms import PawnedItemForm
from .models import PawnedItem

Role = User.Role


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
    return render(request, 'pawns/item_list.html', {
        'items': items,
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
    return render(request, 'pawns/item_detail.html', {
        'item': item, 'can_edit': can_edit_item(request.user, item)})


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
        item.delete()
        messages.success(request, f'"{name}" was deleted.')
        return redirect('item_list')
    return render(request, 'pawns/confirm_delete.html', {
        'heading': 'Delete this appraisal?',
        'message': f'"{item.name}" will be permanently removed.',
        'confirm_label': 'Delete appraisal',
        'cancel_url': reverse('item_detail', args=[pk])})