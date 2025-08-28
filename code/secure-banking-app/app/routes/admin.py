from datetime import datetime
from decimal import Decimal
import os
from flask import Blueprint, request, jsonify, current_app, render_template, send_file, abort
from flask_jwt_extended import jwt_required, get_jwt_identity
from marshmallow import Schema, fields, ValidationError, validates_schema
from sqlalchemy import func
from datetime import date
import re
from app import db, limiter
from app.models.user import User
from app.models.account import Account
from app.models.transaction import Transaction
from app.models.audit_log import AuditLog
from functools import wraps

admin_bp = Blueprint('admin', __name__)

# Web interface routes
@admin_bp.route('/admin/login')
def admin_login():
    """Admin login page."""
    return render_template('admin/login.html')

@admin_bp.route('/admin/dashboard')
def admin_dashboard_page():
    """Admin dashboard page."""
    return render_template('admin/dashboard.html')

def admin_required(f):
    """Decorator to require admin privileges."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user_id = get_jwt_identity()
        if isinstance(user_id, str):
            user_id = int(user_id)
        
        user = User.query.get(user_id)
        if not user or not user.is_admin():
            return jsonify({'message': 'Admin access required'}), 403
        
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/api/admin/dashboard', methods=['GET'])
@jwt_required()
@admin_required
def admin_dashboard_api():
    """Get admin dashboard statistics."""
    try:
        # User statistics
        total_users = User.query.count()
        active_users = User.query.filter_by(is_active=True).count()
        verified_users = User.query.filter_by(is_verified=True).count()
        pending_kyc = User.query.filter_by(kyc_status='pending').count()
        
        # Account statistics
        total_accounts = Account.query.count()
        total_balance = db.session.query(func.sum(Account.balance)).scalar() or 0
        
        # Transaction statistics
        today = datetime.utcnow().date()
        total_transactions = Transaction.query.count()
        today_transactions = Transaction.query.filter(
            func.date(Transaction.created_at) == today
        ).count()
        
        # Security alerts
        security_alerts = AuditLog.query.filter_by(security_alert=True).count()
        
        return jsonify({
            'total_users': total_users,
            'active_users': active_users,
            'verified_users': verified_users,
            'pending_kyc': pending_kyc,
            'total_accounts': total_accounts,
            'total_balance': float(total_balance),
            'total_transactions': total_transactions,
            'today_transactions': today_transactions,
            'security_alerts': security_alerts
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Admin dashboard error: {str(e)}")
        return jsonify({'message': 'Failed to load dashboard'}), 500

@admin_bp.route('/api/admin/users', methods=['GET'])
@jwt_required()
@admin_required
@limiter.limit("100 per minute")
def get_all_users():
    """Get all users with pagination."""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        
        users = User.query.paginate(
            page=page, 
            per_page=per_page,
            error_out=False
        )
        
        return jsonify({
            'users': [user.to_dict(include_sensitive=True) for user in users.items],
            'pagination': {
                'page': page,
                'pages': users.pages,
                'per_page': per_page,
                'total': users.total,
                'has_next': users.has_next,
                'has_prev': users.has_prev
            }
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Admin get users error: {str(e)}")
        return jsonify({'message': 'Failed to fetch users'}), 500

@admin_bp.route('/api/admin/users/<int:user_id>', methods=['GET'])
@jwt_required()
@admin_required
def get_user_details(user_id):
    """Get detailed user information."""
    try:
        user = User.query.get_or_404(user_id)
        user_data = user.to_dict(include_sensitive=True)
        
        # Get user's accounts
        accounts = Account.query.filter_by(user_id=user_id).all()
        user_data['accounts'] = [account.to_dict() for account in accounts]
        
        # Get recent transactions
        recent_transactions = Transaction.query.filter(
            Transaction.from_account_id.in_([acc.id for acc in accounts]) |
            Transaction.to_account_id.in_([acc.id for acc in accounts])
        ).order_by(Transaction.created_at.desc()).limit(10).all()
        
        user_data['recent_transactions'] = [tx.to_dict() for tx in recent_transactions]
        
        # Get audit logs
        audit_logs = AuditLog.query.filter_by(user_id=user_id)\
            .order_by(AuditLog.created_at.desc()).limit(20).all()
        user_data['audit_logs'] = [log.to_dict() for log in audit_logs]
        
        return jsonify(user_data), 200
        
    except Exception as e:
        current_app.logger.error(f"Admin get user details error: {str(e)}")
        return jsonify({'message': 'Failed to fetch user details'}), 500

@admin_bp.route('/api/admin/users/<int:user_id>/kyc', methods=['GET'])
@jwt_required()
@admin_required
def get_user_kyc(user_id):
    """Get user's KYC information for review."""
    try:
        user = User.query.get_or_404(user_id)
        
        kyc_data = {
            'user_id': user.id,
            'email': user.email,
            'full_name': f"{user.first_name} {user.last_name}",
            'phone': user.phone,
            'date_of_birth': user.date_of_birth.isoformat() if user.date_of_birth else None,
            'address': user.address,
            'kyc_status': user.kyc_status,
            'kyc_submitted_at': user.kyc_submitted_at.isoformat() if user.kyc_submitted_at else None,
            'kyc_approved_at': user.kyc_approved_at.isoformat() if user.kyc_approved_at else None,
            'id_document_type': user.id_document_type,
            'id_document_number': user.id_document_number,
            'is_verified': user.is_verified,
            'created_at': user.created_at.isoformat(),
            # Ghana card document information
            'documents_uploaded': bool(user.ghana_card_front_path and user.ghana_card_back_path),
            'document_uploaded_at': user.document_uploaded_at.isoformat() if user.document_uploaded_at else None,
            'ghana_card_front_path': user.ghana_card_front_path,
            'ghana_card_back_path': user.ghana_card_back_path
        }
        
        return jsonify(kyc_data), 200
        
    except Exception as e:
        current_app.logger.error(f"Get KYC error: {str(e)}")
        return jsonify({'message': 'Failed to fetch KYC information'}), 500

@admin_bp.route('/api/admin/users/<int:user_id>/kyc/approve', methods=['POST'])
@jwt_required()
@admin_required
@limiter.limit("10 per minute")
def approve_kyc(user_id):
    """Approve user's KYC and verify account."""
    try:
        user = User.query.get_or_404(user_id)
        admin_id = get_jwt_identity()
        
        if user.kyc_status == 'approved':
            return jsonify({'message': 'User KYC is already approved'}), 400
        
        # Approve KYC and verify user
        user.is_verified = True
        user.approve_kyc()
        
        # Activate user's primary account to enable fund reception
        user_accounts = Account.query.filter_by(user_id=user_id, status='pending').all()
        for account in user_accounts:
            account.status = 'active'
            account.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        # Log admin action
        AuditLog.log_admin_action(
            admin_id,
            'kyc_approved',
            target_user_id=user_id,
            details=f"KYC approved for {user.email} by admin. {len(user_accounts)} account(s) activated."
        )
        
        return jsonify({
            'message': f'KYC approved for {user.email}',
            'user': user.to_dict()
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Approve KYC error: {str(e)}")
        return jsonify({'message': 'Failed to approve KYC'}), 500

@admin_bp.route('/api/admin/users/<int:user_id>/kyc/reject', methods=['POST'])
@jwt_required()
@admin_required
@limiter.limit("10 per minute") 
def reject_kyc(user_id):
    """Reject user's KYC."""
    try:
        user = User.query.get_or_404(user_id)
        admin_id = get_jwt_identity()
        data = request.get_json() or {}
        
        rejection_reason = data.get('reason', 'No reason provided')
        
        if user.kyc_status == 'rejected':
            return jsonify({'message': 'User KYC is already rejected'}), 400
        
        user.reject_kyc()
        db.session.commit()
        
        # Log admin action
        AuditLog.log_admin_action(
            admin_id,
            'kyc_rejected', 
            target_user_id=user_id,
            details=f"KYC rejected for {user.email}: {rejection_reason}"
        )
        
        return jsonify({
            'message': f'KYC rejected for {user.email}',
            'reason': rejection_reason,
            'user': user.to_dict()
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Reject KYC error: {str(e)}")
        return jsonify({'message': 'Failed to reject KYC'}), 500

@admin_bp.route('/api/admin/users/<int:user_id>/deactivate', methods=['POST'])
@jwt_required()
@admin_required
@limiter.limit("10 per minute")
def deactivate_user(user_id):
    """Deactivate a user's account."""
    try:
        user = User.query.get_or_404(user_id)
        admin_id = get_jwt_identity()
        
        # Don't allow deactivating other admins
        if user.is_admin():
            return jsonify({'message': 'Cannot deactivate admin users'}), 400
        
        user.is_active = False
        db.session.commit()
        
        # Log admin action
        AuditLog.log_admin_action(
            admin_id,
            'user_deactivated',
            target_user_id=user_id,
            details=f"User {user.email} deactivated by admin"
        )
        
        return jsonify({
            'message': f'User {user.email} has been deactivated',
            'user': user.to_dict()
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Admin deactivate user error: {str(e)}")
        return jsonify({'message': 'Failed to deactivate user'}), 500

@admin_bp.route('/api/admin/security/alerts', methods=['GET'])
@jwt_required()
@admin_required
def get_security_alerts():
    """Get security alerts and suspicious activities."""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 50, type=int), 100)
        
        alerts = AuditLog.query.filter_by(security_alert=True)\
            .order_by(AuditLog.created_at.desc())\
            .paginate(page=page, per_page=per_page, error_out=False)
        
        return jsonify({
            'alerts': [alert.to_dict() for alert in alerts.items],
            'pagination': {
                'page': page,
                'pages': alerts.pages,
                'per_page': per_page,
                'total': alerts.total,
                'has_next': alerts.has_next,
                'has_prev': alerts.has_prev
            }
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Admin security alerts error: {str(e)}")
        return jsonify({'message': 'Failed to fetch security alerts'}), 500

@admin_bp.route('/api/admin/transactions', methods=['GET'])
@jwt_required()
@admin_required
def get_all_transactions():
    """Get all transactions with filtering."""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 50, type=int), 100)
        status = request.args.get('status')
        
        query = Transaction.query
        
        if status:
            query = query.filter_by(status=status)
        
        transactions = query.order_by(Transaction.created_at.desc())\
            .paginate(page=page, per_page=per_page, error_out=False)
        
        return jsonify({
            'transactions': [tx.to_dict() for tx in transactions.items],
            'pagination': {
                'page': page,
                'pages': transactions.pages,
                'per_page': per_page,
                'total': transactions.total,
                'has_next': transactions.has_next,
                'has_prev': transactions.has_prev
            }
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Admin transactions error: {str(e)}")
        return jsonify({'message': 'Failed to fetch transactions'}), 500

# ============= ACCOUNT MANAGEMENT ENDPOINTS =============

@admin_bp.route('/api/admin/accounts', methods=['GET'])
@jwt_required()
@admin_required
def get_all_accounts():
    """Get all bank accounts with filtering and pagination."""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 50, type=int), 100)
        status = request.args.get('status')  # active, inactive, frozen
        account_type = request.args.get('type')  # savings, checking, etc.
        
        query = Account.query.join(User)
        
        if status:
            if status == 'active':
                query = query.filter(Account.status == 'active')
            elif status == 'inactive':
                query = query.filter(Account.status.in_(['suspended', 'closed']))
            elif status == 'frozen':
                query = query.filter(Account.is_frozen == True)
        
        if account_type:
            query = query.filter(Account.account_type == account_type)
        
        accounts = query.order_by(Account.created_at.desc())\
            .paginate(page=page, per_page=per_page, error_out=False)
        
        accounts_data = []
        for account in accounts.items:
            account_dict = account.to_dict()
            account_dict['user'] = {
                'id': account.user.id,
                'email': account.user.email,
                'full_name': f"{account.user.first_name} {account.user.last_name}",
                'kyc_status': account.user.kyc_status,
                'is_verified': account.user.is_verified
            }
            accounts_data.append(account_dict)
        
        return jsonify({
            'accounts': accounts_data,
            'pagination': {
                'page': page,
                'pages': accounts.pages,
                'per_page': per_page,
                'total': accounts.total,
                'has_next': accounts.has_next,
                'has_prev': accounts.has_prev
            }
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Get all accounts error: {str(e)}")
        return jsonify({'message': 'Failed to fetch accounts'}), 500

@admin_bp.route('/api/admin/accounts/<int:account_id>', methods=['GET'])
@jwt_required()
@admin_required
def get_account_details(account_id):
    """Get detailed account information."""
    try:
        account = Account.query.get_or_404(account_id)
        
        account_data = account.to_dict()
        account_data['user'] = account.user.to_dict()
        
        # Get recent transactions
        recent_transactions = Transaction.query.filter(
            (Transaction.from_account_id == account_id) |
            (Transaction.to_account_id == account_id)
        ).order_by(Transaction.created_at.desc()).limit(20).all()
        
        account_data['recent_transactions'] = [tx.to_dict() for tx in recent_transactions]
        
        return jsonify(account_data), 200
        
    except Exception as e:
        current_app.logger.error(f"Get account details error: {str(e)}")
        return jsonify({'message': 'Failed to fetch account details'}), 500

@admin_bp.route('/api/admin/accounts/<int:account_id>/freeze', methods=['POST'])
@jwt_required()
@admin_required
@limiter.limit("10 per minute")
def freeze_account(account_id):
    """Freeze an account."""
    try:
        account = Account.query.get_or_404(account_id)
        admin_id = get_jwt_identity()
        data = request.get_json() or {}
        
        reason = data.get('reason', 'Account frozen by admin')
        
        if account.is_frozen:
            return jsonify({'message': 'Account is already frozen'}), 400
        
        account.is_frozen = True
        db.session.commit()
        
        # Log admin action
        AuditLog.log_admin_action(
            admin_id,
            'account_frozen',
            target_user_id=account.user_id,
            details=f"Account {account.account_number} frozen: {reason}"
        )
        
        return jsonify({
            'message': f'Account {account.account_number} has been frozen',
            'reason': reason
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Freeze account error: {str(e)}")
        return jsonify({'message': 'Failed to freeze account'}), 500

@admin_bp.route('/api/admin/accounts/<int:account_id>/unfreeze', methods=['POST'])
@jwt_required()
@admin_required
@limiter.limit("10 per minute")
def unfreeze_account(account_id):
    """Unfreeze an account."""
    try:
        account = Account.query.get_or_404(account_id)
        admin_id = get_jwt_identity()
        
        if not account.is_frozen:
            return jsonify({'message': 'Account is not frozen'}), 400
        
        account.is_frozen = False
        db.session.commit()
        
        # Log admin action
        AuditLog.log_admin_action(
            admin_id,
            'account_unfrozen',
            target_user_id=account.user_id,
            details=f"Account {account.account_number} unfrozen by admin"
        )
        
        return jsonify({
            'message': f'Account {account.account_number} has been unfrozen'
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Unfreeze account error: {str(e)}")
        return jsonify({'message': 'Failed to unfreeze account'}), 500

# ============= TELLER OPERATIONS =============

class TellerOperationSchema(Schema):
    amount = fields.Decimal(required=True, validate=lambda x: x > 0, places=2)
    reference = fields.Str(required=True)
    notes = fields.Str(load_default='')

@admin_bp.route('/api/admin/accounts/<int:account_id>/deposit', methods=['POST'])
@jwt_required()
@admin_required
@limiter.limit("50 per minute")
def process_deposit(account_id):
    """Process a cash deposit as admin/teller."""
    try:
        account = Account.query.get_or_404(account_id)
        admin_id = get_jwt_identity()
        
        # Validate input
        schema = TellerOperationSchema()
        data = schema.load(request.get_json())
        
        amount = data['amount']
        reference = data['reference']
        notes = data.get('notes', '')
        
        # Check if account can receive deposits (allow even for pending/non-verified accounts)
        if account.status not in ['active', 'pending']:
            return jsonify({'message': 'Account cannot receive deposits in current status'}), 400
        
        if account.is_frozen:
            return jsonify({'message': 'Account is frozen'}), 400
        
        # Create deposit transaction
        transaction = Transaction(
            transaction_type='deposit',
            amount=amount,
            to_account_id=account_id,
            reference_number=reference,
            description=f'Cash deposit - {notes}' if notes else 'Cash deposit',
            status='completed',
            initiated_by=int(admin_id) if isinstance(admin_id, str) else admin_id,
            processed_by=int(admin_id) if isinstance(admin_id, str) else admin_id
        )
        
        # Update account balance
        account.balance += amount
        account.available_balance += amount
        account.updated_at = datetime.utcnow()
        
        db.session.add(transaction)
        db.session.commit()
        
        # Log admin action
        AuditLog.log_admin_action(
            admin_id,
            'deposit_processed',
            target_user_id=account.user_id,
            details=f"Deposit of {amount} processed for account {account.account_number}"
        )
        
        return jsonify({
            'message': 'Deposit processed successfully',
            'transaction': transaction.to_dict(),
            'new_balance': float(account.balance)
        }), 200
        
    except ValidationError as e:
        return jsonify({'message': 'Validation error', 'errors': e.messages}), 400
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Process deposit error: {str(e)}")
        return jsonify({'message': 'Failed to process deposit'}), 500

@admin_bp.route('/api/admin/accounts/<int:account_id>/withdraw', methods=['POST'])
@jwt_required()
@admin_required
@limiter.limit("50 per minute")
def process_withdrawal(account_id):
    """Process a cash withdrawal as admin/teller."""
    try:
        account = Account.query.get_or_404(account_id)
        admin_id = get_jwt_identity()
        
        # Validate input
        schema = TellerOperationSchema()
        data = schema.load(request.get_json())
        
        amount = data['amount']
        reference = data['reference']
        notes = data.get('notes', '')
        
        # Check if account can make withdrawals
        if account.status != 'active':
            return jsonify({'message': 'Account is not active'}), 400
        
        if account.is_frozen:
            return jsonify({'message': 'Account is frozen'}), 400
        
        # Check KYC verification status - admin cannot withdraw from unverified accounts
        if not account.user.can_perform_transaction():
            return jsonify({
                'message': 'KYC verification required',
                'error_type': 'kyc_required',
                'user_id': account.user_id,
                'kyc_status': account.user.kyc_status,
                'details': 'Account holder must complete KYC verification before withdrawals can be processed'
            }), 403
        
        if account.available_balance < amount:
            return jsonify({'message': 'Insufficient funds'}), 400
        
        # Create withdrawal transaction
        transaction = Transaction(
            transaction_type='withdrawal',
            amount=amount,
            from_account_id=account_id,
            reference_number=reference,
            description=f'Cash withdrawal - {notes}' if notes else 'Cash withdrawal',
            status='completed',
            initiated_by=int(admin_id) if isinstance(admin_id, str) else admin_id,
            processed_by=int(admin_id) if isinstance(admin_id, str) else admin_id
        )
        
        # Update account balance
        account.balance -= amount
        account.available_balance -= amount
        account.updated_at = datetime.utcnow()
        
        db.session.add(transaction)
        db.session.commit()
        
        # Log admin action
        AuditLog.log_admin_action(
            admin_id,
            'withdrawal_processed',
            target_user_id=account.user_id,
            details=f"Withdrawal of {amount} processed for account {account.account_number}",
        )
        
        return jsonify({
            'message': 'Withdrawal processed successfully',
            'transaction': transaction.to_dict(),
            'new_balance': float(account.balance)
        }), 200
        
    except ValidationError as e:
        return jsonify({'message': 'Validation error', 'errors': e.messages}), 400
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Process withdrawal error: {str(e)}")
        return jsonify({'message': 'Failed to process withdrawal'}), 500

@admin_bp.route('/api/admin/accounts/<int:account_id>/balance-adjustment', methods=['POST'])
@jwt_required()
@admin_required
@limiter.limit("10 per minute")
def adjust_balance(account_id):
    """Adjust account balance (credit or debit)."""
    try:
        account = Account.query.get_or_404(account_id)
        admin_id = get_jwt_identity()
        
        data = request.get_json()
        adjustment_type = data.get('type')  # 'credit' or 'debit'
        amount = Decimal(str(data.get('amount', 0)))
        reason = data.get('reason', '')
        reference = data.get('reference', f'ADJ-{datetime.utcnow().strftime("%Y%m%d%H%M%S")}')
        
        if adjustment_type not in ['credit', 'debit']:
            return jsonify({'message': 'Invalid adjustment type. Use credit or debit'}), 400
        
        if amount <= 0:
            return jsonify({'message': 'Amount must be greater than 0'}), 400
        
        if not reason:
            return jsonify({'message': 'Reason is required for balance adjustments'}), 400
        
        # Check for debit adjustments
        if adjustment_type == 'debit' and account.available_balance < amount:
            return jsonify({'message': 'Insufficient funds for debit adjustment'}), 400
        
        # Create adjustment transaction
        transaction_type = 'balance_adjustment_credit' if adjustment_type == 'credit' else 'balance_adjustment_debit'
        
        transaction = Transaction(
            transaction_type=transaction_type,
            amount=amount,
            to_account_id=account_id if adjustment_type == 'credit' else None,
            from_account_id=account_id if adjustment_type == 'debit' else None,
            reference_number=reference,
            description=f'Balance adjustment ({adjustment_type}): {reason}',
            status='completed',
            initiated_by=int(admin_id) if isinstance(admin_id, str) else admin_id,
            processed_by=int(admin_id) if isinstance(admin_id, str) else admin_id
        )
        
        # Update account balance
        if adjustment_type == 'credit':
            account.balance += amount
            account.available_balance += amount
        else:
            account.balance -= amount
            account.available_balance -= amount
        
        account.updated_at = datetime.utcnow()
        
        db.session.add(transaction)
        db.session.commit()
        
        # Log admin action
        AuditLog.log_admin_action(
            admin_id,
            'balance_adjustment',
            target_user_id=account.user_id,
            details=f"Balance adjustment ({adjustment_type}) of {amount} for account {account.account_number}: {reason}",
        )
        
        return jsonify({
            'message': f'Balance {adjustment_type} of {amount} processed successfully',
            'transaction': transaction.to_dict(),
            'new_balance': float(account.balance)
        }), 200
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Balance adjustment error: {str(e)}")
        return jsonify({'message': 'Failed to process balance adjustment'}), 500

# ============= ADMIN TRANSFER OPERATIONS =============
class AdminTransferSchema(Schema):
    from_account_id = fields.Int(required=True)
    to_account_id = fields.Int(required=True)
    amount = fields.Decimal(required=True, validate=lambda x: x > 0, places=2)
    reference = fields.Str(required=True)
    notes = fields.Str(load_default='')

@admin_bp.route('/api/admin/accounts/transfer', methods=['POST'])
@jwt_required()
@admin_required
@limiter.limit("50 per minute")
def admin_transfer():
    """Process transfer between any accounts as admin."""
    try:
        admin_id = get_jwt_identity()
        
        # Validate input
        schema = AdminTransferSchema()
        data = schema.load(request.get_json())
        
        from_account = Account.query.get_or_404(data['from_account_id'])
        to_account = Account.query.get_or_404(data['to_account_id'])
        
        if from_account.id == to_account.id:
            return jsonify({'message': 'Cannot transfer to the same account'}), 400
        
        amount = data['amount']
        reference = data['reference']
        notes = data.get('notes', '')
        
        # Check if accounts can handle the transaction
        if from_account.status != 'active' or from_account.is_frozen:
            return jsonify({'message': 'Source account is not active or frozen'}), 400
        
        if to_account.status not in ['active', 'pending']:
            return jsonify({'message': 'Destination account cannot receive transfers'}), 400
        
        # Check KYC verification status for source account - admin cannot transfer from unverified accounts
        if not from_account.user.can_perform_transaction():
            return jsonify({
                'message': 'KYC verification required for source account',
                'error_type': 'kyc_required',
                'user_id': from_account.user_id,
                'kyc_status': from_account.user.kyc_status,
                'details': 'Source account holder must complete KYC verification before transfers can be processed'
            }), 403
        
        if from_account.available_balance < amount:
            return jsonify({'message': 'Insufficient funds in source account'}), 400
        
        # Create transfer transaction
        transaction = Transaction(
            transaction_type='transfer',
            amount=amount,
            from_account_id=from_account.id,
            to_account_id=to_account.id,
            description=f'Admin transfer: {reference}',
            notes=notes,
            status='completed',
            initiated_by=int(admin_id) if isinstance(admin_id, str) else admin_id,
            processed_by=int(admin_id) if isinstance(admin_id, str) else admin_id
        )
        
        # Update account balances
        from_account.balance -= amount
        from_account.available_balance -= amount
        from_account.updated_at = datetime.utcnow()
        
        to_account.balance += amount
        to_account.available_balance += amount
        to_account.updated_at = datetime.utcnow()
        
        db.session.add(transaction)
        db.session.commit()
        
        # Log admin action
        AuditLog.log_admin_action(
            admin_id,
            'transfer_processed',
            details=f"Transfer of {amount} from {from_account.account_number} to {to_account.account_number}"
        )
        
        return jsonify({
            'message': 'Transfer processed successfully',
            'transaction': transaction.to_dict(),
            'from_account_balance': float(from_account.balance),
            'to_account_balance': float(to_account.balance)
        }), 200
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Admin transfer error: {str(e)}")
        return jsonify({'message': 'Failed to process transfer'}), 500

@admin_bp.route('/api/admin/kyc/pending', methods=['GET'])
@jwt_required()
@admin_required
def get_pending_kyc():
    """Get all users with pending KYC for review."""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        
        pending_users = User.query.filter_by(kyc_status='pending')\
            .order_by(User.created_at.asc())\
            .paginate(page=page, per_page=per_page, error_out=False)
        
        users_data = []
        for user in pending_users.items:
            user_dict = user.to_dict(include_sensitive=True)
            # Add account count
            user_dict['account_count'] = Account.query.filter_by(user_id=user.id).count()
            users_data.append(user_dict)
        
        return jsonify({
            'pending_kyc': users_data,
            'pagination': {
                'page': page,
                'pages': pending_users.pages,
                'per_page': per_page,
                'total': pending_users.total,
                'has_next': pending_users.has_next,
                'has_prev': pending_users.has_prev
            }
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Get pending KYC error: {str(e)}")
        return jsonify({'message': 'Failed to fetch pending KYC'}), 500

# ============= STAFF CUSTOMER REGISTRATION =============

class StaffCustomerRegistrationSchema(Schema):
    email = fields.Email(required=True)
    username = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 3)
    password = fields.Str(required=True, validate=lambda x: len(x) >= 8)
    first_name = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 2)
    last_name = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 2)
    phone = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 10)
    date_of_birth = fields.Date(required=True)
    address = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 10)
    id_document_type = fields.Str(required=True, validate=lambda x: x in ['national_id', 'passport', 'drivers_license'])
    id_document_number = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 5)
    initial_deposit = fields.Decimal(load_default=Decimal('0.00'), validate=lambda x: x >= 0)
    account_type = fields.Str(load_default='savings', validate=lambda x: x in Account.ACCOUNT_TYPES)
    
    @validates_schema
    def validate_age(self, data, **kwargs):
        if 'date_of_birth' in data:
            today = date.today()
            age = today.year - data['date_of_birth'].year - (
                (today.month, today.day) < (data['date_of_birth'].month, data['date_of_birth'].day)
            )
            if age < 18:
                raise ValidationError('Customer must be at least 18 years old')
    
    @validates_schema
    def validate_phone(self, data, **kwargs):
        if 'phone' in data:
            phone = data['phone']
            # Basic phone validation for Ghana
            if not re.match(r'^(\+233|233|0)[0-9]{9}$', phone.replace(' ', '').replace('-', '')):
                raise ValidationError('Invalid phone number format')

@admin_bp.route('/api/admin/customers/register', methods=['POST'])
@jwt_required()
@admin_required
@limiter.limit("20 per hour")
def staff_register_customer():
    """Register a new customer in-person (staff/admin only)."""
    try:
        admin_id = get_jwt_identity()
        admin_user = User.query.get(admin_id)
        
        if not admin_user:
            return jsonify({'message': 'Admin user not found'}), 404
        
        # Validate input data
        schema = StaffCustomerRegistrationSchema()
        customer_data = schema.load(request.json)
        
        # Check if customer already exists
        existing_user = User.query.filter(
            (User.email == customer_data['email'].lower()) |
            (User.username == customer_data['username'].lower()) |
            (User.phone == customer_data['phone'])
        ).first()
        
        if existing_user:
            return jsonify({
                'message': 'Customer with this email, username, or phone number already exists'
            }), 409
        
        # Validate password strength
        if not User.is_password_valid(customer_data['password']):
            return jsonify({
                'message': 'Password must contain at least 8 characters including uppercase, lowercase, digit, and special character'
            }), 400
        
        # Create new customer
        customer = User(
            email=customer_data['email'],
            username=customer_data['username'],
            password=customer_data['password'],
            first_name=customer_data['first_name'],
            last_name=customer_data['last_name'],
            phone=customer_data['phone'],
            date_of_birth=customer_data['date_of_birth'],
            address=customer_data['address'],
            id_document_type=customer_data['id_document_type'],
            id_document_number=customer_data['id_document_number']
        )
        
        # Since this is in-person registration, immediately verify the customer
        customer.is_verified = True
        customer.kyc_status = 'approved'
        customer.kyc_submitted_at = datetime.utcnow()
        customer.kyc_approved_at = datetime.utcnow()
        
        db.session.add(customer)
        db.session.flush()  # Get customer ID before creating account
        
        # Create primary account (immediately active since KYC is pre-approved)
        primary_account = Account(
            user_id=customer.id,
            account_type=customer_data['account_type'],
            account_name=f"{customer.first_name} {customer.last_name} - Primary Account",
            currency='GHS',
            status='active'  # Account is immediately active
        )
        
        db.session.add(primary_account)
        db.session.flush()  # Get account ID
        
        # Handle initial deposit if provided
        if customer_data['initial_deposit'] > 0:
            primary_account.balance += customer_data['initial_deposit']
            primary_account.available_balance += customer_data['initial_deposit']
            primary_account.updated_at = datetime.utcnow()
            
            # Create deposit transaction
            from app.models.transaction import Transaction
            deposit_transaction = Transaction(
                transaction_type='deposit',
                amount=customer_data['initial_deposit'],
                to_account_id=primary_account.id,
                reference_number=f'INITIAL-{datetime.utcnow().strftime("%Y%m%d%H%M%S")}',
                description=f'Initial deposit on account opening',
                status='completed',
                initiated_by=int(admin_id) if isinstance(admin_id, str) else admin_id,
                processed_by=int(admin_id) if isinstance(admin_id, str) else admin_id
            )
            db.session.add(deposit_transaction)
        
        db.session.commit()
        
        # Log staff action
        AuditLog.log_admin_action(
            admin_id,
            'customer_registered',
            target_user_id=customer.id,
            details=f"Customer {customer.email} registered in-person by staff with account {primary_account.account_number}. Initial deposit: {customer_data['initial_deposit']}"
        )
        
        return jsonify({
            'message': 'Customer registered successfully',
            'customer': customer.to_dict(),
            'primary_account': primary_account.to_dict(),
            'initial_deposit': float(customer_data['initial_deposit']),
            'registered_by': f"{admin_user.first_name} {admin_user.last_name}"
        }), 201
        
    except ValidationError as e:
        return jsonify({'message': 'Validation error', 'errors': e.messages}), 400
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Staff customer registration error: {str(e)}")
        return jsonify({'message': 'Customer registration failed'}), 500

# ============= STAFF ACCOUNT CREATION FOR EXISTING CUSTOMERS =============

class StaffAccountCreationSchema(Schema):
    user_id = fields.Int(required=True)
    account_type = fields.Str(required=True, validate=lambda x: x in Account.ACCOUNT_TYPES)
    account_name = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 3)
    initial_deposit = fields.Decimal(load_default=Decimal('0.00'), validate=lambda x: x >= 0)
    currency = fields.Str(load_default='GHS', validate=lambda x: len(x) == 3)

@admin_bp.route('/api/admin/accounts/create-for-customer', methods=['POST'])
@jwt_required()
@admin_required
@limiter.limit("30 per hour")
def staff_create_account_for_customer():
    """Create additional account for existing customer (staff/admin only)."""
    try:
        admin_id = get_jwt_identity()
        admin_user = User.query.get(admin_id)
        
        if not admin_user:
            return jsonify({'message': 'Admin user not found'}), 404
        
        # Validate input data
        schema = StaffAccountCreationSchema()
        account_data = schema.load(request.json)
        
        # Get the customer
        customer = User.query.get(account_data['user_id'])
        if not customer:
            return jsonify({'message': 'Customer not found'}), 404
        
        # Check if customer is verified
        if not customer.is_verified or customer.kyc_status != 'approved':
            return jsonify({
                'message': 'Customer must have approved KYC to create additional accounts'
            }), 403
        
        # Check account limits (max 5 accounts per customer)
        existing_accounts = Account.query.filter_by(user_id=customer.id).count()
        if existing_accounts >= 5:
            return jsonify({'message': 'Customer has reached maximum number of accounts (5)'}), 400
        
        # Create new account
        account = Account(
            user_id=customer.id,
            account_type=account_data['account_type'],
            account_name=account_data['account_name'],
            currency=account_data['currency'],
            status='active'  # Staff-created accounts are immediately active
        )
        
        db.session.add(account)
        db.session.flush()  # Get account ID
        
        # Handle initial deposit if provided
        if account_data['initial_deposit'] > 0:
            account.balance += account_data['initial_deposit']
            account.available_balance += account_data['initial_deposit']
            account.updated_at = datetime.utcnow()
            
            # Create deposit transaction
            from app.models.transaction import Transaction
            deposit_transaction = Transaction(
                transaction_type='deposit',
                amount=account_data['initial_deposit'],
                to_account_id=account.id,
                reference_number=f'INITIAL-{datetime.utcnow().strftime("%Y%m%d%H%M%S")}',
                description=f'Initial deposit on account opening',
                status='completed',
                initiated_by=int(admin_id) if isinstance(admin_id, str) else admin_id,
                processed_by=int(admin_id) if isinstance(admin_id, str) else admin_id
            )
            db.session.add(deposit_transaction)
        
        db.session.commit()
        
        # Log staff action
        AuditLog.log_admin_action(
            admin_id,
            'account_created_for_customer',
            target_user_id=customer.id,
            details=f"New {account_data['account_type']} account {account.account_number} created for customer {customer.email} by staff. Initial deposit: {account_data['initial_deposit']}"
        )
        
        return jsonify({
            'message': 'Account created successfully for customer',
            'account': account.to_dict(include_sensitive=True),
            'customer': {
                'id': customer.id,
                'email': customer.email,
                'full_name': f"{customer.first_name} {customer.last_name}",
                'phone': customer.phone
            },
            'initial_deposit': float(account_data['initial_deposit']),
            'created_by': f"{admin_user.first_name} {admin_user.last_name}"
        }), 201
        
    except ValidationError as e:
        return jsonify({'message': 'Validation error', 'errors': e.messages}), 400
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Staff account creation error: {str(e)}")
        return jsonify({'message': 'Account creation failed'}), 500

# ============= DOCUMENT VIEWING FOR KYC =============

@admin_bp.route('/api/admin/documents/<path:filepath>')
@jwt_required()
@admin_required
def view_kyc_document(filepath):
    """Serve uploaded KYC documents securely (admin only)."""
    try:
        admin_id = get_jwt_identity()
        
        # Ensure the file path is within the uploads directory
        if not filepath.startswith('uploads/kyc/'):
            abort(403)
        
        # Build the full file path
        full_path = os.path.join(current_app.root_path, '..', filepath)
        
        # Security check: ensure the file exists and is within allowed directory
        if not os.path.exists(full_path) or not os.path.isfile(full_path):
            abort(404)
        
        # Additional security: ensure path doesn't contain directory traversal
        if '..' in filepath or '//' in filepath:
            abort(403)
        
        # Log document access
        AuditLog.log_admin_action(
            admin_id,
            'document_viewed',
            details=f"KYC document accessed: {filepath}",
        )
        
        return send_file(full_path)
        
    except Exception as e:
        current_app.logger.error(f"Document viewing error: {str(e)}")
        abort(500)