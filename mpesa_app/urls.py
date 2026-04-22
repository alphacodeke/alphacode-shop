from django.urls import path
from . import views

urlpatterns = [
    path('', views.IndexView.as_view(), name='index'),
    path('api/stk-push/', views.InitiateSTKPushView.as_view(), name='stk_push'),
    path('api/mpesa/callback/', views.MpesaCallbackView.as_view(), name='mpesa_callback'),
    path('api/transaction/<uuid:transaction_id>/', views.check_transaction_status, name='transaction_status'),
    path('api/transactions/', views.get_transactions, name='get_transactions'),
]