from datetime import datetime
from decimal import Decimal
import secrets
import string
from app import db
from sqlalchemy import CheckConstraint

class Account(db.Model):
    """Account model with security and audit features."""
    
    __tablename__ = 'accounts'
    
    ACCOUNT_TYPES = ['savings', 'checking', 'business', 'loan']
    ACCOUNT_STATUS = ['active', 'suspended', 'closed', 'pending']
    
    id = db.Column(db.Integer, primary_key=True)
    account_number = db.Column(db.String(20), unique=True, nullable=False, index=True)
    account_type = db.Column(db.String(20), nullable=False)
    account_name = db.Column(db.String(100), nullable=False)
    balance = db.Column(db.Numeric(15, 2), default=Decimal('0.00'), nullable=False)
    available_balance = db.Column(db.Numeric(15, 2), default=Decimal('0.00'), nullable=False)
    currency = db.Column(db.String(3), default='GHS', nullable=False)
    status = db.Column(db.String(20), default='active', nullable=False)
    
    # Security and limits
    daily_transaction_limit = db.Column(db.Numeric(10, 2), default=Decimal('50000.00'))
    monthly_transaction_limit = db.Column(db.Numeric(12, 2), default=Decimal('500000.00'))
    minimum_balance = db.Column(db.Numeric(10, 2), default=Decimal('10.00'))
    is_frozen = db.Column(db.Boolean, default=False)
    freeze_reason = db.Column(db.String(255))
    
    # Foreign keys
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_transaction_date = db.Column(db.DateTime)
    
    # Relationships
    user = db.relationship('User', back_populates='accounts')
    debit_transactions = db.relationship('Transaction', foreign_keys='Transaction.from_account_id', 
                                       back_populates='from_account', lazy='dynamic')
    credit_transactions = db.relationship('Transaction', foreign_keys='Transaction.to_account_id', 
                                        back_populates='to_account', lazy='dynamic')
    
    # Constraints
    __table_args__ = (
        CheckConstraint('balance >= 0', name='positive_balance'),
        CheckConstraint('available_balance >= 0', name='positive_available_balance'),
        CheckConstraint('daily_transaction_limit > 0', name='positive_daily_limit'),
        CheckConstraint('monthly_transaction_limit > 0', name='positive_monthly_limit'),
        CheckConstraint(f"account_type IN {tuple(ACCOUNT_TYPES)}", name='valid_account_type'),
        CheckConstraint(f"status IN {tuple(ACCOUNT_STATUS)}", name='valid_status'),
    )
    
    def __init__(self, user_id, account_type, account_name, currency='GHS', **kwargs):
        self.user_id = user_id
        self.account_type = account_type
        self.account_name = account_name
        self.currency = currency
        self.account_number = self.generate_account_number()
        
        # Set optional parameters
        self.daily_transaction_limit = kwargs.get('daily_transaction_limit', Decimal('50000.00'))
        self.monthly_transaction_limit = kwargs.get('monthly_transaction_limit', Decimal('500000.00'))
        self.minimum_balance = kwargs.get('minimum_balance', Decimal('10.00'))
    
    @staticmethod
    def generate_account_number():
        """Generate unique account number."""
        while True:
            # Generate 10-digit account number starting with 1
            digits = ''.join(secrets.choice(string.digits) for _ in range(9))
            account_number = '1' + digits
            
            # Check if account number already exists
            if not Account.query.filter_by(account_number=account_number).first():
                return account_number
    
    def can_debit(self, amount):
        """Check if account can be debited with given amount."""
        if self.is_frozen or self.status != 'active':
            return False, "Account is frozen or inactive"
        
        # Check if user is KYC verified for withdrawals/transfers
        if not self.user.can_perform_transaction():
            return False, "Account holder must complete KYC verification before withdrawals or transfers"
        
        if self.available_balance < amount:
            return False, "Insufficient funds"
        
        if (self.balance - amount) < self.minimum_balance:
            return False, f"Transaction would violate minimum balance requirement of {self.minimum_balance}"
        
        return True, "Transaction allowed"
    
    def can_credit(self, amount):
        """Check if account can be credited with given amount."""
        if self.status == 'closed':
            return False, "Account is closed"
        
        # Allow deposits even if KYC is not verified (deposits are always allowed)
        return True, "Transaction allowed"
    
    def debit(self, amount, description=""):
        """Debit amount from account with validation."""
        can_debit, message = self.can_debit(amount)
        if not can_debit:
            raise ValueError(message)
        
        self.balance -= Decimal(str(amount))
        self.available_balance -= Decimal(str(amount))
        self.last_transaction_date = datetime.utcnow()
        
        # Log the transaction
        self._log_balance_change('debit', amount, description)
    
    def credit(self, amount, description=""):
        """Credit amount to account with validation."""
        can_credit, message = self.can_credit(amount)
        if not can_credit:
            raise ValueError(message)
        
        self.balance += Decimal(str(amount))
        self.available_balance += Decimal(str(amount))
        self.last_transaction_date = datetime.utcnow()
        
        # Log the transaction
        self._log_balance_change('credit', amount, description)
    
    def freeze(self, reason):
        """Freeze account with reason."""
        self.is_frozen = True
        self.freeze_reason = reason
        self.status = 'suspended'
        
        # Log audit event
        from app.models.audit_log import AuditLog
        AuditLog.log_event(
            user_id=self.user_id,
            action='account_freeze',
            details=f"Account {self.account_number} frozen. Reason: {reason}",
            ip_address=None
        )
    
    def unfreeze(self):
        """Unfreeze account."""
        self.is_frozen = False
        self.freeze_reason = None
        self.status = 'active'
        
        # Log audit event
        from app.models.audit_log import AuditLog
        AuditLog.log_event(
            user_id=self.user_id,
            action='account_unfreeze',
            details=f"Account {self.account_number} unfrozen",
            ip_address=None
        )
    
    def get_daily_transaction_total(self):
        """Get total amount of transactions for today."""
        today = datetime.utcnow().date()
        from app.models.transaction import Transaction
        
        total = db.session.query(db.func.sum(Transaction.amount)).filter(
            db.and_(
                Transaction.from_account_id == self.id,
                db.func.date(Transaction.created_at) == today,
                Transaction.status == 'completed'
            )
        ).scalar()
        
        return Decimal(str(total)) if total else Decimal('0.00')
    
    def get_monthly_transaction_total(self):
        """Get total amount of transactions for current month."""
        from datetime import date
        today = date.today()
        first_day = today.replace(day=1)
        
        from app.models.transaction import Transaction
        
        total = db.session.query(db.func.sum(Transaction.amount)).filter(
            db.and_(
                Transaction.from_account_id == self.id,
                db.func.date(Transaction.created_at) >= first_day,
                Transaction.status == 'completed'
            )
        ).scalar()
        
        return Decimal(str(total)) if total else Decimal('0.00')
    
    def check_transaction_limits(self, amount):
        """Check if transaction amount exceeds daily/monthly limits."""
        daily_total = self.get_daily_transaction_total()
        monthly_total = self.get_monthly_transaction_total()
        
        if (daily_total + Decimal(str(amount))) > self.daily_transaction_limit:
            return False, f"Transaction exceeds daily limit of {self.daily_transaction_limit}"
        
        if (monthly_total + Decimal(str(amount))) > self.monthly_transaction_limit:
            return False, f"Transaction exceeds monthly limit of {self.monthly_transaction_limit}"
        
        return True, "Within limits"
    
    def _log_balance_change(self, transaction_type, amount, description):
        """Log balance changes for audit trail."""
        from app.models.audit_log import AuditLog
        AuditLog.log_event(
            user_id=self.user_id,
            action=f'balance_{transaction_type}',
            details=f"Account {self.account_number}: {transaction_type} {amount}. {description}. New balance: {self.balance}",
            ip_address=None
        )
    
    def to_dict(self, include_sensitive=False):
        """Convert account to dictionary representation."""
        data = {
            'id': self.id,
            'account_number': self.account_number,
            'account_type': self.account_type,
            'account_name': self.account_name,
            'balance': float(self.balance),
            'available_balance': float(self.available_balance),
            'currency': self.currency,
            'status': self.status,
            'is_frozen': self.is_frozen,
            'created_at': self.created_at.isoformat(),
            'last_transaction_date': self.last_transaction_date.isoformat() if self.last_transaction_date else None
        }
        
        if include_sensitive:
            data.update({
                'daily_transaction_limit': float(self.daily_transaction_limit),
                'monthly_transaction_limit': float(self.monthly_transaction_limit),
                'minimum_balance': float(self.minimum_balance),
                'freeze_reason': self.freeze_reason
            })
        
        return data
    
    def __repr__(self):
        return f'<Account {self.account_number}>'