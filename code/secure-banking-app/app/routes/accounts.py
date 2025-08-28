from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from marshmallow import Schema, fields, ValidationError
from decimal import Decimal
from app import db, limiter
from app.models.user import User
from app.models.account import Account
from app.models.audit_log import AuditLog

accounts_bp = Blueprint('accounts', __name__)

# Validation schemas
class AccountCreationSchema(Schema):
    account_type = fields.Str(required=True, validate=lambda x: x in Account.ACCOUNT_TYPES)
    account_name = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 3)
    currency = fields.Str(load_default='GHS', validate=lambda x: len(x) == 3)
    initial_deposit = fields.Decimal(load_default=Decimal('0.00'), validate=lambda x: x >= 0)

class AccountUpdateSchema(Schema):
    account_name = fields.Str(validate=lambda x: len(x.strip()) >= 3)
    daily_transaction_limit = fields.Decimal(validate=lambda x: x > 0)
    monthly_transaction_limit = fields.Decimal(validate=lambda x: x > 0)

def get_client_ip():
    """Get client IP address considering proxy headers."""
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0].strip()
    elif request.headers.get('X-Real-IP'):
        return request.headers.get('X-Real-IP')
    else:
        return request.remote_addr

@accounts_bp.route('/', methods=['GET'])
@jwt_required()
def get_accounts():
    """Get all accounts for the current user."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'message': 'User not found'}), 404
        
        accounts = Account.query.filter_by(user_id=user_id).all()
        accounts_data = [account.to_dict() for account in accounts]
        
        return jsonify({'accounts': accounts_data}), 200
        
    except Exception as e:
        current_app.logger.error(f"Get accounts error: {str(e)}")
        return jsonify({'message': 'Failed to fetch accounts'}), 500

@accounts_bp.route('/<int:account_id>', methods=['GET'])
@jwt_required()
def get_account(account_id):
    """Get specific account details."""
    try:
        user_id = get_jwt_identity()
        account = Account.query.filter_by(id=account_id, user_id=user_id).first()
        
        if not account:
            return jsonify({'message': 'Account not found'}), 404
        
        # Log account access
        AuditLog.log_account_action(
            user_id,
            account_id,
            'view',
            details=f'Account {account.account_number} details accessed',
            ip_address=get_client_ip()
        )
        
        return jsonify({'account': account.to_dict(include_sensitive=True)}), 200
        
    except Exception as e:
        current_app.logger.error(f"Get account error: {str(e)}")
        return jsonify({'message': 'Failed to fetch account'}), 500

# Customer account creation is completely disabled
# Customers receive their primary account automatically upon registration
# Additional accounts can only be created by staff through the admin interface

@accounts_bp.route('/<int:account_id>', methods=['PUT'])
@jwt_required()
@limiter.limit("5 per hour")
def update_account(account_id):
    """Update account settings."""
    try:
        user_id = get_jwt_identity()
        account = Account.query.filter_by(id=account_id, user_id=user_id).first()
        
        if not account:
            return jsonify({'message': 'Account not found'}), 404
        
        if account.status not in ['active', 'suspended']:
            return jsonify({'message': 'Account cannot be modified in current status'}), 400
        
        # Validate input data
        schema = AccountUpdateSchema()
        update_data = schema.load(request.json)
        
        # Update allowed fields
        updated_fields = []
        if 'account_name' in update_data:
            account.account_name = update_data['account_name']
            updated_fields.append('account_name')
        
        if 'daily_transaction_limit' in update_data:
            account.daily_transaction_limit = update_data['daily_transaction_limit']
            updated_fields.append('daily_transaction_limit')
        
        if 'monthly_transaction_limit' in update_data:
            account.monthly_transaction_limit = update_data['monthly_transaction_limit']
            updated_fields.append('monthly_transaction_limit')
        
        if not updated_fields:
            return jsonify({'message': 'No valid fields to update'}), 400
        
        db.session.commit()
        
        # Log account update
        AuditLog.log_account_action(
            user_id,
            account_id,
            'update',
            details=f'Account {account.account_number} updated: {", ".join(updated_fields)}',
            ip_address=get_client_ip()
        )
        
        return jsonify({
            'message': 'Account updated successfully',
            'account': account.to_dict(include_sensitive=True)
        }), 200
        
    except ValidationError as e:
        return jsonify({'message': 'Validation error', 'errors': e.messages}), 400
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Account update error: {str(e)}")
        return jsonify({'message': 'Account update failed'}), 500

@accounts_bp.route('/<int:account_id>/balance', methods=['GET'])
@jwt_required()
def get_account_balance(account_id):
    """Get account balance information."""
    try:
        user_id = get_jwt_identity()
        account = Account.query.filter_by(id=account_id, user_id=user_id).first()
        
        if not account:
            return jsonify({'message': 'Account not found'}), 404
        
        balance_info = {
            'account_number': account.account_number,
            'balance': float(account.balance),
            'available_balance': float(account.available_balance),
            'currency': account.currency,
            'last_transaction_date': account.last_transaction_date.isoformat() if account.last_transaction_date else None,
            'daily_transaction_limit': float(account.daily_transaction_limit),
            'daily_used': float(account.get_daily_transaction_total()),
            'daily_remaining': float(account.daily_transaction_limit - account.get_daily_transaction_total())
        }
        
        # Log balance inquiry
        AuditLog.log_account_action(
            user_id,
            account_id,
            'balance_inquiry',
            details=f'Balance inquiry for account {account.account_number}',
            ip_address=get_client_ip()
        )
        
        return jsonify(balance_info), 200
        
    except Exception as e:
        current_app.logger.error(f"Get balance error: {str(e)}")
        return jsonify({'message': 'Failed to fetch balance'}), 500

@accounts_bp.route('/<int:account_id>/statement', methods=['GET'])
@jwt_required()
def get_account_statement(account_id):
    """Get account statement with transactions."""
    try:
        user_id = get_jwt_identity()
        account = Account.query.filter_by(id=account_id, user_id=user_id).first()
        
        if not account:
            return jsonify({'message': 'Account not found'}), 404
        
        # Get query parameters
        limit = min(int(request.args.get('limit', 50)), 100)  # Max 100 records
        page = int(request.args.get('page', 1))
        
        # Get transactions (both debit and credit)
        from app.models.transaction import Transaction
        
        # Get debit transactions (where this account is the source)
        debit_transactions = db.session.query(Transaction).filter(
            Transaction.from_account_id == account_id,
            Transaction.status == 'completed'
        )
        
        # Get credit transactions (where this account is the destination)
        credit_transactions = db.session.query(Transaction).filter(
            Transaction.to_account_id == account_id,
            Transaction.status == 'completed'
        )
        
        # Combine and paginate
        all_transactions = debit_transactions.union(credit_transactions).order_by(
            Transaction.completed_at.desc()
        ).offset((page - 1) * limit).limit(limit).all()
        
        transactions_data = []
        for transaction in all_transactions:
            tx_data = transaction.to_dict()
            
            # Add transaction direction from account perspective
            if transaction.from_account_id == account_id:
                tx_data['direction'] = 'debit'
                tx_data['amount'] = -float(transaction.amount)  # Negative for debits
            else:
                tx_data['direction'] = 'credit'
                tx_data['amount'] = float(transaction.amount)   # Positive for credits
            
            transactions_data.append(tx_data)
        
        statement = {
            'account_number': account.account_number,
            'account_name': account.account_name,
            'current_balance': float(account.balance),
            'currency': account.currency,
            'statement_period': {
                'from': request.args.get('from_date', '30 days ago'),
                'to': request.args.get('to_date', 'current')
            },
            'transactions': transactions_data,
            'pagination': {
                'page': page,
                'limit': limit,
                'total_records': len(transactions_data)
            }
        }
        
        # Log statement request
        AuditLog.log_account_action(
            user_id,
            account_id,
            'statement_request',
            details=f'Statement requested for account {account.account_number} (page {page})',
            ip_address=get_client_ip()
        )
        
        return jsonify(statement), 200
        
    except Exception as e:
        current_app.logger.error(f"Get statement error: {str(e)}")
        return jsonify({'message': 'Failed to fetch statement'}), 500

@accounts_bp.route('/<int:account_id>/freeze', methods=['POST'])
@jwt_required()
@limiter.limit("3 per hour")
def freeze_account(account_id):
    """Freeze account (self-service freeze)."""
    try:
        user_id = get_jwt_identity()
        account = Account.query.filter_by(id=account_id, user_id=user_id).first()
        
        if not account:
            return jsonify({'message': 'Account not found'}), 404
        
        if account.is_frozen:
            return jsonify({'message': 'Account is already frozen'}), 400
        
        reason = request.json.get('reason', 'Self-service freeze by account holder')
        
        account.freeze(reason)
        db.session.commit()
        
        return jsonify({'message': 'Account frozen successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Account freeze error: {str(e)}")
        return jsonify({'message': 'Account freeze failed'}), 500

@accounts_bp.route('/<int:account_id>/unfreeze', methods=['POST'])
@jwt_required()
@limiter.limit("3 per hour")
def unfreeze_account(account_id):
    """Unfreeze account (self-service unfreeze)."""
    try:
        user_id = get_jwt_identity()
        account = Account.query.filter_by(id=account_id, user_id=user_id).first()
        
        if not account:
            return jsonify({'message': 'Account not found'}), 404
        
        if not account.is_frozen:
            return jsonify({'message': 'Account is not frozen'}), 400
        
        # Additional security check - might require SMS/email verification in production
        account.unfreeze()
        db.session.commit()
        
        return jsonify({'message': 'Account unfrozen successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Account unfreeze error: {str(e)}")
        return jsonify({'message': 'Account unfreeze failed'}), 500

@accounts_bp.route('/<int:account_id>/close', methods=['POST'])
@jwt_required()
@limiter.limit("1 per day")
def close_account(account_id):
    """Request account closure."""
    try:
        user_id = get_jwt_identity()
        account = Account.query.filter_by(id=account_id, user_id=user_id).first()
        
        if not account:
            return jsonify({'message': 'Account not found'}), 404
        
        if account.status == 'closed':
            return jsonify({'message': 'Account is already closed'}), 400
        
        if account.balance != 0:
            return jsonify({
                'message': 'Account cannot be closed with non-zero balance. Please withdraw all funds first.'
            }), 400
        
        # In production, this would typically require manual approval
        # For now, we'll mark it as pending closure
        account.status = 'pending'
        db.session.commit()
        
        # Log closure request
        AuditLog.log_account_action(
            user_id,
            account_id,
            'closure_request',
            details=f'Account closure requested for {account.account_number}',
            ip_address=get_client_ip(),
            compliance_flag=True
        )
        
        return jsonify({'message': 'Account closure requested. It will be processed within 5-7 business days.'}), 200
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Account closure error: {str(e)}")
        return jsonify({'message': 'Account closure request failed'}), 500