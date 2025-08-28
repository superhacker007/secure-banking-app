import pytest
import json
from datetime import date
from app import create_app, db
from app.models.user import User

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
def sample_user_data():
    """Sample user data for testing."""
    return {
        'email': 'test@example.com',
        'username': 'testuser',
        'password': 'SecurePass123!',
        'first_name': 'Test',
        'last_name': 'User',
        'phone': '233244123456',
        'date_of_birth': '1990-01-01'
    }

class TestAuthentication:
    """Test authentication endpoints."""
    
    def test_user_registration_success(self, client, sample_user_data):
        """Test successful user registration."""
        response = client.post('/api/auth/register', 
                             data=json.dumps(sample_user_data),
                             content_type='application/json')
        
        assert response.status_code == 201
        data = json.loads(response.data)
        assert 'access_token' in data
        assert 'refresh_token' in data
        assert data['user']['email'] == sample_user_data['email']
    
    def test_user_registration_duplicate_email(self, client, sample_user_data):
        """Test registration with duplicate email."""
        # Create first user
        client.post('/api/auth/register',
                   data=json.dumps(sample_user_data),
                   content_type='application/json')
        
        # Try to create second user with same email
        response = client.post('/api/auth/register',
                             data=json.dumps(sample_user_data),
                             content_type='application/json')
        
        assert response.status_code == 409
    
    def test_user_registration_weak_password(self, client, sample_user_data):
        """Test registration with weak password."""
        sample_user_data['password'] = 'weak'
        
        response = client.post('/api/auth/register',
                             data=json.dumps(sample_user_data),
                             content_type='application/json')
        
        assert response.status_code == 400
    
    def test_user_login_success(self, client, sample_user_data):
        """Test successful user login."""
        # Register user first
        client.post('/api/auth/register',
                   data=json.dumps(sample_user_data),
                   content_type='application/json')
        
        # Login
        login_data = {
            'identifier': sample_user_data['email'],
            'password': sample_user_data['password']
        }
        
        response = client.post('/api/auth/login',
                             data=json.dumps(login_data),
                             content_type='application/json')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert 'access_token' in data
        assert 'refresh_token' in data
    
    def test_user_login_invalid_credentials(self, client, sample_user_data):
        """Test login with invalid credentials."""
        # Register user first
        client.post('/api/auth/register',
                   data=json.dumps(sample_user_data),
                   content_type='application/json')
        
        # Login with wrong password
        login_data = {
            'identifier': sample_user_data['email'],
            'password': 'wrongpassword'
        }
        
        response = client.post('/api/auth/login',
                             data=json.dumps(login_data),
                             content_type='application/json')
        
        assert response.status_code == 401
    
    def test_password_change_success(self, client, sample_user_data):
        """Test successful password change."""
        # Register and login
        reg_response = client.post('/api/auth/register',
                                  data=json.dumps(sample_user_data),
                                  content_type='application/json')
        
        token = json.loads(reg_response.data)['access_token']
        
        # Change password
        password_data = {
            'current_password': sample_user_data['password'],
            'new_password': 'NewSecurePass123!'
        }
        
        headers = {'Authorization': f'Bearer {token}'}
        response = client.post('/api/auth/change-password',
                             data=json.dumps(password_data),
                             content_type='application/json',
                             headers=headers)
        
        assert response.status_code == 200

class TestPasswordSecurity:
    """Test password security requirements."""
    
    def test_password_validation(self):
        """Test password validation logic."""
        # Valid password
        assert User.is_password_valid('SecurePass123!')
        
        # Too short
        assert not User.is_password_valid('short')
        
        # Missing uppercase
        assert not User.is_password_valid('securepass123!')
        
        # Missing lowercase
        assert not User.is_password_valid('SECUREPASS123!')
        
        # Missing digit
        assert not User.is_password_valid('SecurePass!')
        
        # Missing special character
        assert not User.is_password_valid('SecurePass123')
    
    def test_email_validation(self):
        """Test email validation logic."""
        # Valid emails
        assert User.is_email_valid('test@example.com')
        assert User.is_email_valid('user.name@domain.co.uk')
        
        # Invalid emails
        assert not User.is_email_valid('invalid-email')
        assert not User.is_email_valid('test@')
        assert not User.is_email_valid('@example.com')

class TestAccountLocking:
    """Test account locking functionality."""
    
    def test_account_lockout_after_failed_attempts(self, client, sample_user_data, app):
        """Test account lockout after multiple failed login attempts."""
        # Register user first
        client.post('/api/auth/register',
                   data=json.dumps(sample_user_data),
                   content_type='application/json')
        
        # Make 5 failed login attempts
        login_data = {
            'identifier': sample_user_data['email'],
            'password': 'wrongpassword'
        }
        
        for i in range(5):
            response = client.post('/api/auth/login',
                                 data=json.dumps(login_data),
                                 content_type='application/json')
            assert response.status_code == 401
        
        # 6th attempt should return account locked
        response = client.post('/api/auth/login',
                             data=json.dumps(login_data),
                             content_type='application/json')
        
        assert response.status_code == 423  # Locked