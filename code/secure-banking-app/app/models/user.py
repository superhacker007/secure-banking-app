from datetime import datetime, timedelta
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import check_password_hash, generate_password_hash
from app import db
import re

class User(db.Model):
    """User model with enhanced security features."""
    
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(15), unique=True, nullable=False)
    date_of_birth = db.Column(db.Date, nullable=False)
    address = db.Column(db.Text)
    
    # Security fields
    is_active = db.Column(db.Boolean, default=True)
    is_verified = db.Column(db.Boolean, default=False)
    role = db.Column(db.String(20), default='user')  # user, admin, staff
    failed_login_attempts = db.Column(db.Integer, default=0)
    locked_until = db.Column(db.DateTime)
    last_login = db.Column(db.DateTime)
    password_changed_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # KYC fields
    kyc_status = db.Column(db.String(20), default='pending')  # pending, approved, rejected
    kyc_submitted_at = db.Column(db.DateTime)
    kyc_approved_at = db.Column(db.DateTime)
    id_document_type = db.Column(db.String(50))
    id_document_number = db.Column(db.String(100))
    
    # Ghana card document uploads
    ghana_card_front_path = db.Column(db.String(255))  # Path to front image
    ghana_card_back_path = db.Column(db.String(255))   # Path to back image
    document_uploaded_at = db.Column(db.DateTime)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    accounts = db.relationship('Account', back_populates='user', lazy='dynamic', cascade='all, delete-orphan')
    
    def __init__(self, email, username, password, first_name, last_name, phone, date_of_birth, **kwargs):
        self.email = email.lower().strip()
        self.username = username.lower().strip()
        self.first_name = first_name.strip()
        self.last_name = last_name.strip()
        self.phone = phone.strip()
        self.date_of_birth = date_of_birth
        self.set_password(password)
        
        # Set optional fields
        self.address = kwargs.get('address', '').strip()
        self.id_document_type = kwargs.get('id_document_type', '')
        self.id_document_number = kwargs.get('id_document_number', '')
    
    def set_password(self, password):
        """Hash and set password with validation."""
        if not self.is_password_valid(password):
            raise ValueError("Password does not meet security requirements")
        
        self.password_hash = generate_password_hash(password).decode('utf-8')
        self.password_changed_at = datetime.utcnow()
    
    def check_password(self, password):
        """Check if provided password matches hash."""
        return check_password_hash(self.password_hash, password)
    
    @staticmethod
    def is_password_valid(password):
        """Validate password strength."""
        if len(password) < 8:
            return False
        
        # Must contain at least one uppercase, lowercase, digit, and special character
        if not re.search(r'[A-Z]', password):
            return False
        if not re.search(r'[a-z]', password):
            return False
        if not re.search(r'\d', password):
            return False
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
            return False
        
        return True
    
    @staticmethod
    def is_email_valid(email):
        """Validate email format."""
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return re.match(email_pattern, email) is not None
    
    def is_account_locked(self):
        """Check if account is temporarily locked."""
        if self.locked_until and datetime.utcnow() < self.locked_until:
            return True
        return False
    
    def increment_failed_login(self):
        """Increment failed login attempts and lock if necessary."""
        self.failed_login_attempts += 1
        
        if self.failed_login_attempts >= 5:  # Max attempts from config
            self.locked_until = datetime.utcnow() + timedelta(minutes=30)  # Lock duration from config
        
        db.session.commit()
    
    def reset_failed_login(self):
        """Reset failed login attempts after successful login."""
        self.failed_login_attempts = 0
        self.locked_until = None
        self.last_login = datetime.utcnow()
        db.session.commit()
    
    def can_perform_transaction(self):
        """Check if user can perform financial transactions."""
        return (self.is_active and 
                self.is_verified and 
                self.kyc_status == 'approved' and 
                not self.is_account_locked())
    
    def approve_kyc(self):
        """Approve user's KYC verification."""
        self.kyc_status = 'approved'
        self.kyc_approved_at = datetime.utcnow()
        db.session.commit()
    
    def reject_kyc(self):
        """Reject user's KYC verification."""
        self.kyc_status = 'rejected'
        db.session.commit()
    
    def to_dict(self, include_sensitive=False):
        """Convert user to dictionary representation."""
        data = {
            'id': self.id,
            'email': self.email,
            'username': self.username,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'phone': self.phone,
            'role': self.role,
            'is_active': self.is_active,
            'is_verified': self.is_verified,
            'kyc_status': self.kyc_status,
            'created_at': self.created_at.isoformat(),
            'last_login': self.last_login.isoformat() if self.last_login else None
        }
        
        if include_sensitive:
            data.update({
                'date_of_birth': self.date_of_birth.isoformat(),
                'address': self.address,
                'failed_login_attempts': self.failed_login_attempts,
                'locked_until': self.locked_until.isoformat() if self.locked_until else None
            })
        
        return data
    
    def is_admin(self):
        """Check if user has admin role."""
        return self.role == 'admin'
    
    def __repr__(self):
        return f'<User {self.username}>'