from datetime import datetime
from decimal import Decimal
import uuid
from app import db
from sqlalchemy import CheckConstraint

class MobileMoneyTransaction(db.Model):
    """Mobile money transaction model for MTN, Airtel, Vodafone integrations."""
    
    __tablename__ = 'mobile_money_transactions'
    
    PROVIDERS = ['mtn', 'airtel', 'vodafone']
    TRANSACTION_TYPES = ['pay_in', 'pay_out', 'bill_payment', 'airtime_purchase']
    STATUS_OPTIONS = ['pending', 'processing', 'completed', 'failed', 'cancelled', 'timeout']
    
    id = db.Column(db.Integer, primary_key=True)
    reference_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    provider = db.Column(db.String(20), nullable=False)
    transaction_type = db.Column(db.String(20), nullable=False)
    amount = db.Column(db.Numeric(15, 2), nullable=False)
    fee = db.Column(db.Numeric(10, 2), default=Decimal('0.00'))
    currency = db.Column(db.String(3), default='GHS', nullable=False)
    status = db.Column(db.String(20), default='pending', nullable=False)
    
    # Mobile money specific fields
    mobile_number = db.Column(db.String(15), nullable=False)
    provider_reference = db.Column(db.String(100))  # Provider's transaction reference
    provider_transaction_id = db.Column(db.String(100))
    
    # Bank account reference
    account_id = db.Column(db.Integer, db.ForeignKey('accounts.id'), nullable=True)
    
    # Transaction details
    description = db.Column(db.String(255), nullable=False)
    notes = db.Column(db.Text)
    
    # Provider API details
    api_request_payload = db.Column(db.JSON)  # Store API request for debugging
    api_response_payload = db.Column(db.JSON)  # Store API response
    webhook_payload = db.Column(db.JSON)  # Store webhook notification
    
    # Processing information
    initiated_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    callback_url = db.Column(db.String(255))
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    sent_to_provider_at = db.Column(db.DateTime)
    provider_processed_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    failed_at = db.Column(db.DateTime)
    timeout_at = db.Column(db.DateTime)
    
    # Error handling
    error_code = db.Column(db.String(50))
    error_message = db.Column(db.Text)
    provider_error_code = db.Column(db.String(50))
    provider_error_message = db.Column(db.Text)
    retry_count = db.Column(db.Integer, default=0)
    max_retries = db.Column(db.Integer, default=3)
    
    # Relationships
    account = db.relationship('Account')
    initiator = db.relationship('User')
    
    # Constraints
    __table_args__ = (
        CheckConstraint('amount > 0', name='positive_amount'),
        CheckConstraint('fee >= 0', name='non_negative_fee'),
        CheckConstraint(f"provider IN {tuple(PROVIDERS)}", name='valid_provider'),
        CheckConstraint(f"transaction_type IN {tuple(TRANSACTION_TYPES)}", name='valid_transaction_type'),
        CheckConstraint(f"status IN {tuple(STATUS_OPTIONS)}", name='valid_status'),
        CheckConstraint('retry_count >= 0', name='non_negative_retry_count'),
    )
    
    def __init__(self, provider, transaction_type, amount, mobile_number, description, initiated_by, **kwargs):
        self.reference_number = self.generate_reference_number()
        self.provider = provider.lower()
        self.transaction_type = transaction_type
        self.amount = Decimal(str(amount))
        self.mobile_number = self.format_mobile_number(mobile_number)
        self.description = description
        self.initiated_by = initiated_by
        
        # Set optional parameters
        self.fee = Decimal(str(kwargs.get('fee', 0)))
        self.currency = kwargs.get('currency', 'GHS')
        self.account_id = kwargs.get('account_id')
        self.notes = kwargs.get('notes', '')
        self.callback_url = kwargs.get('callback_url')
        self.max_retries = kwargs.get('max_retries', 3)
    
    @staticmethod
    def generate_reference_number():
        """Generate unique mobile money transaction reference number."""
        timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
        unique_suffix = str(uuid.uuid4())[:8].upper()
        return f'MM{timestamp}{unique_suffix}'
    
    @staticmethod
    def format_mobile_number(mobile_number):
        """Format mobile number to standard format."""
        # Remove any non-digit characters
        cleaned = ''.join(filter(str.isdigit, mobile_number))
        
        # Handle Ghana numbers (assuming Ghana format)
        if cleaned.startswith('233') and len(cleaned) == 12:
            return cleaned
        elif cleaned.startswith('0') and len(cleaned) == 10:
            return '233' + cleaned[1:]
        elif len(cleaned) == 9:
            return '233' + cleaned
        else:
            return cleaned  # Return as is if format is unclear
    
    def validate_provider_config(self):
        """Validate that required provider configuration is available."""
        from flask import current_app
        
        if self.provider == 'mtn':
            required_config = ['MTN_MOMO_API_KEY', 'MTN_MOMO_USER_ID', 'MTN_MOMO_SUBSCRIPTION_KEY']
        elif self.provider == 'airtel':
            required_config = ['AIRTEL_MOMO_CLIENT_ID', 'AIRTEL_MOMO_CLIENT_SECRET']
        elif self.provider == 'vodafone':
            required_config = ['VODAFONE_MOMO_API_KEY']
        else:
            raise ValueError(f"Unsupported provider: {self.provider}")
        
        missing_config = []
        for config_key in required_config:
            if not current_app.config.get(config_key):
                missing_config.append(config_key)
        
        if missing_config:
            raise ValueError(f"Missing configuration for {self.provider}: {', '.join(missing_config)}")
    
    def send_to_provider(self):
        """Send transaction to mobile money provider."""
        if self.status != 'pending':
            raise ValueError(f"Cannot send transaction in {self.status} status")
        
        try:
            self.validate_provider_config()
            
            self.status = 'processing'
            self.sent_to_provider_at = datetime.utcnow()
            
            # Import and use appropriate provider service
            from app.services.mobile_money import MobileMoneyService
            service = MobileMoneyService()
            
            if self.provider == 'mtn':
                result = service.process_mtn_transaction(self)
            elif self.provider == 'airtel':
                result = service.process_airtel_transaction(self)
            elif self.provider == 'vodafone':
                result = service.process_vodafone_transaction(self)
            
            # Store API response
            self.api_response_payload = result
            
            # Update provider reference if available
            if result.get('reference'):
                self.provider_reference = result['reference']
            if result.get('transaction_id'):
                self.provider_transaction_id = result['transaction_id']
            
            self._log_transaction_event('sent_to_provider')
            
        except Exception as e:
            self._handle_error(f"Failed to send to provider: {str(e)}")
            raise
    
    def handle_provider_callback(self, callback_data):
        """Handle callback/webhook from provider."""
        self.webhook_payload = callback_data
        self.provider_processed_at = datetime.utcnow()
        
        # Parse provider status
        provider_status = self._parse_provider_status(callback_data)
        
        if provider_status == 'success':
            self.complete_transaction()
        elif provider_status == 'failed':
            error_msg = callback_data.get('error_message', 'Provider transaction failed')
            self._handle_provider_error(callback_data.get('error_code'), error_msg)
        elif provider_status == 'pending':
            # Transaction still processing at provider
            pass
        
        self._log_transaction_event('provider_callback', f"Status: {provider_status}")
    
    def complete_transaction(self):
        """Complete the mobile money transaction."""
        if self.status not in ['processing']:
            raise ValueError(f"Cannot complete transaction in {self.status} status")
        
        try:
            # If this is linked to a bank account, update the account balance
            if self.account_id:
                from app.models.account import Account
                account = Account.query.get(self.account_id)
                
                if self.transaction_type == 'pay_in':
                    # Money coming in from mobile money to bank account
                    account.credit(self.amount, f"Mobile money pay-in from {self.mobile_number}")
                elif self.transaction_type == 'pay_out':
                    # Money going out from bank account to mobile money
                    account.debit(self.amount + self.fee, f"Mobile money pay-out to {self.mobile_number}")
            
            self.status = 'completed'
            self.completed_at = datetime.utcnow()
            self._log_transaction_event('completed')
            
        except Exception as e:
            self._handle_error(f"Failed to complete transaction: {str(e)}")
            raise
    
    def _parse_provider_status(self, callback_data):
        """Parse provider callback to determine transaction status."""
        # This would be implemented based on each provider's callback format
        # For now, return a generic status
        status_map = {
            'SUCCESSFUL': 'success',
            'SUCCESS': 'success',
            'COMPLETED': 'success',
            'FAILED': 'failed',
            'REJECTED': 'failed',
            'PENDING': 'pending',
            'PROCESSING': 'pending'
        }
        
        provider_status = callback_data.get('status', '').upper()
        return status_map.get(provider_status, 'failed')
    
    def _handle_error(self, error_message):
        """Handle general transaction errors."""
        self.status = 'failed'
        self.failed_at = datetime.utcnow()
        self.error_message = error_message
        self.retry_count += 1
        
        self._log_transaction_event('failed', error_message)
    
    def _handle_provider_error(self, error_code, error_message):
        """Handle provider-specific errors."""
        self.status = 'failed'
        self.failed_at = datetime.utcnow()
        self.provider_error_code = error_code
        self.provider_error_message = error_message
        self.retry_count += 1
        
        self._log_transaction_event('provider_failed', f"Code: {error_code}, Message: {error_message}")
    
    def can_retry(self):
        """Check if transaction can be retried."""
        return (self.status == 'failed' and 
                self.retry_count < self.max_retries)
    
    def retry(self):
        """Retry failed transaction."""
        if not self.can_retry():
            raise ValueError("Transaction cannot be retried")
        
        self.status = 'pending'
        self.error_code = None
        self.error_message = None
        self.provider_error_code = None
        self.provider_error_message = None
        self.failed_at = None
        
        self._log_transaction_event('retry', f"Attempt {self.retry_count + 1}")
        
        self.send_to_provider()
    
    def cancel(self, reason=""):
        """Cancel pending transaction."""
        if self.status not in ['pending', 'processing']:
            raise ValueError(f"Cannot cancel transaction in {self.status} status")
        
        self.status = 'cancelled'
        self.error_message = reason
        self._log_transaction_event('cancelled', reason)
    
    def timeout(self):
        """Mark transaction as timed out."""
        if self.status in ['processing']:
            self.status = 'timeout'
            self.timeout_at = datetime.utcnow()
            self._log_transaction_event('timeout')
    
    def _log_transaction_event(self, event, details=""):
        """Log transaction events for audit trail."""
        from app.models.audit_log import AuditLog
        AuditLog.log_event(
            user_id=self.initiated_by,
            action=f'mobile_money_{event}',
            details=f"Mobile money transaction {self.reference_number}: {event}. Provider: {self.provider}. Amount: {self.amount}. {details}",
            ip_address=None,
            resource_type='mobile_money_transaction',
            resource_id=self.id
        )
    
    def to_dict(self, include_sensitive=False):
        """Convert mobile money transaction to dictionary representation."""
        data = {
            'id': self.id,
            'reference_number': self.reference_number,
            'provider': self.provider,
            'transaction_type': self.transaction_type,
            'amount': float(self.amount),
            'fee': float(self.fee),
            'currency': self.currency,
            'status': self.status,
            'mobile_number': self.mobile_number,
            'description': self.description,
            'created_at': self.created_at.isoformat(),
            'completed_at': self.completed_at.isoformat() if self.completed_at else None
        }
        
        if include_sensitive:
            data.update({
                'provider_reference': self.provider_reference,
                'provider_transaction_id': self.provider_transaction_id,
                'error_message': self.error_message,
                'provider_error_code': self.provider_error_code,
                'provider_error_message': self.provider_error_message,
                'retry_count': self.retry_count,
                'notes': self.notes
            })
        
        return data
    
    def __repr__(self):
        return f'<MobileMoneyTransaction {self.reference_number}>'