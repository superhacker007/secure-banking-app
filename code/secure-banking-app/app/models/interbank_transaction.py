from datetime import datetime
from decimal import Decimal
import uuid
from app import db
from sqlalchemy import CheckConstraint

class InterbankTransaction(db.Model):
    """Interbank transfer transaction model for SWIFT/ACH transfers."""
    
    __tablename__ = 'interbank_transactions'
    
    TRANSFER_TYPES = ['swift', 'ach', 'rtgs', 'local_transfer']
    STATUS_OPTIONS = ['pending', 'processing', 'sent_to_bank', 'completed', 'failed', 'cancelled', 'returned']
    
    id = db.Column(db.Integer, primary_key=True)
    reference_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    transfer_type = db.Column(db.String(20), nullable=False)
    amount = db.Column(db.Numeric(15, 2), nullable=False)
    fee = db.Column(db.Numeric(10, 2), default=Decimal('0.00'))
    currency = db.Column(db.String(3), default='GHS', nullable=False)
    status = db.Column(db.String(20), default='pending', nullable=False)
    
    # Source account information
    from_account_id = db.Column(db.Integer, db.ForeignKey('accounts.id'), nullable=False)
    
    # Destination bank information
    beneficiary_bank_name = db.Column(db.String(100), nullable=False)
    beneficiary_bank_code = db.Column(db.String(20), nullable=False)  # SWIFT code or bank code
    beneficiary_bank_address = db.Column(db.Text)
    
    # Beneficiary information
    beneficiary_name = db.Column(db.String(100), nullable=False)
    beneficiary_account_number = db.Column(db.String(50), nullable=False)
    beneficiary_address = db.Column(db.Text)
    beneficiary_phone = db.Column(db.String(15))
    beneficiary_email = db.Column(db.String(100))
    
    # Transfer details
    purpose_of_payment = db.Column(db.String(255), nullable=False)
    payment_details = db.Column(db.Text)
    remittance_information = db.Column(db.Text)
    
    # Routing and processing information
    intermediary_bank_name = db.Column(db.String(100))
    intermediary_bank_code = db.Column(db.String(20))
    correspondent_bank_name = db.Column(db.String(100))
    correspondent_bank_code = db.Column(db.String(20))
    
    # Transaction references
    our_reference = db.Column(db.String(50))  # Our bank's reference
    their_reference = db.Column(db.String(50))  # Receiving bank's reference
    swift_message_id = db.Column(db.String(50))  # SWIFT MT103 message ID
    external_transaction_id = db.Column(db.String(100))  # External system transaction ID
    
    # Processing information
    initiated_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    processed_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    
    # Compliance and regulatory
    requires_compliance_check = db.Column(db.Boolean, default=True)
    compliance_status = db.Column(db.String(20), default='pending')  # pending, cleared, flagged
    aml_score = db.Column(db.Float, default=0.0)
    sanctions_check_result = db.Column(db.String(20), default='pending')
    regulatory_reporting_required = db.Column(db.Boolean, default=False)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    approved_at = db.Column(db.DateTime)
    sent_to_bank_at = db.Column(db.DateTime)
    processed_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    failed_at = db.Column(db.DateTime)
    
    # Expected settlement
    value_date = db.Column(db.Date)  # Date when funds should be available
    expected_settlement_date = db.Column(db.Date)
    actual_settlement_date = db.Column(db.Date)
    
    # Error handling and status updates
    error_code = db.Column(db.String(50))
    error_message = db.Column(db.Text)
    bank_response_code = db.Column(db.String(50))
    bank_response_message = db.Column(db.Text)
    status_updates = db.Column(db.JSON)  # Track status changes
    
    # Fees breakdown
    our_bank_fee = db.Column(db.Numeric(10, 2), default=Decimal('0.00'))
    correspondent_bank_fee = db.Column(db.Numeric(10, 2), default=Decimal('0.00'))
    beneficiary_bank_fee = db.Column(db.Numeric(10, 2), default=Decimal('0.00'))
    
    # Relationships
    from_account = db.relationship('Account')
    initiator = db.relationship('User', foreign_keys=[initiated_by])
    approver = db.relationship('User', foreign_keys=[approved_by])
    processor = db.relationship('User', foreign_keys=[processed_by])
    
    # Constraints
    __table_args__ = (
        CheckConstraint('amount > 0', name='positive_amount'),
        CheckConstraint('fee >= 0', name='non_negative_fee'),
        CheckConstraint(f"transfer_type IN {tuple(TRANSFER_TYPES)}", name='valid_transfer_type'),
        CheckConstraint(f"status IN {tuple(STATUS_OPTIONS)}", name='valid_status'),
        CheckConstraint('aml_score >= 0 AND aml_score <= 1', name='valid_aml_score'),
        CheckConstraint('our_bank_fee >= 0', name='non_negative_our_fee'),
        CheckConstraint('correspondent_bank_fee >= 0', name='non_negative_correspondent_fee'),
        CheckConstraint('beneficiary_bank_fee >= 0', name='non_negative_beneficiary_fee'),
    )
    
    def __init__(self, transfer_type, amount, from_account_id, beneficiary_bank_name, 
                 beneficiary_bank_code, beneficiary_name, beneficiary_account_number, 
                 purpose_of_payment, initiated_by, **kwargs):
        self.reference_number = self.generate_reference_number()
        self.transfer_type = transfer_type
        self.amount = Decimal(str(amount))
        self.from_account_id = from_account_id
        self.beneficiary_bank_name = beneficiary_bank_name
        self.beneficiary_bank_code = beneficiary_bank_code
        self.beneficiary_name = beneficiary_name
        self.beneficiary_account_number = beneficiary_account_number
        self.purpose_of_payment = purpose_of_payment
        self.initiated_by = initiated_by
        
        # Set optional parameters
        self.currency = kwargs.get('currency', 'GHS')
        self.beneficiary_bank_address = kwargs.get('beneficiary_bank_address', '')
        self.beneficiary_address = kwargs.get('beneficiary_address', '')
        self.beneficiary_phone = kwargs.get('beneficiary_phone', '')
        self.beneficiary_email = kwargs.get('beneficiary_email', '')
        self.payment_details = kwargs.get('payment_details', '')
        self.remittance_information = kwargs.get('remittance_information', '')
        
        # Calculate fees
        self._calculate_fees()
        
        # Calculate AML score
        self.aml_score = self._calculate_aml_score()
        
        # Initialize status updates tracking
        self.status_updates = [self._create_status_update('pending', 'Transaction created')]
    
    @staticmethod
    def generate_reference_number():
        """Generate unique interbank transaction reference number."""
        timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
        unique_suffix = str(uuid.uuid4())[:8].upper()
        return f'IB{timestamp}{unique_suffix}'
    
    def _calculate_fees(self):
        """Calculate fees based on transfer type and amount."""
        # Base fee structure - would be configurable in production
        if self.transfer_type == 'swift':
            self.our_bank_fee = Decimal('50.00')  # Fixed SWIFT fee
            if self.amount > 10000:
                self.our_bank_fee += self.amount * Decimal('0.001')  # 0.1% for large amounts
        elif self.transfer_type == 'ach':
            self.our_bank_fee = Decimal('5.00')  # Lower ACH fee
        elif self.transfer_type == 'rtgs':
            self.our_bank_fee = Decimal('25.00')  # RTGS fee
        elif self.transfer_type == 'local_transfer':
            self.our_bank_fee = Decimal('2.00')  # Local transfer fee
        
        # Correspondent bank fees (estimates)
        self.correspondent_bank_fee = Decimal('25.00') if self.transfer_type == 'swift' else Decimal('0.00')
        
        # Total fee
        self.fee = self.our_bank_fee + self.correspondent_bank_fee
    
    def _calculate_aml_score(self):
        """Calculate Anti-Money Laundering risk score."""
        score = 0.0
        
        # Amount-based risk
        if self.amount > 100000:  # Large transactions
            score += 0.3
        elif self.amount > 50000:
            score += 0.2
        elif self.amount > 10000:
            score += 0.1
        
        # Transfer type risk
        if self.transfer_type == 'swift':
            score += 0.1  # International transfers have higher risk
        
        # Purpose of payment risk
        high_risk_purposes = ['investment', 'business_payment', 'trade_finance']
        if any(purpose in self.purpose_of_payment.lower() for purpose in high_risk_purposes):
            score += 0.2
        
        # Frequency risk would be calculated based on user's transaction history
        # (not implemented in this example)
        
        return min(score, 1.0)  # Cap at 1.0
    
    def _create_status_update(self, status, message):
        """Create status update entry."""
        return {
            'timestamp': datetime.utcnow().isoformat(),
            'status': status,
            'message': message
        }
    
    def update_status(self, new_status, message=""):
        """Update transaction status and add to status history."""
        if not self.status_updates:
            self.status_updates = []
        
        self.status = new_status
        self.status_updates.append(self._create_status_update(new_status, message))
        
        # Update relevant timestamp
        if new_status == 'approved':
            self.approved_at = datetime.utcnow()
        elif new_status == 'sent_to_bank':
            self.sent_to_bank_at = datetime.utcnow()
        elif new_status == 'processing':
            self.processed_at = datetime.utcnow()
        elif new_status == 'completed':
            self.completed_at = datetime.utcnow()
            self.actual_settlement_date = datetime.utcnow().date()
        elif new_status == 'failed':
            self.failed_at = datetime.utcnow()
    
    def validate_beneficiary_details(self):
        """Validate beneficiary information."""
        errors = []
        
        if not self.beneficiary_name or len(self.beneficiary_name.strip()) < 2:
            errors.append("Beneficiary name is required and must be at least 2 characters")
        
        if not self.beneficiary_account_number or len(self.beneficiary_account_number.strip()) < 5:
            errors.append("Beneficiary account number is required and must be at least 5 characters")
        
        if not self.beneficiary_bank_code or len(self.beneficiary_bank_code.strip()) < 3:
            errors.append("Beneficiary bank code is required")
        
        # SWIFT code validation for international transfers
        if self.transfer_type == 'swift':
            if not self.beneficiary_bank_code or len(self.beneficiary_bank_code) not in [8, 11]:
                errors.append("Valid SWIFT code (8 or 11 characters) is required for international transfers")
        
        return errors
    
    def requires_approval(self):
        """Determine if transaction requires approval."""
        # Large amounts require approval
        if self.amount > 50000:
            return True
        
        # High AML risk requires approval
        if self.aml_score > 0.7:
            return True
        
        # International transfers require approval
        if self.transfer_type == 'swift':
            return True
        
        return False
    
    def approve(self, approved_by_user_id):
        """Approve transaction."""
        if not self.requires_approval():
            raise ValueError("Transaction does not require approval")
        
        if self.status != 'pending':
            raise ValueError(f"Cannot approve transaction in {self.status} status")
        
        self.approved_by = approved_by_user_id
        self.update_status('approved', 'Transaction approved')
        self._log_transaction_event('approved')
    
    def process(self):
        """Process the interbank transfer."""
        if self.status not in ['pending', 'approved']:
            raise ValueError(f"Cannot process transaction in {self.status} status")
        
        try:
            # Validate beneficiary details
            validation_errors = self.validate_beneficiary_details()
            if validation_errors:
                raise ValueError(f"Validation errors: {'; '.join(validation_errors)}")
            
            # Check compliance status
            if self.compliance_status != 'cleared' and self.requires_compliance_check:
                raise ValueError("Transaction has not cleared compliance checks")
            
            # Debit source account
            from app.models.account import Account
            from_account = Account.query.get(self.from_account_id)
            
            if not from_account:
                raise ValueError("Source account not found")
            
            can_debit, message = from_account.can_debit(self.amount + self.fee)
            if not can_debit:
                raise ValueError(f"Cannot debit source account: {message}")
            
            # Check transaction limits
            within_limits, limit_message = from_account.check_transaction_limits(self.amount)
            if not within_limits:
                raise ValueError(limit_message)
            
            # Debit the account
            from_account.debit(
                self.amount + self.fee, 
                f"Interbank transfer to {self.beneficiary_name} ({self.beneficiary_bank_name})"
            )
            
            self.update_status('processing', 'Funds debited from source account')
            
            # Send to interbank processing system
            self._send_to_interbank_system()
            
            self.update_status('sent_to_bank', 'Transaction sent to interbank system')
            self._log_transaction_event('sent_to_bank')
            
        except Exception as e:
            self._handle_error(str(e))
            raise
    
    def _send_to_interbank_system(self):
        """Send transaction to interbank processing system."""
        # In production, this would integrate with actual interbank systems
        # For now, we'll simulate the process
        
        # Generate our reference
        self.our_reference = f"OUT{datetime.utcnow().strftime('%Y%m%d')}{self.id:06d}"
        
        # For SWIFT transfers, generate MT103 message ID
        if self.transfer_type == 'swift':
            self.swift_message_id = f"MT103{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        
        # Set expected settlement date
        from datetime import timedelta
        if self.transfer_type == 'swift':
            self.expected_settlement_date = (datetime.utcnow() + timedelta(days=2)).date()
        elif self.transfer_type == 'rtgs':
            self.expected_settlement_date = datetime.utcnow().date()  # Same day
        else:
            self.expected_settlement_date = (datetime.utcnow() + timedelta(days=1)).date()
    
    def complete(self, their_reference=None, bank_response=None):
        """Complete the interbank transfer."""
        if self.status not in ['sent_to_bank', 'processing']:
            raise ValueError(f"Cannot complete transaction in {self.status} status")
        
        if their_reference:
            self.their_reference = their_reference
        
        if bank_response:
            self.bank_response_code = bank_response.get('code')
            self.bank_response_message = bank_response.get('message')
        
        self.update_status('completed', 'Transfer completed successfully')
        self._log_transaction_event('completed')
    
    def fail(self, error_code, error_message, reverse_debit=True):
        """Mark transaction as failed and optionally reverse the debit."""
        self.error_code = error_code
        self.error_message = error_message
        self.update_status('failed', f"Transaction failed: {error_message}")
        
        # Reverse the debit if requested and if account was already debited
        if reverse_debit and self.status in ['processing', 'sent_to_bank']:
            from app.models.account import Account
            from_account = Account.query.get(self.from_account_id)
            if from_account:
                from_account.credit(
                    self.amount + self.fee,
                    f"Reversal of failed interbank transfer {self.reference_number}"
                )
        
        self._log_transaction_event('failed', error_message)
    
    def cancel(self, reason=""):
        """Cancel pending transaction."""
        if self.status not in ['pending']:
            raise ValueError(f"Cannot cancel transaction in {self.status} status")
        
        self.update_status('cancelled', f"Transaction cancelled: {reason}")
        self._log_transaction_event('cancelled', reason)
    
    def _handle_error(self, error_message):
        """Handle transaction processing errors."""
        self.fail('processing_error', error_message, reverse_debit=False)
    
    def _log_transaction_event(self, event, details=""):
        """Log transaction events for audit trail."""
        from app.models.audit_log import AuditLog
        AuditLog.log_event(
            user_id=self.initiated_by,
            action=f'interbank_{event}',
            details=f"Interbank transaction {self.reference_number}: {event}. Amount: {self.amount} to {self.beneficiary_name}. {details}",
            ip_address=None,
            resource_type='interbank_transaction',
            resource_id=self.id
        )
    
    def to_dict(self, include_sensitive=False):
        """Convert interbank transaction to dictionary representation."""
        data = {
            'id': self.id,
            'reference_number': self.reference_number,
            'transfer_type': self.transfer_type,
            'amount': float(self.amount),
            'fee': float(self.fee),
            'currency': self.currency,
            'status': self.status,
            'beneficiary_bank_name': self.beneficiary_bank_name,
            'beneficiary_name': self.beneficiary_name,
            'purpose_of_payment': self.purpose_of_payment,
            'created_at': self.created_at.isoformat(),
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'expected_settlement_date': self.expected_settlement_date.isoformat() if self.expected_settlement_date else None
        }
        
        if include_sensitive:
            data.update({
                'beneficiary_account_number': self.beneficiary_account_number,
                'beneficiary_bank_code': self.beneficiary_bank_code,
                'our_reference': self.our_reference,
                'their_reference': self.their_reference,
                'aml_score': self.aml_score,
                'compliance_status': self.compliance_status,
                'error_message': self.error_message,
                'status_updates': self.status_updates,
                'fee_breakdown': {
                    'our_bank_fee': float(self.our_bank_fee),
                    'correspondent_bank_fee': float(self.correspondent_bank_fee),
                    'beneficiary_bank_fee': float(self.beneficiary_bank_fee)
                }
            })
        
        return data
    
    def __repr__(self):
        return f'<InterbankTransaction {self.reference_number}>'