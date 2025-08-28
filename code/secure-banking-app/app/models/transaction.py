from datetime import datetime
from decimal import Decimal
import uuid
from app import db
from sqlalchemy import CheckConstraint

class Transaction(db.Model):
    """Transaction model with comprehensive audit trail and security features."""
    
    __tablename__ = 'transactions'
    
    TRANSACTION_TYPES = ['transfer', 'deposit', 'withdrawal', 'fee', 'reversal', 'mobile_money', 'interbank', 'balance_adjustment_credit', 'balance_adjustment_debit']
    TRANSACTION_STATUS = ['pending', 'processing', 'completed', 'failed', 'cancelled', 'reversed']
    
    id = db.Column(db.Integer, primary_key=True)
    reference_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    transaction_type = db.Column(db.String(20), nullable=False)
    amount = db.Column(db.Numeric(15, 2), nullable=False)
    fee = db.Column(db.Numeric(10, 2), default=Decimal('0.00'))
    currency = db.Column(db.String(3), default='GHS', nullable=False)
    status = db.Column(db.String(20), default='pending', nullable=False)
    
    # Account references
    from_account_id = db.Column(db.Integer, db.ForeignKey('accounts.id'), nullable=True)
    to_account_id = db.Column(db.Integer, db.ForeignKey('accounts.id'), nullable=True)
    
    # Transaction details
    description = db.Column(db.String(255), nullable=False)
    notes = db.Column(db.Text)
    external_reference = db.Column(db.String(100))  # For external system references
    
    # Balances at time of transaction (for audit)
    from_account_balance_before = db.Column(db.Numeric(15, 2))
    from_account_balance_after = db.Column(db.Numeric(15, 2))
    to_account_balance_before = db.Column(db.Numeric(15, 2))
    to_account_balance_after = db.Column(db.Numeric(15, 2))
    
    # Processing information
    initiated_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    processed_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    
    # Risk and compliance
    risk_score = db.Column(db.Float, default=0.0)
    requires_approval = db.Column(db.Boolean, default=False)
    is_suspicious = db.Column(db.Boolean, default=False)
    compliance_status = db.Column(db.String(20), default='cleared')
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    processed_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    failed_at = db.Column(db.DateTime)
    
    # Error handling
    error_code = db.Column(db.String(50))
    error_message = db.Column(db.Text)
    retry_count = db.Column(db.Integer, default=0)
    
    # Relationships
    from_account = db.relationship('Account', foreign_keys=[from_account_id], back_populates='debit_transactions')
    to_account = db.relationship('Account', foreign_keys=[to_account_id], back_populates='credit_transactions')
    initiator = db.relationship('User', foreign_keys=[initiated_by])
    processor = db.relationship('User', foreign_keys=[processed_by])
    approver = db.relationship('User', foreign_keys=[approved_by])
    
    # Constraints
    __table_args__ = (
        CheckConstraint('amount > 0', name='positive_amount'),
        CheckConstraint('fee >= 0', name='non_negative_fee'),
        CheckConstraint(f"transaction_type IN {tuple(TRANSACTION_TYPES)}", name='valid_transaction_type'),
        CheckConstraint(f"status IN {tuple(TRANSACTION_STATUS)}", name='valid_status'),
        CheckConstraint('risk_score >= 0 AND risk_score <= 1', name='valid_risk_score'),
    )
    
    def __init__(self, transaction_type, amount, description, initiated_by, **kwargs):
        self.reference_number = self.generate_reference_number()
        self.transaction_type = transaction_type
        self.amount = Decimal(str(amount))
        self.description = description
        self.initiated_by = initiated_by
        
        # Set optional parameters
        self.fee = Decimal(str(kwargs.get('fee', 0)))
        self.currency = kwargs.get('currency', 'GHS')
        self.from_account_id = kwargs.get('from_account_id')
        self.to_account_id = kwargs.get('to_account_id')
        self.notes = kwargs.get('notes', '')
        self.external_reference = kwargs.get('external_reference')
        
        # Calculate risk score
        self.risk_score = self.calculate_risk_score()
        
        # Determine if approval is required
        self.requires_approval = self.check_approval_required()
    
    @staticmethod
    def generate_reference_number():
        """Generate unique transaction reference number."""
        timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
        unique_suffix = str(uuid.uuid4())[:8].upper()
        return f'TXN{timestamp}{unique_suffix}'
    
    def calculate_risk_score(self):
        """Calculate transaction risk score based on various factors."""
        risk_score = 0.0
        
        # Amount-based risk
        if self.amount > 100000:  # Large transaction
            risk_score += 0.3
        elif self.amount > 50000:
            risk_score += 0.2
        elif self.amount > 10000:
            risk_score += 0.1
        
        # Transaction type risk
        high_risk_types = ['mobile_money', 'interbank']
        if self.transaction_type in high_risk_types:
            risk_score += 0.2
        
        # Time-based risk (off-hours transactions)
        current_hour = datetime.utcnow().hour
        if current_hour < 6 or current_hour > 22:  # Outside business hours
            risk_score += 0.1
        
        # Frequency-based risk would be calculated here if we had access to user transaction history
        
        return min(risk_score, 1.0)  # Cap at 1.0
    
    def check_approval_required(self):
        """Determine if transaction requires approval."""
        # Large amounts require approval
        if self.amount > 50000:
            return True
        
        # High-risk transactions require approval
        if self.risk_score > 0.7:
            return True
        
        # Cross-border or external transactions
        if self.transaction_type in ['interbank', 'mobile_money']:
            return True
        
        return False
    
    def process(self, processed_by_user_id=None):
        """Process the transaction."""
        if self.status != 'pending':
            raise ValueError(f"Cannot process transaction in {self.status} status")
        
        try:
            self.status = 'processing'
            self.processed_at = datetime.utcnow()
            self.processed_by = processed_by_user_id
            
            # Validate accounts and balances
            self._validate_transaction()
            
            # Record balances before transaction
            if self.from_account_id:
                from app.models.account import Account
                from_account = Account.query.get(self.from_account_id)
                if from_account:
                    self.from_account_balance_before = from_account.balance
            
            if self.to_account_id:
                from app.models.account import Account
                to_account = Account.query.get(self.to_account_id)
                if to_account:
                    self.to_account_balance_before = to_account.balance
            
            # Execute the transaction based on type
            if self.transaction_type == 'transfer':
                self._process_transfer()
            elif self.transaction_type == 'deposit':
                self._process_deposit()
            elif self.transaction_type == 'withdrawal':
                self._process_withdrawal()
            elif self.transaction_type == 'mobile_money':
                self._process_mobile_money()
            elif self.transaction_type == 'interbank':
                self._process_interbank()
            
            # Record balances after transaction
            if self.from_account_id:
                from app.models.account import Account
                from_account = Account.query.get(self.from_account_id)
                if from_account:
                    self.from_account_balance_after = from_account.balance
            
            if self.to_account_id:
                from app.models.account import Account
                to_account = Account.query.get(self.to_account_id)
                if to_account:
                    self.to_account_balance_after = to_account.balance
            
            self.status = 'completed'
            self.completed_at = datetime.utcnow()
            
            # Log successful transaction
            self._log_transaction_event('completed')
            
            # Emit real-time balance updates
            self._emit_balance_updates()
            
        except Exception as e:
            self._handle_transaction_error(str(e))
            raise
    
    def _validate_transaction(self):
        """Validate transaction before processing."""
        from app.models.account import Account
        
        if self.from_account_id:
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
        
        if self.to_account_id:
            to_account = Account.query.get(self.to_account_id)
            if not to_account:
                raise ValueError("Destination account not found")
            
            can_credit, message = to_account.can_credit(self.amount)
            if not can_credit:
                raise ValueError(f"Cannot credit destination account: {message}")
    
    def _process_transfer(self):
        """Process internal transfer between accounts."""
        from app.models.account import Account
        
        from_account = Account.query.get(self.from_account_id)
        to_account = Account.query.get(self.to_account_id)
        
        # Debit source account (including fee)
        from_account.debit(self.amount + self.fee, f"Transfer to {to_account.account_number}")
        
        # Credit destination account
        to_account.credit(self.amount, f"Transfer from {from_account.account_number}")
    
    def _process_deposit(self):
        """Process deposit to account."""
        from app.models.account import Account
        
        to_account = Account.query.get(self.to_account_id)
        to_account.credit(self.amount, "Cash deposit")
    
    def _process_withdrawal(self):
        """Process withdrawal from account."""
        from app.models.account import Account
        
        from_account = Account.query.get(self.from_account_id)
        from_account.debit(self.amount + self.fee, "Cash withdrawal")
    
    def _process_mobile_money(self):
        """Process mobile money transaction (placeholder)."""
        # This would integrate with actual mobile money APIs
        # For now, we'll just mark as processing
        pass
    
    def _process_interbank(self):
        """Process interbank transfer (placeholder)."""
        # This would integrate with actual interbank transfer systems
        # For now, we'll just mark as processing
        pass
    
    def _handle_transaction_error(self, error_message):
        """Handle transaction processing errors."""
        self.status = 'failed'
        self.failed_at = datetime.utcnow()
        self.error_message = error_message
        self.retry_count += 1
        
        # Log failed transaction
        self._log_transaction_event('failed', error_message)
    
    def approve(self, approved_by_user_id):
        """Approve transaction that requires approval."""
        if not self.requires_approval:
            raise ValueError("Transaction does not require approval")
        
        if self.status != 'pending':
            raise ValueError(f"Cannot approve transaction in {self.status} status")
        
        self.approved_by = approved_by_user_id
        self._log_transaction_event('approved')
    
    def cancel(self, reason=""):
        """Cancel pending transaction."""
        if self.status not in ['pending', 'processing']:
            raise ValueError(f"Cannot cancel transaction in {self.status} status")
        
        self.status = 'cancelled'
        self.error_message = reason
        self._log_transaction_event('cancelled', reason)
    
    def reverse(self, reversed_by_user_id, reason=""):
        """Reverse a completed transaction."""
        if self.status != 'completed':
            raise ValueError("Only completed transactions can be reversed")
        
        # Create reversal transaction
        reversal = Transaction(
            transaction_type='reversal',
            amount=self.amount,
            description=f"Reversal of transaction {self.reference_number}",
            initiated_by=reversed_by_user_id,
            from_account_id=self.to_account_id,  # Reverse the accounts
            to_account_id=self.from_account_id,
            notes=f"Reversal reason: {reason}",
            external_reference=self.reference_number
        )
        
        db.session.add(reversal)
        
        self.status = 'reversed'
        self._log_transaction_event('reversed', reason)
        
        return reversal
    
    def _emit_balance_updates(self):
        """Emit real-time balance updates for affected accounts."""
        try:
            from app.services.realtime import RealtimeService
            
            affected_user_ids = []
            
            # Update balance for source account
            if self.from_account_id:
                from app.models.account import Account
                from_account = Account.query.get(self.from_account_id)
                if from_account:
                    RealtimeService.emit_balance_update(self.from_account_id, from_account.user_id)
                    affected_user_ids.append(from_account.user_id)
            
            # Update balance for destination account
            if self.to_account_id:
                from app.models.account import Account
                to_account = Account.query.get(self.to_account_id)
                if to_account:
                    RealtimeService.emit_balance_update(self.to_account_id, to_account.user_id)
                    affected_user_ids.append(to_account.user_id)
            
            # Emit transaction notification to affected users
            unique_user_ids = list(set(affected_user_ids))
            if unique_user_ids:
                RealtimeService.emit_transaction_notification(self, unique_user_ids)
                
        except Exception as e:
            # Don't fail the transaction if real-time updates fail
            import logging
            logging.error(f"Error emitting balance updates for transaction {self.id}: {str(e)}")
    
    def _log_transaction_event(self, event, details=""):
        """Log transaction events for audit trail."""
        from app.models.audit_log import AuditLog
        AuditLog.log_event(
            user_id=self.initiated_by,
            action=f'transaction_{event}',
            details=f"Transaction {self.reference_number}: {event}. Amount: {self.amount}. {details}",
            ip_address=None,
            resource_type='transaction',
            resource_id=self.id
        )
    
    def to_dict(self, include_sensitive=False):
        """Convert transaction to dictionary representation."""
        data = {
            'id': self.id,
            'reference_number': self.reference_number,
            'transaction_type': self.transaction_type,
            'amount': float(self.amount),
            'fee': float(self.fee),
            'currency': self.currency,
            'status': self.status,
            'description': self.description,
            'from_account_id': self.from_account_id,
            'to_account_id': self.to_account_id,
            'created_at': self.created_at.isoformat(),
            'completed_at': self.completed_at.isoformat() if self.completed_at else None
        }
        
        if include_sensitive:
            data.update({
                'risk_score': self.risk_score,
                'requires_approval': self.requires_approval,
                'is_suspicious': self.is_suspicious,
                'compliance_status': self.compliance_status,
                'error_message': self.error_message,
                'retry_count': self.retry_count,
                'notes': self.notes
            })
        
        return data
    
    def __repr__(self):
        return f'<Transaction {self.reference_number}>'