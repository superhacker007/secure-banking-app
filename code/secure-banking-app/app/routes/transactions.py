from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from marshmallow import Schema, fields, ValidationError
from decimal import Decimal
from app import db, limiter
from app.models.user import User
from app.models.account import Account
from app.models.transaction import Transaction
from app.models.audit_log import AuditLog

transactions_bp = Blueprint('transactions', __name__)

# Validation schemas
class TransferSchema(Schema):
    from_account_id = fields.Int(required=True)
    to_account_number = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 5)
    amount = fields.Decimal(required=True, validate=lambda x: x > 0)
    description = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 3)
    notes = fields.Str(load_default='')

class DepositSchema(Schema):
    account_id = fields.Int(required=True)
    amount = fields.Decimal(required=True, validate=lambda x: x > 0)
    description = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 3)
    notes = fields.Str(load_default='')

class WithdrawalSchema(Schema):
    account_id = fields.Int(required=True)
    amount = fields.Decimal(required=True, validate=lambda x: x > 0)
    description = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 3)
    notes = fields.Str(load_default='')

def get_client_ip():
    """Get client IP address considering proxy headers."""
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0].strip()
    elif request.headers.get('X-Real-IP'):
        return request.headers.get('X-Real-IP')
    else:
        return request.remote_addr

@transactions_bp.route('/', methods=['GET'])
@jwt_required()
def get_transactions():
    """Get user's transactions with filtering and pagination."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'message': 'User not found'}), 404
        
        # Get query parameters
        limit = min(int(request.args.get('limit', 20)), 100)
        page = int(request.args.get('page', 1))
        status = request.args.get('status')
        transaction_type = request.args.get('type')
        account_id = request.args.get('account_id')
        
        # Get all user accounts
        user_account_ids = [acc.id for acc in user.accounts]
        
        # Build query - include transactions where user owns either the from or to account
        query = db.session.query(Transaction).filter(
            (Transaction.from_account_id.in_(user_account_ids)) |
            (Transaction.to_account_id.in_(user_account_ids))
        )
        
        # Apply filters
        if status:
            query = query.filter(Transaction.status == status)
        
        if transaction_type:
            query = query.filter(Transaction.transaction_type == transaction_type)
        
        if account_id:
            # Verify user owns the account
            account = Account.query.filter_by(id=account_id, user_id=user_id).first()
            if account:
                query = query.filter(
                    (Transaction.from_account_id == account_id) |
                    (Transaction.to_account_id == account_id)
                )
        
        # Paginate results
        transactions = query.order_by(Transaction.created_at.desc()).offset(
            (page - 1) * limit
        ).limit(limit).all()
        
        transactions_data = [tx.to_dict() for tx in transactions]
        
        return jsonify({
            'transactions': transactions_data,
            'pagination': {
                'page': page,
                'limit': limit,
                'total_records': len(transactions_data)
            }
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Get transactions error: {str(e)}")
        return jsonify({'message': 'Failed to fetch transactions'}), 500

@transactions_bp.route('/<int:transaction_id>', methods=['GET'])
@jwt_required()
def get_transaction(transaction_id):
    """Get specific transaction details."""
    try:
        user_id = get_jwt_identity()
        
        # Get all user accounts
        user = User.query.get(user_id)
        user_account_ids = [acc.id for acc in user.accounts]
        
        # Find transaction where user owns either the from or to account
        transaction = Transaction.query.filter(
            Transaction.id == transaction_id,
            (Transaction.from_account_id.in_(user_account_ids)) |
            (Transaction.to_account_id.in_(user_account_ids))
        ).first()
        
        if not transaction:
            return jsonify({'message': 'Transaction not found'}), 404
        
        # Log transaction access
        AuditLog.log_transaction_action(
            user_id,
            transaction_id,
            'view',
            details=f'Transaction details accessed: {transaction.reference_number}',
            ip_address=get_client_ip()
        )
        
        return jsonify({'transaction': transaction.to_dict(include_sensitive=True)}), 200
        
    except Exception as e:
        current_app.logger.error(f"Get transaction error: {str(e)}")
        return jsonify({'message': 'Failed to fetch transaction'}), 500

@transactions_bp.route('/transfer', methods=['POST'])
@jwt_required()
@limiter.limit("10 per minute")
def transfer_funds():
    """Transfer funds between accounts."""
    try:
        user_id = int(get_jwt_identity())
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'message': 'User not found'}), 404
        
        if not user.can_perform_transaction():
            return jsonify({
                'message': 'User cannot perform transactions. KYC approval required.'
            }), 403
        
        # Validate input data
        schema = TransferSchema()
        transfer_data = schema.load(request.json)
        
        # Get source account
        from_account = Account.query.filter_by(
            id=transfer_data['from_account_id'],
            user_id=user_id
        ).first()
        
        if not from_account:
            return jsonify({'message': 'Source account not found'}), 404
        
        # Get destination account by account number
        to_account = Account.query.filter_by(
            account_number=transfer_data['to_account_number']
        ).first()
        
        if not to_account:
            return jsonify({'message': 'Destination account not found'}), 404
        
        # Cannot transfer to same account
        if from_account.id == to_account.id:
            return jsonify({'message': 'Cannot transfer to the same account'}), 400
        
        # Calculate fee (simple fee structure)
        fee = Decimal('2.00')  # Fixed fee for internal transfers
        total_amount = transfer_data['amount'] + fee
        
        # Check if source account can be debited
        can_debit, debit_message = from_account.can_debit(total_amount)
        if not can_debit:
            return jsonify({'message': f'Transfer failed: {debit_message}'}), 400
        
        # Check transaction limits
        within_limits, limit_message = from_account.check_transaction_limits(transfer_data['amount'])
        if not within_limits:
            return jsonify({'message': limit_message}), 400
        
        # Check if destination account can be credited
        can_credit, credit_message = to_account.can_credit(transfer_data['amount'])
        if not can_credit:
            return jsonify({'message': f'Transfer failed: {credit_message}'}), 400
        
        # Create transaction record
        transaction = Transaction(
            transaction_type='transfer',
            amount=transfer_data['amount'],
            fee=fee,
            description=transfer_data['description'],
            notes=transfer_data['notes'],
            initiated_by=user_id,
            from_account_id=from_account.id,
            to_account_id=to_account.id
        )
        
        db.session.add(transaction)
        db.session.flush()  # Get transaction ID
        
        # Process the transaction
        transaction.process(processed_by_user_id=user_id)
        
        db.session.commit()
        
        return jsonify({
            'message': 'Transfer completed successfully',
            'transaction': transaction.to_dict(include_sensitive=True),
            'from_account': {
                'account_number': from_account.account_number,
                'account_name': from_account.account_name,
                'new_balance': float(from_account.balance),
                'owner': {
                    'full_name': f"{from_account.user.first_name} {from_account.user.last_name}",
                    'phone': from_account.user.phone
                }
            },
            'to_account': {
                'account_number': to_account.account_number,
                'account_name': to_account.account_name,
                'owner': {
                    'full_name': f"{to_account.user.first_name} {to_account.user.last_name}",
                    'phone': to_account.user.phone
                }
            }
        }), 201
        
    except ValidationError as e:
        return jsonify({'message': 'Validation error', 'errors': e.messages}), 400
    except ValueError as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Transfer error: {str(e)}")
        return jsonify({'message': 'Transfer failed'}), 500

@transactions_bp.route('/deposit', methods=['POST'])
@jwt_required()
@limiter.limit("5 per hour")
def deposit_funds():
    """Deposit funds to account (cash/check deposit)."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'message': 'User not found'}), 404
        
        if not user.can_perform_transaction():
            return jsonify({
                'message': 'User cannot perform transactions. KYC approval required.'
            }), 403
        
        # Validate input data
        schema = DepositSchema()
        deposit_data = schema.load(request.json)
        
        # Get account
        account = Account.query.filter_by(
            id=deposit_data['account_id'],
            user_id=user_id
        ).first()
        
        if not account:
            return jsonify({'message': 'Account not found'}), 404
        
        # Check if account can be credited
        can_credit, message = account.can_credit(deposit_data['amount'])
        if not can_credit:
            return jsonify({'message': f'Deposit failed: {message}'}), 400
        
        # Create transaction record
        transaction = Transaction(
            transaction_type='deposit',
            amount=deposit_data['amount'],
            description=deposit_data['description'],
            notes=deposit_data['notes'],
            initiated_by=user_id,
            to_account_id=account.id
        )
        
        db.session.add(transaction)
        db.session.flush()
        
        # Process the transaction
        transaction.process(processed_by_user_id=user_id)
        
        db.session.commit()
        
        return jsonify({
            'message': 'Deposit completed successfully',
            'transaction': transaction.to_dict(include_sensitive=True)
        }), 201
        
    except ValidationError as e:
        return jsonify({'message': 'Validation error', 'errors': e.messages}), 400
    except ValueError as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Deposit error: {str(e)}")
        return jsonify({'message': 'Deposit failed'}), 500

@transactions_bp.route('/withdrawal', methods=['POST'])
@jwt_required()
@limiter.limit("5 per hour")
def withdraw_funds():
    """Withdraw funds from account."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'message': 'User not found'}), 404
        
        if not user.can_perform_transaction():
            return jsonify({
                'message': 'User cannot perform transactions. KYC approval required.'
            }), 403
        
        # Validate input data
        schema = WithdrawalSchema()
        withdrawal_data = schema.load(request.json)
        
        # Get account
        account = Account.query.filter_by(
            id=withdrawal_data['account_id'],
            user_id=user_id
        ).first()
        
        if not account:
            return jsonify({'message': 'Account not found'}), 404
        
        # Calculate fee
        fee = Decimal('5.00')  # Fixed withdrawal fee
        total_amount = withdrawal_data['amount'] + fee
        
        # Check if account can be debited
        can_debit, message = account.can_debit(total_amount)
        if not can_debit:
            return jsonify({'message': f'Withdrawal failed: {message}'}), 400
        
        # Check transaction limits
        within_limits, limit_message = account.check_transaction_limits(withdrawal_data['amount'])
        if not within_limits:
            return jsonify({'message': limit_message}), 400
        
        # Create transaction record
        transaction = Transaction(
            transaction_type='withdrawal',
            amount=withdrawal_data['amount'],
            fee=fee,
            description=withdrawal_data['description'],
            notes=withdrawal_data['notes'],
            initiated_by=user_id,
            from_account_id=account.id
        )
        
        db.session.add(transaction)
        db.session.flush()
        
        # Process the transaction
        transaction.process(processed_by_user_id=user_id)
        
        db.session.commit()
        
        return jsonify({
            'message': 'Withdrawal completed successfully',
            'transaction': transaction.to_dict(include_sensitive=True)
        }), 201
        
    except ValidationError as e:
        return jsonify({'message': 'Validation error', 'errors': e.messages}), 400
    except ValueError as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Withdrawal error: {str(e)}")
        return jsonify({'message': 'Withdrawal failed'}), 500

@transactions_bp.route('/<int:transaction_id>/cancel', methods=['POST'])
@jwt_required()
@limiter.limit("3 per minute")
def cancel_transaction(transaction_id):
    """Cancel a pending transaction."""
    try:
        user_id = get_jwt_identity()
        
        transaction = Transaction.query.filter_by(
            id=transaction_id,
            initiated_by=user_id
        ).first()
        
        if not transaction:
            return jsonify({'message': 'Transaction not found'}), 404
        
        reason = request.json.get('reason', 'Cancelled by user')
        
        try:
            transaction.cancel(reason)
            db.session.commit()
            
            return jsonify({'message': 'Transaction cancelled successfully'}), 200
            
        except ValueError as e:
            return jsonify({'message': str(e)}), 400
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Cancel transaction error: {str(e)}")
        return jsonify({'message': 'Transaction cancellation failed'}), 500

@transactions_bp.route('/pending', methods=['GET'])
@jwt_required()
def get_pending_transactions():
    """Get user's pending transactions."""
    try:
        user_id = get_jwt_identity()
        
        pending_transactions = Transaction.query.filter_by(
            initiated_by=user_id,
            status='pending'
        ).order_by(Transaction.created_at.desc()).all()
        
        transactions_data = [tx.to_dict() for tx in pending_transactions]
        
        return jsonify({'pending_transactions': transactions_data}), 200
        
    except Exception as e:
        current_app.logger.error(f"Get pending transactions error: {str(e)}")
        return jsonify({'message': 'Failed to fetch pending transactions'}), 500

@transactions_bp.route('/history', methods=['GET'])
@jwt_required()
def get_transaction_history():
    """Get comprehensive transaction history with advanced filtering."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'message': 'User not found'}), 404
        
        # Get query parameters
        limit = min(int(request.args.get('limit', 50)), 100)
        page = int(request.args.get('page', 1))
        from_date = request.args.get('from_date')
        to_date = request.args.get('to_date')
        min_amount = request.args.get('min_amount')
        max_amount = request.args.get('max_amount')
        
        # Get all user accounts
        user_account_ids = [acc.id for acc in user.accounts]
        
        # Build query for user's transactions (both sent and received)
        query = Transaction.query.filter(
            (Transaction.from_account_id.in_(user_account_ids)) |
            (Transaction.to_account_id.in_(user_account_ids))
        )
        
        # Apply date filters
        if from_date:
            try:
                from datetime import datetime
                from_datetime = datetime.strptime(from_date, '%Y-%m-%d')
                query = query.filter(Transaction.created_at >= from_datetime)
            except ValueError:
                return jsonify({'message': 'Invalid from_date format. Use YYYY-MM-DD'}), 400
        
        if to_date:
            try:
                from datetime import datetime
                to_datetime = datetime.strptime(to_date, '%Y-%m-%d')
                query = query.filter(Transaction.created_at <= to_datetime)
            except ValueError:
                return jsonify({'message': 'Invalid to_date format. Use YYYY-MM-DD'}), 400
        
        # Apply amount filters
        if min_amount:
            try:
                query = query.filter(Transaction.amount >= Decimal(min_amount))
            except:
                return jsonify({'message': 'Invalid min_amount format'}), 400
        
        if max_amount:
            try:
                query = query.filter(Transaction.amount <= Decimal(max_amount))
            except:
                return jsonify({'message': 'Invalid max_amount format'}), 400
        
        # Get total count for pagination
        total_count = query.count()
        
        # Paginate results
        transactions = query.order_by(Transaction.created_at.desc()).offset(
            (page - 1) * limit
        ).limit(limit).all()
        
        transactions_data = [tx.to_dict() for tx in transactions]
        
        # Calculate summary statistics
        completed_transactions = [tx for tx in transactions if tx.status == 'completed']
        total_debits = sum(tx.amount + tx.fee for tx in completed_transactions 
                          if tx.from_account_id and any(acc.user_id == user_id 
                          for acc in [Account.query.get(tx.from_account_id)] if acc))
        total_credits = sum(tx.amount for tx in completed_transactions 
                           if tx.to_account_id and any(acc.user_id == user_id 
                           for acc in [Account.query.get(tx.to_account_id)] if acc))
        
        return jsonify({
            'transactions': transactions_data,
            'pagination': {
                'page': page,
                'limit': limit,
                'total_records': len(transactions_data),
                'total_count': total_count,
                'has_next': (page * limit) < total_count,
                'has_prev': page > 1
            },
            'summary': {
                'total_transactions': len(transactions_data),
                'completed_transactions': len(completed_transactions),
                'total_debits': float(total_debits),
                'total_credits': float(total_credits),
                'net_flow': float(total_credits - total_debits)
            }
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Get transaction history error: {str(e)}")
        return jsonify({'message': 'Failed to fetch transaction history'}), 500

@transactions_bp.route('/lookup-account', methods=['POST'])
@jwt_required()
@limiter.limit("20 per minute")
def lookup_account():
    """Lookup account by account number or phone number for transfers."""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'message': 'User not found'}), 404
        
        data = request.get_json()
        if not data:
            return jsonify({'message': 'No data provided'}), 400
            
        search_value = data.get('search_value', '').strip()
        search_type = data.get('search_type', 'account_number')  # 'account_number' or 'phone'
        
        if not search_value:
            return jsonify({'message': 'Search value is required'}), 400
        
        account = None
        
        if search_type == 'phone':
            # Search by phone number
            account_user = User.query.filter_by(phone=search_value).first()
            if account_user:
                # Get the user's primary/first account
                account = Account.query.filter_by(user_id=account_user.id).first()
        else:
            # Search by account number (default)
            account = Account.query.filter_by(account_number=search_value).first()
        
        if not account:
            if search_type == 'phone':
                return jsonify({'message': 'No account found for this phone number'}), 404
            else:
                return jsonify({'message': 'Account not found'}), 404
        
        # Don't allow transferring to own accounts
        if account.user_id == user_id:
            return jsonify({'message': 'Cannot transfer to your own account'}), 400
        
        # Check if destination account can receive transfers
        if account.status not in ['active', 'pending']:
            return jsonify({'message': 'This account cannot receive transfers'}), 400
        
        # Return account details with owner information
        account_info = {
            'account_id': account.id,
            'account_number': account.account_number,
            'account_name': account.account_name,
            'account_type': account.account_type,
            'currency': account.currency,
            'owner': {
                'full_name': f"{account.user.first_name} {account.user.last_name}",
                'phone': account.user.phone,
                'email': account.user.email
            },
            'can_receive_transfer': True
        }
        
        # Log account lookup for security
        AuditLog.log_event(
            user_id=user_id,
            action='account_lookup',
            details=f'Account lookup performed: {search_type}={search_value}, found account {account.account_number}',
            ip_address=get_client_ip()
        )
        
        return jsonify({'account': account_info}), 200
        
    except Exception as e:
        current_app.logger.error(f"Account lookup error: {str(e)}")
        return jsonify({'message': 'Account lookup failed'}), 500