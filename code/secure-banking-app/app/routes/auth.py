from datetime import datetime, date
import os
from werkzeug.utils import secure_filename
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import (
    jwt_required, create_access_token, create_refresh_token,
    get_jwt_identity, get_jwt
)
from marshmallow import Schema, fields, ValidationError, validates_schema
from app import db, bcrypt, limiter
from app.models.user import User
from app.models.account import Account
from app.models.audit_log import AuditLog
import re

auth_bp = Blueprint('auth', __name__)

# Validation schemas
class UserRegistrationSchema(Schema):
    email = fields.Email(required=True)
    username = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 3)
    password = fields.Str(required=True, validate=lambda x: len(x) >= 8)
    first_name = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 2)
    last_name = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 2)
    phone = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 10)
    date_of_birth = fields.Date(required=True)
    address = fields.Str(load_default='')
    id_document_type = fields.Str(load_default='')
    id_document_number = fields.Str(load_default='')
    
    @validates_schema
    def validate_age(self, data, **kwargs):
        if 'date_of_birth' in data:
            today = date.today()
            age = today.year - data['date_of_birth'].year - (
                (today.month, today.day) < (data['date_of_birth'].month, data['date_of_birth'].day)
            )
            if age < 18:
                raise ValidationError('Must be at least 18 years old')
    
    @validates_schema
    def validate_phone(self, data, **kwargs):
        if 'phone' in data:
            phone = data['phone']
            # Basic phone validation - adjust regex for your region
            if not re.match(r'^(\+233|233|0)[0-9]{9}$', phone.replace(' ', '').replace('-', '')):
                raise ValidationError('Invalid phone number format')

class UserLoginSchema(Schema):
    identifier = fields.Str(required=True)  # Can be email or username
    password = fields.Str(required=True)

class PasswordChangeSchema(Schema):
    current_password = fields.Str(required=True)
    new_password = fields.Str(required=True, validate=lambda x: len(x) >= 8)

def get_client_ip():
    """Get client IP address considering proxy headers."""
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0].strip()
    elif request.headers.get('X-Real-IP'):
        return request.headers.get('X-Real-IP')
    else:
        return request.remote_addr

def get_user_agent():
    """Get user agent string."""
    return request.headers.get('User-Agent', 'Unknown')

@auth_bp.route('/register', methods=['POST'])
@limiter.limit("5 per minute")
def register():
    """Register a new user with enhanced security validation."""
    try:
        # Validate input data
        schema = UserRegistrationSchema()
        user_data = schema.load(request.json)
        
        # Check if user already exists
        existing_user = User.query.filter(
            (User.email == user_data['email'].lower()) |
            (User.username == user_data['username'].lower()) |
            (User.phone == user_data['phone'])
        ).first()
        
        if existing_user:
            # Log attempted registration with existing credentials
            AuditLog.log_security_event(
                'registration_attempt_duplicate',
                severity='warning',
                details=f"Registration attempt with existing credentials: {user_data.get('email', '')}",
                ip_address=get_client_ip(),
                additional_data={'attempted_email': user_data['email']}
            )
            
            return jsonify({
                'message': 'User with this email, username, or phone number already exists'
            }), 409
        
        # Validate password strength
        if not User.is_password_valid(user_data['password']):
            return jsonify({
                'message': 'Password must contain at least 8 characters including uppercase, lowercase, digit, and special character'
            }), 400
        
        # Create new user
        user = User(
            email=user_data['email'],
            username=user_data['username'],
            password=user_data['password'],
            first_name=user_data['first_name'],
            last_name=user_data['last_name'],
            phone=user_data['phone'],
            date_of_birth=user_data['date_of_birth'],
            address=user_data.get('address', ''),
            id_document_type=user_data.get('id_document_type', ''),
            id_document_number=user_data.get('id_document_number', '')
        )
        
        db.session.add(user)
        db.session.flush()  # Get user ID before creating account
        
        # Automatically create a primary savings account for the user
        primary_account = Account(
            user_id=user.id,
            account_type='savings',
            account_name=f"{user.first_name} {user.last_name} - Primary Account",
            currency='GHS',
            status='pending'  # Account starts as pending until KYC is verified
        )
        
        db.session.add(primary_account)
        db.session.commit()
        
        # Log successful registration and account creation
        AuditLog.log_user_action(
            user.id,
            'registration',
            details=f"User registered: {user.email} with primary account {primary_account.account_number}",
            ip_address=get_client_ip(),
            user_agent=get_user_agent()
        )
        
        # Create access tokens with string identity
        access_token = create_access_token(identity=str(user.id))
        refresh_token = create_refresh_token(identity=str(user.id))
        
        return jsonify({
            'message': 'User registered successfully',
            'user': user.to_dict(),
            'primary_account': primary_account.to_dict(),
            'access_token': access_token,
            'refresh_token': refresh_token
        }), 201
        
    except ValidationError as e:
        return jsonify({'message': 'Validation error', 'errors': e.messages}), 400
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Registration error: {str(e)}")
        return jsonify({'message': 'Registration failed'}), 500

@auth_bp.route('/login', methods=['POST'])
@limiter.limit("10 per minute")
def login():
    """User login with account lockout and audit logging."""
    try:
        # Validate input data
        schema = UserLoginSchema()
        login_data = schema.load(request.json)
        
        identifier = login_data['identifier'].lower().strip()
        password = login_data['password']
        
        # Find user by email or username
        user = User.query.filter(
            (User.email == identifier) | (User.username == identifier)
        ).first()
        
        if not user:
            # Log failed login attempt
            AuditLog.log_security_event(
                'login_failed_user_not_found',
                severity='warning',
                details=f"Login attempt with non-existent identifier: {identifier}",
                ip_address=get_client_ip(),
                user_agent=get_user_agent()
            )
            
            return jsonify({'message': 'Invalid credentials'}), 401
        
        # Check if account is locked
        if user.is_account_locked():
            AuditLog.log_security_event(
                'login_attempt_locked_account',
                user_id=user.id,
                severity='warning',
                details=f"Login attempt on locked account: {user.email}",
                ip_address=get_client_ip()
            )
            
            return jsonify({
                'message': 'Account is temporarily locked due to multiple failed login attempts'
            }), 423
        
        # Check if account is active
        if not user.is_active:
            AuditLog.log_security_event(
                'login_attempt_inactive_account',
                user_id=user.id,
                severity='warning',
                details=f"Login attempt on inactive account: {user.email}",
                ip_address=get_client_ip()
            )
            
            return jsonify({'message': 'Account is inactive'}), 403
        
        # Verify password
        if not user.check_password(password):
            user.increment_failed_login()
            
            AuditLog.log_login_attempt(
                user.id,
                success=False,
                ip_address=get_client_ip(),
                user_agent=get_user_agent(),
                details=f"Failed login attempt {user.failed_login_attempts}/5"
            )
            
            return jsonify({'message': 'Invalid credentials'}), 401
        
        # Successful login
        user.reset_failed_login()
        
        # Create tokens with string identity
        access_token = create_access_token(identity=str(user.id))
        refresh_token = create_refresh_token(identity=str(user.id))
        
        # Log successful login
        AuditLog.log_login_attempt(
            user.id,
            success=True,
            ip_address=get_client_ip(),
            user_agent=get_user_agent()
        )
        
        return jsonify({
            'message': 'Login successful',
            'user': user.to_dict(),
            'access_token': access_token,
            'refresh_token': refresh_token
        }), 200
        
    except ValidationError as e:
        return jsonify({'message': 'Validation error', 'errors': e.messages}), 400
    except Exception as e:
        current_app.logger.error(f"Login error: {str(e)}")
        return jsonify({'message': 'Login failed'}), 500

@auth_bp.route('/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    """Refresh access token using refresh token."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({'message': 'Invalid user'}), 401
        
        new_token = create_access_token(identity=str(user_id))
        
        AuditLog.log_user_action(
            user_id,
            'token_refresh',
            ip_address=get_client_ip()
        )
        
        return jsonify({'access_token': new_token}), 200
        
    except Exception as e:
        current_app.logger.error(f"Token refresh error: {str(e)}")
        return jsonify({'message': 'Token refresh failed'}), 500

@auth_bp.route('/logout', methods=['POST'])
@jwt_required()
def logout():
    """Logout user and blacklist token."""
    try:
        user_id = get_jwt_identity()
        jti = get_jwt()['jti']
        
        # Add token to Redis blacklist
        current_app.redis_client.set(f"blacklisted_token:{jti}", "true", ex=900)  # Expire after 15 minutes
        
        AuditLog.log_user_action(
            user_id,
            'logout',
            ip_address=get_client_ip()
        )
        
        return jsonify({'message': 'Successfully logged out'}), 200
        
    except Exception as e:
        current_app.logger.error(f"Logout error: {str(e)}")
        return jsonify({'message': 'Logout failed'}), 500

@auth_bp.route('/change-password', methods=['POST'])
@jwt_required()
@limiter.limit("3 per hour")
def change_password():
    """Change user password with validation."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'message': 'User not found'}), 404
        
        # Validate input data
        schema = PasswordChangeSchema()
        password_data = schema.load(request.json)
        
        # Verify current password
        if not user.check_password(password_data['current_password']):
            AuditLog.log_security_event(
                'password_change_failed',
                user_id=user_id,
                severity='warning',
                details='Password change attempt with incorrect current password',
                ip_address=get_client_ip()
            )
            
            return jsonify({'message': 'Current password is incorrect'}), 400
        
        # Validate new password
        if not User.is_password_valid(password_data['new_password']):
            return jsonify({
                'message': 'New password must contain at least 8 characters including uppercase, lowercase, digit, and special character'
            }), 400
        
        # Check if new password is different from current
        if user.check_password(password_data['new_password']):
            return jsonify({'message': 'New password must be different from current password'}), 400
        
        # Update password
        user.set_password(password_data['new_password'])
        db.session.commit()
        
        # Log password change
        AuditLog.log_password_change(
            user_id,
            ip_address=get_client_ip()
        )
        
        return jsonify({'message': 'Password changed successfully'}), 200
        
    except ValidationError as e:
        return jsonify({'message': 'Validation error', 'errors': e.messages}), 400
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Password change error: {str(e)}")
        return jsonify({'message': 'Password change failed'}), 500

@auth_bp.route('/profile', methods=['GET'])
@jwt_required()
def get_profile():
    """Get current user profile."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'message': 'User not found'}), 404
        
        return jsonify({'user': user.to_dict(include_sensitive=True)}), 200
        
    except Exception as e:
        current_app.logger.error(f"Get profile error: {str(e)}")
        return jsonify({'message': 'Failed to fetch profile'}), 500

@auth_bp.route('/verify-kyc', methods=['POST'])
@jwt_required()
@limiter.limit("3 per hour")
def submit_kyc():
    """Submit KYC documentation for verification."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'message': 'User not found'}), 404
        
        if user.kyc_status == 'approved':
            return jsonify({'message': 'KYC already approved'}), 400
        
        # In a real implementation, this would handle file uploads
        # For now, we'll just mark as submitted
        user.kyc_status = 'pending'
        user.kyc_submitted_at = datetime.utcnow()
        db.session.commit()
        
        # Log KYC submission
        AuditLog.log_user_action(
            user_id,
            'kyc_submission',
            details='KYC documentation submitted for review',
            compliance_flag=True
        )
        
        return jsonify({'message': 'KYC documentation submitted for review'}), 200
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"KYC submission error: {str(e)}")
        return jsonify({'message': 'KYC submission failed'}), 500

@auth_bp.route('/security/activity', methods=['GET'])
@jwt_required()
def get_security_activity():
    """Get user's recent security activity."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'message': 'User not found'}), 404
        
        # Get recent activity
        activities = AuditLog.get_user_activity(user_id, limit=50, days=30)
        
        activity_list = []
        for activity in activities:
            activity_dict = activity.to_dict()
            # Remove sensitive information for user view
            activity_dict.pop('user_agent', None)
            activity_dict.pop('additional_data', None)
            activity_list.append(activity_dict)
        
        return jsonify({'activities': activity_list}), 200
        
    except Exception as e:
        current_app.logger.error(f"Get security activity error: {str(e)}")
        return jsonify({'message': 'Failed to fetch security activity'}), 500

# Helper functions for file uploads
def allowed_file(filename):
    """Check if uploaded file is allowed."""
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf'}
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def save_uploaded_file(file, user_id, file_type):
    """Save uploaded file and return the path."""
    if not file or file.filename == '':
        return None
    
    if not allowed_file(file.filename):
        raise ValueError("Invalid file type. Only PNG, JPG, JPEG, and PDF files are allowed.")
    
    # Create upload directory if it doesn't exist
    upload_dir = os.path.join(current_app.root_path, '..', 'uploads', 'kyc', str(user_id))
    os.makedirs(upload_dir, exist_ok=True)
    
    # Generate secure filename
    filename = secure_filename(file.filename)
    timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
    filename = f"{file_type}_{timestamp}_{filename}"
    filepath = os.path.join(upload_dir, filename)
    
    # Save file
    file.save(filepath)
    
    # Return relative path for database storage
    return os.path.join('uploads', 'kyc', str(user_id), filename)

@auth_bp.route('/upload-ghana-card', methods=['POST'])
@jwt_required()
@limiter.limit("3 per hour")
def upload_ghana_card():
    """Upload Ghana card documents for KYC verification."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'message': 'User not found'}), 404
        
        # Check if files are provided
        if 'ghana_card_front' not in request.files or 'ghana_card_back' not in request.files:
            return jsonify({'message': 'Both front and back images of Ghana card are required'}), 400
        
        front_file = request.files['ghana_card_front']
        back_file = request.files['ghana_card_back']
        
        if not front_file or not back_file or front_file.filename == '' or back_file.filename == '':
            return jsonify({'message': 'Both front and back images of Ghana card are required'}), 400
        
        # Save uploaded files
        try:
            front_path = save_uploaded_file(front_file, user_id, 'ghana_card_front')
            back_path = save_uploaded_file(back_file, user_id, 'ghana_card_back')
        except ValueError as e:
            return jsonify({'message': str(e)}), 400
        
        # Update user record
        user.ghana_card_front_path = front_path
        user.ghana_card_back_path = back_path
        user.document_uploaded_at = datetime.utcnow()
        user.kyc_status = 'pending'
        user.kyc_submitted_at = datetime.utcnow()
        
        db.session.commit()
        
        # Log document upload
        AuditLog.log_user_action(
            user_id,
            'ghana_card_uploaded',
            details='Ghana card documents uploaded for KYC verification',
            ip_address=get_client_ip(),
            user_agent=get_user_agent(),
            compliance_flag=True
        )
        
        return jsonify({
            'message': 'Ghana card documents uploaded successfully. Your documents are being reviewed.',
            'kyc_status': user.kyc_status,
            'submitted_at': user.kyc_submitted_at.isoformat()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Ghana card upload error: {str(e)}")
        return jsonify({'message': 'Failed to upload Ghana card documents'}), 500

@auth_bp.route('/kyc-status', methods=['GET'])
@jwt_required()
def get_kyc_status():
    """Get current KYC status and upload information."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'message': 'User not found'}), 404
        
        kyc_info = {
            'kyc_status': user.kyc_status,
            'is_verified': user.is_verified,
            'documents_uploaded': bool(user.ghana_card_front_path and user.ghana_card_back_path),
            'document_uploaded_at': user.document_uploaded_at.isoformat() if user.document_uploaded_at else None,
            'kyc_submitted_at': user.kyc_submitted_at.isoformat() if user.kyc_submitted_at else None,
            'kyc_approved_at': user.kyc_approved_at.isoformat() if user.kyc_approved_at else None,
            'can_withdraw': user.can_perform_transaction(),
            'can_transfer': user.can_perform_transaction(),
            'can_receive_deposits': True  # Always allow deposits
        }
        
        return jsonify(kyc_info), 200
        
    except Exception as e:
        current_app.logger.error(f"Get KYC status error: {str(e)}")
        return jsonify({'message': 'Failed to fetch KYC status'}), 500