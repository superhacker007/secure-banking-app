import pytest
import json
from decimal import Decimal
from app import create_app, db
from app.models.user import User
from app.models.account import Account
from app.models.audit_log import AuditLog

@pytest.fixture
def app():
    """Create test application."""
    app = create_app('testing')
    app.config['TESTING'] = True
    
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()

@pytest.fixture
def client(app):
    """Create test client."""
    return app.test_client()

@pytest.fixture
def authenticated_user(client, app):
    """Create authenticated user and return token."""
    user_data = {
        'email': 'test@example.com',
        'username': 'testuser',
        'password': 'SecurePass123!',
        'first_name': 'Test',
        'last_name': 'User',
        'phone': '233244123456',
        'date_of_birth': '1990-01-01'
    }
    
    # Register user
    response = client.post('/api/auth/register',
                          data=json.dumps(user_data),
                          content_type='application/json')
    
    token = json.loads(response.data)['access_token']
    user_id = json.loads(response.data)['user']['id']
    
    # Approve KYC for testing
    with app.app_context():
        user = User.query.get(user_id)
        user.approve_kyc()
    
    return {
        'token': token,
        'user_id': user_id,
        'headers': {'Authorization': f'Bearer {token}'}
    }

class TestSecurityHeaders:
    """Test security headers implementation."""
    
    def test_security_headers_present(self, client):
        """Test that security headers are present in responses."""
        response = client.get('/health')
        
        # Check for security headers
        assert 'X-Content-Type-Options' in response.headers
        assert 'X-Frame-Options' in response.headers
        assert 'X-XSS-Protection' in response.headers
        assert 'Strict-Transport-Security' in response.headers
        assert 'Content-Security-Policy' in response.headers

class TestRateLimiting:
    """Test rate limiting implementation."""
    
    def test_registration_rate_limit(self, client):
        """Test rate limiting on registration endpoint."""
        user_data = {
            'email': 'test{}@example.com',
            'username': 'testuser{}',
            'password': 'SecurePass123!',
            'first_name': 'Test',
            'last_name': 'User',
            'phone': '23324412345{}',
            'date_of_birth': '1990-01-01'
        }
        
        # Make 6 registration attempts (limit is 5 per minute)
        for i in range(6):
            data = {k: v.format(i) if '{}' in str(v) else v for k, v in user_data.items()}
            response = client.post('/api/auth/register',
                                  data=json.dumps(data),
                                  content_type='application/json')
            
            if i < 5:
                assert response.status_code in [201, 409]  # Success or duplicate
            else:
                assert response.status_code == 429  # Too Many Requests

class TestInputValidation:
    """Test input validation and sanitization."""
    
    def test_sql_injection_prevention(self, client):
        """Test protection against SQL injection attempts."""
        malicious_data = {
            'identifier': "'; DROP TABLE users; --",
            'password': 'password'
        }
        
        response = client.post('/api/auth/login',
                              data=json.dumps(malicious_data),
                              content_type='application/json')
        
        # Should return 401 (invalid credentials) not 500 (server error)
        assert response.status_code == 401
    
    def test_xss_prevention(self, client, authenticated_user):
        """Test XSS prevention in user inputs."""
        malicious_script = '<script>alert("xss")</script>'
        
        account_data = {
            'account_type': 'savings',
            'account_name': malicious_script,
            'currency': 'GHS'
        }
        
        response = client.post('/api/accounts/',
                              data=json.dumps(account_data),
                              content_type='application/json',
                              headers=authenticated_user['headers'])
        
        # Should either sanitize input or reject it
        if response.status_code == 201:
            data = json.loads(response.data)
            # Script tags should be escaped or removed
            assert '<script>' not in data['account']['account_name']

class TestDataEncryption:
    """Test data encryption and secure storage."""
    
    def test_password_hashing(self, app):
        """Test that passwords are properly hashed."""
        with app.app_context():
            from datetime import date
            user = User(
                email='test@example.com',
                username='testuser',
                password='SecurePass123!',
                first_name='Test',
                last_name='User',
                phone='233244123456',
                date_of_birth=date(1990, 1, 1)
            )
            
            # Password should be hashed, not stored in plaintext
            assert user.password_hash != 'SecurePass123!'
            assert user.check_password('SecurePass123!')
            assert not user.check_password('wrongpassword')

class TestTransactionSecurity:
    """Test transaction security measures."""
    
    def test_transaction_amount_limits(self, client, authenticated_user, app):
        """Test transaction amount limits enforcement."""
        # Create account first
        with app.app_context():
            account = Account(
                user_id=authenticated_user['user_id'],
                account_type='savings',
                account_name='Test Account',
                currency='GHS'
            )
            account.balance = Decimal('100000.00')
            account.available_balance = Decimal('100000.00')
            db.session.add(account)
            db.session.commit()
            account_id = account.id
        
        # Try withdrawal exceeding daily limit
        withdrawal_data = {
            'account_id': account_id,
            'amount': 60000.00,  # Exceeds default daily limit
            'description': 'Large withdrawal test'
        }
        
        response = client.post('/api/transactions/withdrawal',
                              data=json.dumps(withdrawal_data),
                              content_type='application/json',
                              headers=authenticated_user['headers'])
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'limit' in data['message'].lower()

class TestAuditLogging:
    """Test comprehensive audit logging."""
    
    def test_login_audit_logging(self, client, app):
        """Test that login attempts are properly logged."""
        # Register user first
        user_data = {
            'email': 'test@example.com',
            'username': 'testuser',
            'password': 'SecurePass123!',
            'first_name': 'Test',
            'last_name': 'User',
            'phone': '233244123456',
            'date_of_birth': '1990-01-01'
        }
        
        client.post('/api/auth/register',
                   data=json.dumps(user_data),
                   content_type='application/json')
        
        # Successful login
        login_data = {
            'identifier': user_data['email'],
            'password': user_data['password']
        }
        
        response = client.post('/api/auth/login',
                              data=json.dumps(login_data),
                              content_type='application/json')
        
        # Check audit log
        with app.app_context():
            audit_logs = AuditLog.query.filter(
                AuditLog.action == 'login_success'
            ).all()
            assert len(audit_logs) > 0
    
    def test_failed_login_audit_logging(self, client, app):
        """Test that failed login attempts are logged."""
        login_data = {
            'identifier': 'nonexistent@example.com',
            'password': 'wrongpassword'
        }
        
        client.post('/api/auth/login',
                   data=json.dumps(login_data),
                   content_type='application/json')
        
        # Check audit log
        with app.app_context():
            audit_logs = AuditLog.query.filter(
                AuditLog.action.like('%login_failed%')
            ).all()
            assert len(audit_logs) > 0

class TestComplianceFeatures:
    """Test PCI DSS and banking compliance features."""
    
    def test_sensitive_data_masking(self, client, authenticated_user):
        """Test that sensitive data is properly masked in responses."""
        response = client.get('/api/auth/profile',
                             headers=authenticated_user['headers'])
        
        assert response.status_code == 200
        data = json.loads(response.data)
        
        # Sensitive fields should not be fully exposed
        user_data = data['user']
        assert 'password_hash' not in user_data
        assert 'failed_login_attempts' not in user_data  # Unless include_sensitive=True
    
    def test_transaction_risk_scoring(self, app):
        """Test transaction risk scoring functionality."""
        with app.app_context():
            from app.models.transaction import Transaction
            
            # High-risk transaction (large amount, off-hours)
            high_risk_tx = Transaction(
                transaction_type='transfer',
                amount=Decimal('75000.00'),  # Large amount
                description='High risk test',
                initiated_by=1
            )
            
            # Risk score should be calculated
            assert high_risk_tx.risk_score > 0
            assert high_risk_tx.requires_approval

class TestSecurityAlerts:
    """Test security alert and monitoring systems."""
    
    def test_suspicious_activity_detection(self, client, app):
        """Test detection of suspicious activities."""
        user_data = {
            'email': 'test@example.com',
            'username': 'testuser',
            'password': 'SecurePass123!',
            'first_name': 'Test',
            'last_name': 'User',
            'phone': '233244123456',
            'date_of_birth': '1990-01-01'
        }
        
        # Register user
        client.post('/api/auth/register',
                   data=json.dumps(user_data),
                   content_type='application/json')
        
        # Multiple failed login attempts should trigger security alert
        login_data = {
            'identifier': user_data['email'],
            'password': 'wrongpassword'
        }
        
        for _ in range(3):
            client.post('/api/auth/login',
                       data=json.dumps(login_data),
                       content_type='application/json')
        
        # Check for security alerts
        with app.app_context():
            security_alerts = AuditLog.query.filter(
                AuditLog.security_alert == True
            ).all()
            assert len(security_alerts) > 0