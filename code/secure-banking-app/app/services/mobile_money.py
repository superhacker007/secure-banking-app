import requests
import uuid
import json
import base64
from datetime import datetime
from flask import current_app
from app.models.audit_log import AuditLog

class MobileMoneyService:
    """Service class for integrating with mobile money providers."""
    
    def __init__(self):
        self.timeout = 30  # Request timeout in seconds
    
    def process_mtn_transaction(self, transaction):
        """Process MTN MoMo transaction."""
        try:
            base_url = current_app.config.get('MTN_MOMO_BASE_URL')
            api_key = current_app.config.get('MTN_MOMO_API_KEY')
            user_id = current_app.config.get('MTN_MOMO_USER_ID')
            subscription_key = current_app.config.get('MTN_MOMO_SUBSCRIPTION_KEY')
            
            if not all([base_url, api_key, user_id, subscription_key]):
                raise ValueError("MTN MoMo configuration incomplete")
            
            # Generate unique transaction ID
            external_id = str(uuid.uuid4())
            
            headers = {
                'Authorization': f'Bearer {api_key}',
                'X-Reference-Id': external_id,
                'X-Target-Environment': 'sandbox',  # Change to 'live' for production
                'Content-Type': 'application/json',
                'Ocp-Apim-Subscription-Key': subscription_key
            }
            
            if transaction.transaction_type == 'pay_in':
                return self._mtn_request_to_pay(transaction, headers, base_url, external_id)
            elif transaction.transaction_type == 'pay_out':
                return self._mtn_transfer(transaction, headers, base_url, external_id)
            else:
                raise ValueError(f"Unsupported MTN transaction type: {transaction.transaction_type}")
        
        except Exception as e:
            self._log_provider_error('mtn', transaction, str(e))
            raise
    
    def _mtn_request_to_pay(self, transaction, headers, base_url, external_id):
        """MTN MoMo Request to Pay (pay-in)."""
        payload = {
            'amount': str(transaction.amount),
            'currency': transaction.currency,
            'externalId': external_id,
            'payer': {
                'partyIdType': 'MSISDN',
                'partyId': transaction.mobile_number
            },
            'payerMessage': transaction.description[:50],  # MTN has message length limits
            'payeeNote': transaction.notes[:50] if transaction.notes else ''
        }
        
        url = f'{base_url}/collection/v1_0/requesttopay'
        
        response = requests.post(
            url, 
            headers=headers, 
            json=payload, 
            timeout=self.timeout
        )
        
        # Store request payload for debugging
        transaction.api_request_payload = payload
        
        if response.status_code == 202:  # Accepted
            transaction.provider_reference = external_id
            self._log_provider_success('mtn', transaction, 'Request to pay submitted')
            return {
                'status': 'pending',
                'reference': external_id,
                'message': 'Request to pay submitted successfully'
            }
        else:
            error_msg = f"MTN API error: {response.status_code} - {response.text}"
            self._log_provider_error('mtn', transaction, error_msg)
            raise ValueError(error_msg)
    
    def _mtn_transfer(self, transaction, headers, base_url, external_id):
        """MTN MoMo Transfer (pay-out)."""
        payload = {
            'amount': str(transaction.amount),
            'currency': transaction.currency,
            'externalId': external_id,
            'payee': {
                'partyIdType': 'MSISDN',
                'partyId': transaction.mobile_number
            },
            'payerMessage': transaction.description[:50],
            'payeeNote': transaction.notes[:50] if transaction.notes else ''
        }
        
        url = f'{base_url}/disbursement/v1_0/transfer'
        
        response = requests.post(
            url, 
            headers=headers, 
            json=payload, 
            timeout=self.timeout
        )
        
        # Store request payload for debugging
        transaction.api_request_payload = payload
        
        if response.status_code == 202:  # Accepted
            transaction.provider_reference = external_id
            self._log_provider_success('mtn', transaction, 'Transfer submitted')
            return {
                'status': 'pending',
                'reference': external_id,
                'message': 'Transfer submitted successfully'
            }
        else:
            error_msg = f"MTN API error: {response.status_code} - {response.text}"
            self._log_provider_error('mtn', transaction, error_msg)
            raise ValueError(error_msg)
    
    def process_airtel_transaction(self, transaction):
        """Process Airtel Money transaction."""
        try:
            base_url = current_app.config.get('AIRTEL_MOMO_BASE_URL')
            client_id = current_app.config.get('AIRTEL_MOMO_CLIENT_ID')
            client_secret = current_app.config.get('AIRTEL_MOMO_CLIENT_SECRET')
            
            if not all([base_url, client_id, client_secret]):
                raise ValueError("Airtel Money configuration incomplete")
            
            # Get access token first
            access_token = self._get_airtel_access_token(base_url, client_id, client_secret)
            
            headers = {
                'Authorization': f'Bearer {access_token}',
                'Content-Type': 'application/json',
                'X-Country': 'GH',  # Ghana
                'X-Currency': transaction.currency
            }
            
            if transaction.transaction_type == 'pay_in':
                return self._airtel_collection(transaction, headers, base_url)
            elif transaction.transaction_type == 'pay_out':
                return self._airtel_disbursement(transaction, headers, base_url)
            else:
                raise ValueError(f"Unsupported Airtel transaction type: {transaction.transaction_type}")
        
        except Exception as e:
            self._log_provider_error('airtel', transaction, str(e))
            raise
    
    def _get_airtel_access_token(self, base_url, client_id, client_secret):
        """Get Airtel access token."""
        auth_url = f'{base_url}/auth/oauth2/token'
        
        # Base64 encode client credentials
        credentials = base64.b64encode(f'{client_id}:{client_secret}'.encode()).decode()
        
        headers = {
            'Authorization': f'Basic {credentials}',
            'Content-Type': 'application/x-www-form-urlencoded'
        }
        
        payload = 'grant_type=client_credentials'
        
        response = requests.post(auth_url, headers=headers, data=payload, timeout=self.timeout)
        
        if response.status_code == 200:
            return response.json()['access_token']
        else:
            raise ValueError(f"Failed to get Airtel access token: {response.text}")
    
    def _airtel_collection(self, transaction, headers, base_url):
        """Airtel Money collection (pay-in)."""
        payload = {
            'reference': transaction.reference_number,
            'subscriber': {
                'country': 'GH',
                'currency': transaction.currency,
                'msisdn': transaction.mobile_number
            },
            'transaction': {
                'amount': float(transaction.amount),
                'country': 'GH',
                'currency': transaction.currency,
                'id': transaction.reference_number
            }
        }
        
        url = f'{base_url}/merchant/v1/payments/'
        
        response = requests.post(
            url, 
            headers=headers, 
            json=payload, 
            timeout=self.timeout
        )
        
        transaction.api_request_payload = payload
        
        if response.status_code in [200, 201]:
            response_data = response.json()
            transaction.provider_transaction_id = response_data.get('data', {}).get('transaction', {}).get('id')
            self._log_provider_success('airtel', transaction, 'Collection initiated')
            return {
                'status': 'pending',
                'reference': transaction.provider_transaction_id,
                'message': 'Collection initiated successfully'
            }
        else:
            error_msg = f"Airtel API error: {response.status_code} - {response.text}"
            self._log_provider_error('airtel', transaction, error_msg)
            raise ValueError(error_msg)
    
    def _airtel_disbursement(self, transaction, headers, base_url):
        """Airtel Money disbursement (pay-out)."""
        payload = {
            'payee': {
                'msisdn': transaction.mobile_number
            },
            'reference': transaction.reference_number,
            'pin': '0000',  # In production, this would be properly secured
            'transaction': {
                'amount': float(transaction.amount),
                'id': transaction.reference_number
            }
        }
        
        url = f'{base_url}/standard/v1/disbursements/'
        
        response = requests.post(
            url, 
            headers=headers, 
            json=payload, 
            timeout=self.timeout
        )
        
        transaction.api_request_payload = payload
        
        if response.status_code in [200, 201]:
            response_data = response.json()
            transaction.provider_transaction_id = response_data.get('data', {}).get('transaction', {}).get('id')
            self._log_provider_success('airtel', transaction, 'Disbursement initiated')
            return {
                'status': 'pending',
                'reference': transaction.provider_transaction_id,
                'message': 'Disbursement initiated successfully'
            }
        else:
            error_msg = f"Airtel API error: {response.status_code} - {response.text}"
            self._log_provider_error('airtel', transaction, error_msg)
            raise ValueError(error_msg)
    
    def process_vodafone_transaction(self, transaction):
        """Process Vodafone M-Pesa transaction."""
        try:
            base_url = current_app.config.get('VODAFONE_MOMO_BASE_URL')
            api_key = current_app.config.get('VODAFONE_MOMO_API_KEY')
            
            if not all([base_url, api_key]):
                raise ValueError("Vodafone M-Pesa configuration incomplete")
            
            headers = {
                'Authorization': f'Bearer {api_key}',
                'Content-Type': 'application/json'
            }
            
            if transaction.transaction_type == 'pay_in':
                return self._vodafone_c2b(transaction, headers, base_url)
            elif transaction.transaction_type == 'pay_out':
                return self._vodafone_b2c(transaction, headers, base_url)
            else:
                raise ValueError(f"Unsupported Vodafone transaction type: {transaction.transaction_type}")
        
        except Exception as e:
            self._log_provider_error('vodafone', transaction, str(e))
            raise
    
    def _vodafone_c2b(self, transaction, headers, base_url):
        """Vodafone Customer-to-Business (pay-in)."""
        payload = {
            'input_Amount': float(transaction.amount),
            'input_CustomerMSISDN': transaction.mobile_number,
            'input_Country': 'GH',
            'input_Currency': transaction.currency,
            'input_ServiceProviderCode': 'YOUR_SP_CODE',  # Configure this
            'input_TransactionReference': transaction.reference_number,
            'input_ThirdPartyConversationID': transaction.reference_number,
            'input_PurchasedItemsDesc': transaction.description
        }
        
        url = f'{base_url}/ipg/v2/{transaction.currency}/c2bPayment/singleStage/'
        
        response = requests.post(
            url, 
            headers=headers, 
            json=payload, 
            timeout=self.timeout
        )
        
        transaction.api_request_payload = payload
        
        if response.status_code in [200, 201]:
            response_data = response.json()
            transaction.provider_transaction_id = response_data.get('output_TransactionID')
            self._log_provider_success('vodafone', transaction, 'C2B payment initiated')
            return {
                'status': 'pending',
                'reference': transaction.provider_transaction_id,
                'message': 'C2B payment initiated successfully'
            }
        else:
            error_msg = f"Vodafone API error: {response.status_code} - {response.text}"
            self._log_provider_error('vodafone', transaction, error_msg)
            raise ValueError(error_msg)
    
    def _vodafone_b2c(self, transaction, headers, base_url):
        """Vodafone Business-to-Customer (pay-out)."""
        payload = {
            'input_Amount': float(transaction.amount),
            'input_CustomerMSISDN': transaction.mobile_number,
            'input_Country': 'GH',
            'input_Currency': transaction.currency,
            'input_ServiceProviderCode': 'YOUR_SP_CODE',  # Configure this
            'input_TransactionReference': transaction.reference_number,
            'input_ThirdPartyConversationID': transaction.reference_number,
            'input_PaymentItemsDesc': transaction.description
        }
        
        url = f'{base_url}/ipg/v2/{transaction.currency}/b2cPayment/'
        
        response = requests.post(
            url, 
            headers=headers, 
            json=payload, 
            timeout=self.timeout
        )
        
        transaction.api_request_payload = payload
        
        if response.status_code in [200, 201]:
            response_data = response.json()
            transaction.provider_transaction_id = response_data.get('output_TransactionID')
            self._log_provider_success('vodafone', transaction, 'B2C payment initiated')
            return {
                'status': 'pending',
                'reference': transaction.provider_transaction_id,
                'message': 'B2C payment initiated successfully'
            }
        else:
            error_msg = f"Vodafone API error: {response.status_code} - {response.text}"
            self._log_provider_error('vodafone', transaction, error_msg)
            raise ValueError(error_msg)
    
    def check_transaction_status(self, provider, transaction):
        """Check transaction status with provider."""
        try:
            if provider == 'mtn':
                return self._check_mtn_status(transaction)
            elif provider == 'airtel':
                return self._check_airtel_status(transaction)
            elif provider == 'vodafone':
                return self._check_vodafone_status(transaction)
            else:
                raise ValueError(f"Unsupported provider: {provider}")
        
        except Exception as e:
            self._log_provider_error(provider, transaction, f"Status check failed: {str(e)}")
            raise
    
    def _check_mtn_status(self, transaction):
        """Check MTN transaction status."""
        base_url = current_app.config.get('MTN_MOMO_BASE_URL')
        api_key = current_app.config.get('MTN_MOMO_API_KEY')
        subscription_key = current_app.config.get('MTN_MOMO_SUBSCRIPTION_KEY')
        
        headers = {
            'Authorization': f'Bearer {api_key}',
            'X-Target-Environment': 'sandbox',
            'Ocp-Apim-Subscription-Key': subscription_key
        }
        
        if transaction.transaction_type == 'pay_in':
            url = f'{base_url}/collection/v1_0/requesttopay/{transaction.provider_reference}'
        else:
            url = f'{base_url}/disbursement/v1_0/transfer/{transaction.provider_reference}'
        
        response = requests.get(url, headers=headers, timeout=self.timeout)
        
        if response.status_code == 200:
            return response.json()
        else:
            raise ValueError(f"MTN status check failed: {response.text}")
    
    def _check_airtel_status(self, transaction):
        """Check Airtel transaction status."""
        # Airtel status checking would be implemented here
        # Return mock response for now
        return {'status': 'PENDING'}
    
    def _check_vodafone_status(self, transaction):
        """Check Vodafone transaction status."""
        # Vodafone status checking would be implemented here
        # Return mock response for now
        return {'status': 'PENDING'}
    
    def _log_provider_success(self, provider, transaction, message):
        """Log successful provider interaction."""
        AuditLog.log_event(
            action=f'mobile_money_{provider}_success',
            user_id=transaction.initiated_by,
            resource_type='mobile_money_transaction',
            resource_id=transaction.id,
            severity='info',
            details=f'{provider.upper()} {message} for transaction {transaction.reference_number}'
        )
    
    def _log_provider_error(self, provider, transaction, error_message):
        """Log provider interaction errors."""
        AuditLog.log_event(
            action=f'mobile_money_{provider}_error',
            user_id=transaction.initiated_by if transaction else None,
            resource_type='mobile_money_transaction',
            resource_id=transaction.id if transaction else None,
            severity='error',
            details=f'{provider.upper()} error: {error_message}',
            is_suspicious=True
        )