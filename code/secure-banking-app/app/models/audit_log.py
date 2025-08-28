from datetime import datetime
from app import db
import json

class AuditLog(db.Model):
    """Comprehensive audit logging for all banking operations."""
    
    __tablename__ = 'audit_logs'
    
    SEVERITY_LEVELS = ['info', 'warning', 'error', 'critical']
    
    id = db.Column(db.Integer, primary_key=True)
    
    # User and session information
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    session_id = db.Column(db.String(100))
    ip_address = db.Column(db.String(45))  # IPv6 compatible
    user_agent = db.Column(db.Text)
    
    # Action details
    action = db.Column(db.String(100), nullable=False, index=True)
    resource_type = db.Column(db.String(50), index=True)  # user, account, transaction, etc.
    resource_id = db.Column(db.Integer)  # ID of the affected resource
    
    # Event details
    severity = db.Column(db.String(20), default='info', nullable=False)
    details = db.Column(db.Text)
    additional_data = db.Column(db.JSON)  # Store structured data
    
    # Context information
    endpoint = db.Column(db.String(255))  # API endpoint or URL
    method = db.Column(db.String(10))  # HTTP method
    status_code = db.Column(db.Integer)  # HTTP status code
    
    # Request/Response data (for API calls)
    request_data = db.Column(db.JSON)
    response_data = db.Column(db.JSON)
    
    # Timing information
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    processing_time_ms = db.Column(db.Integer)  # Time taken to process request
    
    # Security flags
    is_suspicious = db.Column(db.Boolean, default=False, index=True)
    security_alert = db.Column(db.Boolean, default=False)
    compliance_flag = db.Column(db.Boolean, default=False)
    
    # Relationships
    user = db.relationship('User', backref=db.backref('audit_logs', lazy='dynamic'))
    
    def __init__(self, action, user_id=None, **kwargs):
        self.action = action
        self.user_id = user_id
        
        # Set optional parameters
        self.session_id = kwargs.get('session_id')
        self.ip_address = kwargs.get('ip_address')
        self.user_agent = kwargs.get('user_agent')
        self.resource_type = kwargs.get('resource_type')
        self.resource_id = kwargs.get('resource_id')
        self.severity = kwargs.get('severity', 'info')
        self.details = kwargs.get('details')
        self.additional_data = kwargs.get('additional_data', {})
        self.endpoint = kwargs.get('endpoint')
        self.method = kwargs.get('method')
        self.status_code = kwargs.get('status_code')
        self.processing_time_ms = kwargs.get('processing_time_ms')
        
        # Security flags
        self.is_suspicious = kwargs.get('is_suspicious', False)
        self.security_alert = kwargs.get('security_alert', False)
        self.compliance_flag = kwargs.get('compliance_flag', False)
        
        # Automatically flag certain actions as requiring compliance review
        compliance_actions = [
            'large_transaction', 'interbank_transfer', 'account_freeze', 
            'kyc_approval', 'suspicious_activity', 'multiple_failed_login'
        ]
        if action in compliance_actions:
            self.compliance_flag = True
    
    @classmethod
    def log_event(cls, action, user_id=None, **kwargs):
        """
        Convenient class method to log an event.
        
        Args:
            action (str): The action being performed
            user_id (int): User ID performing the action
            **kwargs: Additional event data
        
        Returns:
            AuditLog: The created audit log entry
        """
        log_entry = cls(action=action, user_id=user_id, **kwargs)
        db.session.add(log_entry)
        
        try:
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            # Log to system logger as fallback
            import logging
            logging.error(f"Failed to write audit log: {str(e)}")
        
        return log_entry
    
    @classmethod
    def log_user_action(cls, user_id, action, details=None, **kwargs):
        """Log user-specific actions."""
        return cls.log_event(
            action=f'user_{action}',
            user_id=user_id,
            resource_type='user',
            resource_id=user_id,
            details=details,
            **kwargs
        )
    
    @classmethod
    def log_account_action(cls, user_id, account_id, action, details=None, **kwargs):
        """Log account-specific actions."""
        return cls.log_event(
            action=f'account_{action}',
            user_id=user_id,
            resource_type='account',
            resource_id=account_id,
            details=details,
            **kwargs
        )
    
    @classmethod
    def log_transaction_action(cls, user_id, transaction_id, action, details=None, **kwargs):
        """Log transaction-specific actions."""
        return cls.log_event(
            action=f'transaction_{action}',
            user_id=user_id,
            resource_type='transaction',
            resource_id=transaction_id,
            details=details,
            **kwargs
        )
    
    @classmethod
    def log_security_event(cls, action, user_id=None, severity='warning', details=None, **kwargs):
        """Log security-related events."""
        return cls.log_event(
            action=f'security_{action}',
            user_id=user_id,
            severity=severity,
            details=details,
            is_suspicious=True,
            security_alert=True,
            **kwargs
        )
    
    @classmethod
    def log_api_request(cls, user_id, endpoint, method, status_code, processing_time=None, **kwargs):
        """Log API requests."""
        return cls.log_event(
            action='api_request',
            user_id=user_id,
            endpoint=endpoint,
            method=method,
            status_code=status_code,
            processing_time_ms=processing_time,
            **kwargs
        )
    
    @classmethod
    def log_login_attempt(cls, user_id, success=True, ip_address=None, user_agent=None, **kwargs):
        """Log login attempts."""
        action = 'login_success' if success else 'login_failed'
        severity = 'info' if success else 'warning'
        
        return cls.log_event(
            action=action,
            user_id=user_id,
            severity=severity,
            ip_address=ip_address,
            user_agent=user_agent,
            is_suspicious=not success,
            **kwargs
        )
    
    @classmethod
    def log_password_change(cls, user_id, ip_address=None, **kwargs):
        """Log password changes."""
        return cls.log_event(
            action='password_change',
            user_id=user_id,
            resource_type='user',
            resource_id=user_id,
            severity='info',
            ip_address=ip_address,
            details='User password changed',
            **kwargs
        )
    
    @classmethod
    def log_account_lockout(cls, user_id, reason, ip_address=None, **kwargs):
        """Log account lockouts."""
        return cls.log_event(
            action='account_lockout',
            user_id=user_id,
            resource_type='user',
            resource_id=user_id,
            severity='warning',
            details=f'Account locked: {reason}',
            ip_address=ip_address,
            security_alert=True,
            **kwargs
        )
    
    @classmethod
    def log_suspicious_activity(cls, user_id, activity_type, details, ip_address=None, **kwargs):
        """Log suspicious activities."""
        return cls.log_event(
            action='suspicious_activity',
            user_id=user_id,
            severity='critical',
            details=f'{activity_type}: {details}',
            ip_address=ip_address,
            is_suspicious=True,
            security_alert=True,
            compliance_flag=True,
            **kwargs
        )
    
    @classmethod
    def get_user_activity(cls, user_id, limit=100, days=30):
        """Get recent activity for a user."""
        from datetime import timedelta
        
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        return cls.query.filter(
            cls.user_id == user_id,
            cls.created_at >= cutoff_date
        ).order_by(cls.created_at.desc()).limit(limit).all()
    
    @classmethod
    def get_security_alerts(cls, limit=100, unresolved_only=True):
        """Get security alerts."""
        query = cls.query.filter(cls.security_alert == True)
        
        if unresolved_only:
            # In a full implementation, you might have a resolution status
            # For now, we'll just get recent alerts
            from datetime import timedelta
            cutoff_date = datetime.utcnow() - timedelta(days=7)
            query = query.filter(cls.created_at >= cutoff_date)
        
        return query.order_by(cls.created_at.desc()).limit(limit).all()
    
    @classmethod
    def get_compliance_events(cls, limit=100, days=30):
        """Get events requiring compliance review."""
        from datetime import timedelta
        
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        return cls.query.filter(
            cls.compliance_flag == True,
            cls.created_at >= cutoff_date
        ).order_by(cls.created_at.desc()).limit(limit).all()
    
    @classmethod
    def get_failed_transactions(cls, limit=100, days=7):
        """Get failed transaction events."""
        from datetime import timedelta
        
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        return cls.query.filter(
            cls.action.like('%failed%'),
            cls.resource_type.in_(['transaction', 'mobile_money_transaction', 'interbank_transaction']),
            cls.created_at >= cutoff_date
        ).order_by(cls.created_at.desc()).limit(limit).all()
    
    @classmethod
    def log_admin_action(cls, admin_user_id, action, target_user_id=None, details=None, **kwargs):
        """Log admin-specific actions."""
        return cls.log_event(
            action=f'admin_{action}',
            user_id=admin_user_id,
            resource_type='user' if target_user_id else 'system',
            resource_id=target_user_id,
            details=details,
            severity='info',
            additional_data={'admin_action': True},
            **kwargs
        )
    
    def mark_as_reviewed(self, reviewed_by_user_id):
        """Mark security alert as reviewed."""
        if not self.additional_data:
            self.additional_data = {}
        
        self.additional_data['reviewed'] = True
        self.additional_data['reviewed_by'] = reviewed_by_user_id
        self.additional_data['reviewed_at'] = datetime.utcnow().isoformat()
        
        db.session.commit()
    
    def add_note(self, note, added_by_user_id):
        """Add a note to the audit log entry."""
        if not self.additional_data:
            self.additional_data = {}
        
        if 'notes' not in self.additional_data:
            self.additional_data['notes'] = []
        
        self.additional_data['notes'].append({
            'note': note,
            'added_by': added_by_user_id,
            'added_at': datetime.utcnow().isoformat()
        })
        
        db.session.commit()
    
    def to_dict(self, include_sensitive=False):
        """Convert audit log to dictionary representation."""
        data = {
            'id': self.id,
            'action': self.action,
            'resource_type': self.resource_type,
            'resource_id': self.resource_id,
            'severity': self.severity,
            'details': self.details,
            'created_at': self.created_at.isoformat(),
            'is_suspicious': self.is_suspicious,
            'security_alert': self.security_alert,
            'compliance_flag': self.compliance_flag
        }
        
        if include_sensitive:
            data.update({
                'user_id': self.user_id,
                'session_id': self.session_id,
                'ip_address': self.ip_address,
                'user_agent': self.user_agent,
                'endpoint': self.endpoint,
                'method': self.method,
                'status_code': self.status_code,
                'processing_time_ms': self.processing_time_ms,
                'additional_data': self.additional_data
            })
        
        return data
    
    def __repr__(self):
        return f'<AuditLog {self.action} by User {self.user_id} at {self.created_at}>'