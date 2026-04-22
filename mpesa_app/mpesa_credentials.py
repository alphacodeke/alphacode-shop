from django.conf import settings
import base64
import requests
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class MpesaCredentials:
    """Handle M-Pesa API authentication and credentials"""
    
    @staticmethod
    def get_access_token():
        """Get OAuth access token from Safaricom"""
        if settings.MPESA_ENVIRONMENT == 'sandbox':
            api_url = "https://sandbox.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials"
        else:
            api_url = "https://api.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials"
        
        consumer_key = settings.MPESA_CONSUMER_KEY
        consumer_secret = settings.MPESA_CONSUMER_SECRET
        
        try:
            # Encode credentials
            credentials = f"{consumer_key}:{consumer_secret}"
            encoded_credentials = base64.b64encode(credentials.encode()).decode()
            
            headers = {
                'Authorization': f'Basic {encoded_credentials}',
                'Content-Type': 'application/json'
            }
            
            response = requests.get(api_url, headers=headers)
            response_data = response.json()
            
            if 'access_token' in response_data:
                return response_data['access_token']
            else:
                logger.error(f"Failed to get access token: {response_data}")
                return None
                
        except Exception as e:
            logger.error(f"Error getting access token: {str(e)}")
            return None
    
    @staticmethod
    def get_password():
        """Generate password for STK push"""
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        
        if settings.MPESA_ENVIRONMENT == 'sandbox':
            business_short_code = settings.MPESA_BUSINESS_SHORTCODE
            passkey = settings.MPESA_PASSKEY
        else:
            business_short_code = settings.MPESA_BUSINESS_SHORTCODE
            passkey = settings.MPESA_PASSKEY
        
        data_to_encode = business_short_code + passkey + timestamp
        encoded_string = base64.b64encode(data_to_encode.encode())
        password = encoded_string.decode('utf-8')
        
        return password, timestamp