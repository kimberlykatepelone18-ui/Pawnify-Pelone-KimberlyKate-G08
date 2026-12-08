from django.urls import path
from . import views

urlpatterns = [
    path('items/', views.item_list, name='item_list'),
    path('items/new/', views.item_create, name='item_create'),
    path('items/<int:pk>/', views.item_detail, name='item_detail'),
    path('items/<int:pk>/edit/', views.item_update, name='item_update'),
    path('items/<int:pk>/delete/', views.item_delete, name='item_delete'),
    path('items/<int:item_pk>/loan/', views.loan_create, name='loan_create'),
    path('loans/', views.loan_list, name='loan_list'),
    path('loans/<int:pk>/', views.loan_detail, name='loan_detail'),
    path('loans/<int:pk>/edit/', views.loan_update, name='loan_update'),
    path('loans/<int:pk>/cancel/', views.loan_delete, name='loan_delete'),
    path('loans/<int:loan_pk>/pay/', views.payment_create, name='payment_create'),
    path('payments/', views.payment_list, name='payment_list'),
]