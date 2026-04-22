from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.utils.decorators import method_decorator
from django.views import View
import json
import logging
from .models import MpesaTransaction
from .mpesa_api import MpesaAPI
from datetime import datetime

logger = logging.getLogger(__name__)

class IndexView(View):
    """Render the main payment page"""
    
    def get(self, request):
        # Get recent transactions for display
        recent_transactions = MpesaTransaction.objects.all()[:10]
        context = {
            'recent_transactions': recent_transactions
        }
        return render(request, 'mpesa_app/index.html', context)


@method_decorator(csrf_exempt, name='dispatch')
class InitiateSTKPushView(View):
    """Handle STK push initiation"""
    
    def post(self, request):
        try:
            data = json.loads(request.body)
            phone_number = data.get('phone_number')
            amount = data.get('amount')
            
            if not phone_number or not amount:
                return JsonResponse({
                    'success': False,
                    'message': 'Phone number and amount are required'
                }, status=400)
            
            # Validate phone number format
            if not phone_number.startswith(('0', '254', '+254')):
                return JsonResponse({
                    'success': False,
                    'message': 'Invalid phone number format'
                }, status=400)
            
            # Validate amount
            try:
                amount_float = float(amount)
                if amount_float <= 0:
                    return JsonResponse({
                        'success': False,
                        'message': 'Amount must be greater than 0'
                    }, status=400)
            except ValueError:
                return JsonResponse({
                    'success': False,
                    'message': 'Invalid amount format'
                }, status=400)
            
            # Create transaction record
            transaction = MpesaTransaction.objects.create(
                phone_number=phone_number,
                amount=amount_float,
                account_reference='Alphacode Shop',
                transaction_desc='Payment for goods',
                status='pending'
            )
            
            # Initiate STK push
            result = MpesaAPI.stk_push(
                phone_number=phone_number,
                amount=amount_float,
                account_reference='Alphacode Shop',
                transaction_desc='Payment for goods'
            )
            
            if result['success']:
                # Update transaction with response data
                transaction.merchant_request_id = result.get('merchant_request_id')
                transaction.checkout_request_id = result.get('checkout_request_id')
                transaction.response_code = result.get('response_code')
                transaction.response_description = result.get('response_description')
                transaction.customer_message = result.get('customer_message')
                transaction.save()
                
                return JsonResponse({
                    'success': True,
                    'message': 'STK push sent successfully. Please check your phone.',
                    'transaction_id': str(transaction.id),
                    'data': result['data']
                })
            else:
                transaction.status = 'failed'
                transaction.response_description = result.get('message')
                transaction.save()
                
                return JsonResponse({
                    'success': False,
                    'message': result.get('message', 'Failed to initiate payment')
                }, status=500)
                
        except json.JSONDecodeError:
            return JsonResponse({
                'success': False,
                'message': 'Invalid JSON data'
            }, status=400)
        except Exception as e:
            logger.error(f"Error in STK push initiation: {str(e)}")
            return JsonResponse({
                'success': False,
                'message': 'An error occurred. Please try again.'
            }, status=500)


@method_decorator(csrf_exempt, name='dispatch')
class MpesaCallbackView(View):
    """Handle M-Pesa callback after payment"""
    
    def post(self, request):
        try:
            callback_data = json.loads(request.body)
            logger.info(f"Callback received: {callback_data}")
            
            # Extract callback information
            body = callback_data.get('Body', {})
            stk_callback = body.get('stkCallback', {})
            
            merchant_request_id = stk_callback.get('MerchantRequestID')
            checkout_request_id = stk_callback.get('CheckoutRequestID')
            result_code = stk_callback.get('ResultCode')
            result_desc = stk_callback.get('ResultDesc')
            
            # Find the transaction
            try:
                transaction = MpesaTransaction.objects.get(
                    checkout_request_id=checkout_request_id
                )
            except MpesaTransaction.DoesNotExist:
                logger.error(f"Transaction not found: {checkout_request_id}")
                return JsonResponse({
                    'ResultCode': 1,
                    'ResultDesc': 'Transaction not found'
                })
            
            # Update transaction details
            transaction.result_code = result_code
            transaction.result_desc = result_desc
            
            if result_code == 0:
                # Payment successful
                callback_metadata = stk_callback.get('CallbackMetadata', {})
                items = callback_metadata.get('Item', [])
                
                for item in items:
                    if item.get('Name') == 'Amount':
                        transaction.amount = float(item.get('Value', 0))
                    elif item.get('Name') == 'MpesaReceiptNumber':
                        transaction.mpesa_receipt_number = item.get('Value')
                    elif item.get('Name') == 'TransactionDate':
                        # Parse transaction date (format: YYYYMMDDHHMMSS)
                        date_str = str(item.get('Value'))
                        try:
                            transaction.transaction_date = datetime.strptime(
                                date_str, '%Y%m%d%H%M%S'
                            )
                        except:
                            pass
                    elif item.get('Name') == 'PhoneNumber':
                        transaction.phone_number = str(item.get('Value'))
                
                transaction.status = 'completed'
                transaction.save()
                
                logger.info(f"Payment completed: {transaction.mpesa_receipt_number}")
                
            else:
                # Payment failed or cancelled
                transaction.status = 'failed' if result_code != 1032 else 'cancelled'
                transaction.save()
                
                logger.info(f"Payment failed/cancelled: {result_desc}")
            
            # Return success response to Safaricom
            return JsonResponse({
                'ResultCode': 0,
                'ResultDesc': 'Callback processed successfully'
            })
            
        except json.JSONDecodeError:
            logger.error("Invalid JSON in callback")
            return JsonResponse({
                'ResultCode': 1,
                'ResultDesc': 'Invalid JSON'
            })
        except Exception as e:
            logger.error(f"Error processing callback: {str(e)}")
            return JsonResponse({
                'ResultCode': 1,
                'ResultDesc': f'Error: {str(e)}'
            })


@require_http_methods(["GET"])
def check_transaction_status(request, transaction_id):
    """Check the status of a transaction"""
    try:
        transaction = MpesaTransaction.objects.get(id=transaction_id)
        
        response_data = {
            'success': True,
            'status': transaction.status,
            'amount': float(transaction.amount),
            'phone_number': transaction.phone_number,
            'receipt_number': transaction.mpesa_receipt_number if transaction.status == 'completed' else None,
            'transaction_date': transaction.transaction_date.isoformat() if transaction.transaction_date else None,
            'message': transaction.customer_message or transaction.response_description
        }
        
        return JsonResponse(response_data)
        
    except MpesaTransaction.DoesNotExist:
        return JsonResponse({
            'success': False,
            'message': 'Transaction not found'
        }, status=404)


@require_http_methods(["GET"])
def get_transactions(request):
    """Get recent transactions"""
    try:
        limit = int(request.GET.get('limit', 10))
        transactions = MpesaTransaction.objects.all()[:limit]
        
        transaction_list = []
        for trans in transactions:
            transaction_list.append({
                'id': str(trans.id),
                'phone_number': trans.phone_number,
                'amount': float(trans.amount),
                'status': trans.status,
                'receipt_number': trans.mpesa_receipt_number,
                'created_at': trans.created_at.isoformat(),
                'transaction_date': trans.transaction_date.isoformat() if trans.transaction_date else None
            })
        
        return JsonResponse({
            'success': True,
            'transactions': transaction_list
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': str(e)
        }, status=500)