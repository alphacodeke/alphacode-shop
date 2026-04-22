import requests
import json
import logging
from django.conf import settings
from .mpesa_credentials import MpesaCredentials
from datetime import datetime

logger = logging.getLogger(__name__)

class MpesaAPI:
    """Handle M-Pesa API operations"""
    
    @staticmethod
    def stk_push(phone_number, amount, account_reference, transaction_desc):
        """Initiate STK push to customer's phone"""
        
        # Format phone number (remove leading zero or +254)
        phone_number = phone_number.replace('+254', '0')
        if phone_number.startswith('0'):
            phone_number = '254' + phone_number[1:]
        elif not phone_number.startswith('254'):
            phone_number = '254' + phone_number
        
        # Get access token
        access_token = MpesaCredentials.get_access_token()
        if not access_token:
            return {
                'success': False,
                'message': 'Failed to get access token'
            }
        
        # Get password and timestamp
        password, timestamp = MpesaCredentials.get_password()
        
        # Set API URL based on environment
        if settings.MPESA_ENVIRONMENT == 'sandbox':
            api_url = "https://sandbox.safaricom.co.ke/mpesa/stkpush/v1/processrequest"
        else:
            api_url = "https://api.safaricom.co.ke/mpesa/stkpush/v1/processrequest"
        
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }
        
        # Prepare request payload
        payload = {
            "BusinessShortCode": settings.MPESA_BUSINESS_SHORTCODE,
            "Password": password,
            "Timestamp": timestamp,
            "TransactionType": "CustomerPayBillOnline",
            "Amount": int(float(amount)),
            "PartyA": phone_number,
            "PartyB": settings.MPESA_SHORTCODE,
            "PhoneNumber": phone_number,
            "CallBackURL": settings.MPESA_CALLBACK_URL,
            "AccountReference": account_reference[:12] if account_reference else "Alphacode",
            "TransactionDesc": transaction_desc[:13] if transaction_desc else "Payment"
        }
        
        try:
            response = requests.post(api_url, json=payload, headers=headers, timeout=30)
            response_data = response.json()
            
            logger.info(f"STK Push Response: {response_data}")
            
            if response.status_code == 200:
                return {
                    'success': True,
                    'data': response_data,
                    'merchant_request_id': response_data.get('MerchantRequestID'),
                    'checkout_request_id': response_data.get('CheckoutRequestID'),
                    'response_code': response_data.get('ResponseCode'),
                    'response_description': response_data.get('ResponseDescription'),
                    'customer_message': response_data.get('CustomerMessage')
                }
            else:
                return {
                    'success': False,
                    'message': response_data.get('errorMessage', 'STK push failed'),
                    'data': response_data
                }
                
        except requests.exceptions.Timeout:
            logger.error("STK Push timeout")
            return {
                'success': False,
                'message': 'Request timeout. Please try again.'
            }
        except Exception as e:
            logger.error(f"STK Push error: {str(e)}")
            return {
                'success': False,
                'message': f'Error: {str(e)}'
            }
    
    @staticmethod
    def query_stk_status(checkout_request_id):
        """Query STK push status"""
        
        access_token = MpesaCredentials.get_access_token()
        if not access_token:
            return None
        
        # Get password and timestamp
        password, timestamp = MpesaCredentials.get_password()
        
        # Set API URL based on environment
        if settings.MPESA_ENVIRONMENT == 'sandbox':
            api_url = "https://sandbox.safaricom.co.ke/mpesa/stkpushquery/v1/query"
        else:
            api_url = "https://api.safaricom.co.ke/mpesa/stkpushquery/v1/query"
        
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }
        
        payload = {
            "BusinessShortCode": settings.MPESA_BUSINESS_SHORTCODE,
            "Password": password,
            "Timestamp": timestamp,
            "CheckoutRequestID": checkout_request_id
        }
        
        try:
            response = requests.post(api_url, json=payload, headers=headers)
            return response.json()
        except Exception as e:
            logger.error(f"Query status error: {str(e)}")
            return None