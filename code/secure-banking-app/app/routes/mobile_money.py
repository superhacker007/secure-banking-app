from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from marshmallow import Schema, fields, ValidationError
from decimal import Decimal
from app import db, limiter
from app.models.user import User
from app.models.account import Account
from app.models.mobile_money_transaction import MobileMoneyTransaction
from app.models.audit_log import AuditLog

mobile_money_bp = Blueprint('mobile_money', __name__)

# Validation schemas
class MobileMoneyTransactionSchema(Schema):
    provider = fields.Str(required=True, validate=lambda x: x.lower() in ['mtn', 'airtel', 'vodafone'])
    transaction_type = fields.Str(required=True, validate=lambda x: x in ['pay_in', 'pay_out', 'bill_payment', 'airtime_purchase'])
    amount = fields.Decimal(required=True, validate=lambda x: x > 0 and x <= 50000)  # Max limit
    mobile_number = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 10)
    account_id = fields.Int(required=True)
    description = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 3)
    notes = fields.Str(load_default='')
    callback_url = fields.Url(load_default='')

class MobileMoneyCallbackSchema(Schema):
    provider_reference = fields.Str(required=True)
    status = fields.Str(required=True)
    error_code = fields.Str(load_default='')
    error_message = fields.Str(load_default='')
    additional_data = fields.Dict(load_default={})

def get_client_ip():
    """Get client IP address considering proxy headers."""
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0].strip()
    elif request.headers.get('X-Real-IP'):
        return request.headers.get('X-Real-IP')
    else:
        return request.remote_addr

@mobile_money_bp.route('/providers', methods=['GET'])
@jwt_required()
def get_providers():
    """Get available mobile money providers and their status."""
    try:
        providers = {
            'mtn': {
                'name': 'MTN Mobile Money',
                'available': bool(current_app.config.get('MTN_MOMO_API_KEY')),
                'transaction_types': ['pay_in', 'pay_out', 'bill_payment', 'airtime_purchase'],
                'limits': {
                    'min_amount': 1.0,
                    'max_amount': 50000.0,
                    'daily_limit': 200000.0
                },
                'fees': {
                    'pay_in': 0.0,  # Usually free
                    'pay_out': 5.0,  # Fixed fee
                    'bill_payment': 2.0,
                    'airtime_purchase': 0.0
                }
            },
            'airtel': {
                'name': 'Airtel Money',
                'available': bool(current_app.config.get('AIRTEL_MOMO_CLIENT_ID')),
                'transaction_types': ['pay_in', 'pay_out', 'bill_payment', 'airtime_purchase'],
                'limits': {
                    'min_amount': 1.0,
                    'max_amount': 30000.0,
                    'daily_limit': 150000.0
                },
                'fees': {
                    'pay_in': 0.0,
                    'pay_out': 3.0,
                    'bill_payment': 2.0,
                    'airtime_purchase': 0.0
                }
            },
            'vodafone': {
                'name': 'Vodafone Cash',
                'available': bool(current_app.config.get('VODAFONE_MOMO_API_KEY')),
                'transaction_types': ['pay_in', 'pay_out'],
                'limits': {
                    'min_amount': 1.0,
                    'max_amount': 25000.0,
                    'daily_limit': 100000.0
                },
                'fees': {
                    'pay_in': 0.0,
                    'pay_out': 4.0
                }
            }
        }
        
        return jsonify({'providers': providers}), 200
        
    except Exception as e:
        current_app.logger.error(f"Get providers error: {str(e)}")
        return jsonify({'message': 'Failed to fetch providers'}), 500

@mobile_money_bp.route('/transactions', methods=['GET'])
@jwt_required()
def get_mobile_money_transactions():
    """Get user's mobile money transactions."""
    try:
        user_id = get_jwt_identity()
        
        # Get query parameters
        limit = min(int(request.args.get('limit', 20)), 100)
        page = int(request.args.get('page', 1))
        provider = request.args.get('provider')
        status = request.args.get('status')
        transaction_type = request.args.get('type')
        
        # Build query
        query = MobileMoneyTransaction.query.filter(
            MobileMoneyTransaction.initiated_by == user_id
        )
        
        # Apply filters
        if provider:
            query = query.filter(MobileMoneyTransaction.provider == provider.lower())
        
        if status:
            query = query.filter(MobileMoneyTransaction.status == status)
        
        if transaction_type:
            query = query.filter(MobileMoneyTransaction.transaction_type == transaction_type)
        
        # Paginate results
        transactions = query.order_by(MobileMoneyTransaction.created_at.desc()).offset(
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
        current_app.logger.error(f"Get mobile money transactions error: {str(e)}")
        return jsonify({'message': 'Failed to fetch transactions'}), 500

@mobile_money_bp.route('/transactions/<int:transaction_id>', methods=['GET'])
@jwt_required()
def get_mobile_money_transaction(transaction_id):
    """Get specific mobile money transaction details."""
    try:
        user_id = get_jwt_identity()
        
        transaction = MobileMoneyTransaction.query.filter_by(
            id=transaction_id,
            initiated_by=user_id
        ).first()
        
        if not transaction:
            return jsonify({'message': 'Transaction not found'}), 404
        
        return jsonify({'transaction': transaction.to_dict(include_sensitive=True)}), 200
        
    except Exception as e:
        current_app.logger.error(f"Get mobile money transaction error: {str(e)}")
        return jsonify({'message': 'Failed to fetch transaction'}), 500

@mobile_money_bp.route('/pay-in', methods=['POST'])
@jwt_required()
@limiter.limit("5 per minute")
def mobile_money_pay_in():
    """Initiate pay-in from mobile money to bank account."""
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
        schema = MobileMoneyTransactionSchema()
        transaction_data = schema.load(request.json)
        transaction_data['transaction_type'] = 'pay_in'
        
        # Get account
        account = Account.query.filter_by(
            id=transaction_data['account_id'],
            user_id=user_id
        ).first()
        
        if not account:
            return jsonify({'message': 'Account not found'}), 404
        
        # Check if account can receive credits
        can_credit, message = account.can_credit(transaction_data['amount'])
        if not can_credit:
            return jsonify({'message': f'Pay-in failed: {message}'}), 400
        
        # Calculate fees based on provider
        fee = Decimal('0.00')  # Pay-ins are usually free
        
        # Create mobile money transaction
        mm_transaction = MobileMoneyTransaction(
            provider=transaction_data['provider'],
            transaction_type='pay_in',
            amount=transaction_data['amount'],
            fee=fee,
            mobile_number=transaction_data['mobile_number'],
            description=transaction_data['description'],
            notes=transaction_data['notes'],
            initiated_by=user_id,
            account_id=account.id,
            callback_url=transaction_data.get('callback_url')
        )
        
        db.session.add(mm_transaction)
        db.session.flush()  # Get transaction ID
        
        # Send to mobile money provider
        try:
            mm_transaction.send_to_provider()
            db.session.commit()
            
            return jsonify({
                'message': 'Pay-in request sent to mobile money provider',
                'transaction': mm_transaction.to_dict(include_sensitive=True)
            }), 202  # Accepted for processing
            
        except Exception as provider_error:
            db.session.rollback()
            current_app.logger.error(f"Provider error: {str(provider_error)}")
            return jsonify({
                'message': 'Failed to process with mobile money provider',
                'error': str(provider_error)
            }), 500
        
    except ValidationError as e:
        return jsonify({'message': 'Validation error', 'errors': e.messages}), 400
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Mobile money pay-in error: {str(e)}")
        return jsonify({'message': 'Pay-in failed'}), 500

@mobile_money_bp.route('/pay-out', methods=['POST'])
@jwt_required()
@limiter.limit("5 per minute")
def mobile_money_pay_out():
    """Initiate pay-out from bank account to mobile money."""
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
        schema = MobileMoneyTransactionSchema()
        transaction_data = schema.load(request.json)
        transaction_data['transaction_type'] = 'pay_out'
        
        # Get account
        account = Account.query.filter_by(
            id=transaction_data['account_id'],
            user_id=user_id
        ).first()
        
        if not account:
            return jsonify({'message': 'Account not found'}), 404
        
        # Calculate fees based on provider
        provider_fees = {
            'mtn': Decimal('5.00'),
            'airtel': Decimal('3.00'),
            'vodafone': Decimal('4.00')
        }
        fee = provider_fees.get(transaction_data['provider'], Decimal('5.00'))
        total_amount = transaction_data['amount'] + fee
        
        # Check if account can be debited
        can_debit, message = account.can_debit(total_amount)
        if not can_debit:
            return jsonify({'message': f'Pay-out failed: {message}'}), 400
        
        # Check transaction limits
        within_limits, limit_message = account.check_transaction_limits(transaction_data['amount'])
        if not within_limits:
            return jsonify({'message': limit_message}), 400
        
        # Create mobile money transaction
        mm_transaction = MobileMoneyTransaction(
            provider=transaction_data['provider'],
            transaction_type='pay_out',
            amount=transaction_data['amount'],
            fee=fee,
            mobile_number=transaction_data['mobile_number'],
            description=transaction_data['description'],
            notes=transaction_data['notes'],
            initiated_by=user_id,
            account_id=account.id,
            callback_url=transaction_data.get('callback_url')
        )
        
        db.session.add(mm_transaction)
        db.session.flush()  # Get transaction ID
        
        # Send to mobile money provider
        try:
            mm_transaction.send_to_provider()
            db.session.commit()
            
            return jsonify({
                'message': 'Pay-out request sent to mobile money provider',
                'transaction': mm_transaction.to_dict(include_sensitive=True)
            }), 202  # Accepted for processing
            
        except Exception as provider_error:
            db.session.rollback()
            current_app.logger.error(f"Provider error: {str(provider_error)}")
            return jsonify({
                'message': 'Failed to process with mobile money provider',
                'error': str(provider_error)
            }), 500
        
    except ValidationError as e:
        return jsonify({'message': 'Validation error', 'errors': e.messages}), 400
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Mobile money pay-out error: {str(e)}")
        return jsonify({'message': 'Pay-out failed'}), 500

@mobile_money_bp.route('/callback/<provider>', methods=['POST'])
@limiter.limit("100 per minute")  # High limit for provider callbacks
def mobile_money_callback(provider):
    """Handle callbacks from mobile money providers."""
    try:
        if provider not in ['mtn', 'airtel', 'vodafone']:
            return jsonify({'message': 'Invalid provider'}), 400
        
        callback_data = request.json
        
        # Find transaction by provider reference
        provider_ref = callback_data.get('provider_reference') or callback_data.get('externalId') or callback_data.get('transactionId')
        
        if not provider_ref:
            current_app.logger.error(f"No provider reference in callback: {callback_data}")
            return jsonify({'message': 'Provider reference required'}), 400
        
        transaction = MobileMoneyTransaction.query.filter_by(
            provider_reference=provider_ref,
            provider=provider
        ).first()
        
        if not transaction:
            current_app.logger.warning(f"Transaction not found for reference: {provider_ref}")
            return jsonify({'message': 'Transaction not found'}), 404
        
        # Process the callback
        transaction.handle_provider_callback(callback_data)
        db.session.commit()
        
        # Log callback received
        AuditLog.log_event(
            action=f'mobile_money_callback_{provider}',
            user_id=transaction.initiated_by,
            resource_type='mobile_money_transaction',
            resource_id=transaction.id,
            details=f'Callback received for transaction {transaction.reference_number}',
            additional_data=callback_data
        )
        
        return jsonify({'message': 'Callback processed successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Mobile money callback error: {str(e)}")
        return jsonify({'message': 'Callback processing failed'}), 500

@mobile_money_bp.route('/transactions/<int:transaction_id>/cancel', methods=['POST'])
@jwt_required()
@limiter.limit("3 per minute")
def cancel_mobile_money_transaction(transaction_id):
    """Cancel a pending mobile money transaction."""
    try:
        user_id = get_jwt_identity()
        
        transaction = MobileMoneyTransaction.query.filter_by(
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
        current_app.logger.error(f"Cancel mobile money transaction error: {str(e)}")
        return jsonify({'message': 'Transaction cancellation failed'}), 500

@mobile_money_bp.route('/transactions/<int:transaction_id>/retry', methods=['POST'])
@jwt_required()
@limiter.limit("3 per hour")
def retry_mobile_money_transaction(transaction_id):
    """Retry a failed mobile money transaction."""
    try:
        user_id = get_jwt_identity()
        
        transaction = MobileMoneyTransaction.query.filter_by(
            id=transaction_id,
            initiated_by=user_id
        ).first()
        
        if not transaction:
            return jsonify({'message': 'Transaction not found'}), 404
        
        if not transaction.can_retry():
            return jsonify({
                'message': 'Transaction cannot be retried. Maximum retry attempts reached or wrong status.'
            }), 400
        
        try:
            transaction.retry()
            db.session.commit()
            
            return jsonify({
                'message': 'Transaction retry initiated',
                'transaction': transaction.to_dict(include_sensitive=True)
            }), 200
            
        except Exception as retry_error:
            db.session.rollback()
            return jsonify({
                'message': 'Retry failed',
                'error': str(retry_error)
            }), 500
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Retry mobile money transaction error: {str(e)}")
        return jsonify({'message': 'Transaction retry failed'}), 500

@mobile_money_bp.route('/balance/<provider>/<mobile_number>', methods=['GET'])
@jwt_required()
@limiter.limit("5 per hour")
def check_mobile_money_balance(provider, mobile_number):
    """Check mobile money wallet balance (if supported by provider)."""
    try:
        if provider not in ['mtn', 'airtel', 'vodafone']:
            return jsonify({'message': 'Invalid provider'}), 400
        
        # This would integrate with provider APIs to check balance
        # For now, return a placeholder response
        return jsonify({
            'message': 'Balance inquiry not yet supported',
            'provider': provider,
            'mobile_number': mobile_number
        }), 501  # Not Implemented
        
    except Exception as e:
        current_app.logger.error(f"Check balance error: {str(e)}")
        return jsonify({'message': 'Balance check failed'}), 500

@mobile_money_bp.route('/validate-number', methods=['POST'])
@jwt_required()
@limiter.limit("10 per minute")
def validate_mobile_number():
    """Validate mobile number format and provider."""
    try:
        data = request.json
        mobile_number = data.get('mobile_number', '').strip()
        provider = data.get('provider', '').lower()
        
        if not mobile_number or not provider:
            return jsonify({'message': 'Mobile number and provider are required'}), 400
        
        if provider not in ['mtn', 'airtel', 'vodafone']:
            return jsonify({'message': 'Invalid provider'}), 400
        
        # Format the number
        formatted_number = MobileMoneyTransaction.format_mobile_number(mobile_number)
        
        # Basic validation - in production, you might validate against provider-specific formats
        validation_result = {
            'is_valid': len(formatted_number) >= 10,
            'formatted_number': formatted_number,
            'provider': provider,
            'network_detected': provider  # Could implement network detection logic
        }
        
        return jsonify(validation_result), 200
        
    except Exception as e:
        current_app.logger.error(f"Validate number error: {str(e)}")
        return jsonify({'message': 'Number validation failed'}), 500