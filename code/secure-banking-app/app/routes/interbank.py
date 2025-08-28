from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from marshmallow import Schema, fields, ValidationError
from decimal import Decimal
from datetime import datetime, date, timedelta
from app import db, limiter
from app.models.user import User
from app.models.account import Account
from app.models.interbank_transaction import InterbankTransaction
from app.models.audit_log import AuditLog

interbank_bp = Blueprint('interbank', __name__)

# Validation schemas
class InterbankTransferSchema(Schema):
    transfer_type = fields.Str(required=True, validate=lambda x: x in ['swift', 'ach', 'rtgs', 'local_transfer'])
    amount = fields.Decimal(required=True, validate=lambda x: x > 0 and x <= 1000000)  # Max 1M
    from_account_id = fields.Int(required=True)
    beneficiary_bank_name = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 3)
    beneficiary_bank_code = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 3)
    beneficiary_name = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 3)
    beneficiary_account_number = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 5)
    purpose_of_payment = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 5)
    beneficiary_bank_address = fields.Str(load_default='')
    beneficiary_address = fields.Str(load_default='')
    beneficiary_phone = fields.Str(load_default='')
    beneficiary_email = fields.Email(load_default='')
    payment_details = fields.Str(load_default='')
    remittance_information = fields.Str(load_default='')
    value_date = fields.Date(load_default=None)

class BankSearchSchema(Schema):
    query = fields.Str(required=True, validate=lambda x: len(x.strip()) >= 2)
    country = fields.Str(load_default='GH')
    transfer_type = fields.Str(load_default='swift')

def get_client_ip():
    """Get client IP address considering proxy headers."""
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0].strip()
    elif request.headers.get('X-Real-IP'):
        return request.headers.get('X-Real-IP')
    else:
        return request.remote_addr

@interbank_bp.route('/banks/search', methods=['GET'])
@jwt_required()
@limiter.limit("20 per minute")
def search_banks():
    """Search for banks by name or code."""
    try:
        query = request.args.get('query', '').strip()
        country = request.args.get('country', 'GH')
        transfer_type = request.args.get('transfer_type', 'swift')
        
        if len(query) < 2:
            return jsonify({'message': 'Query must be at least 2 characters'}), 400
        
        # Mock bank data - in production, this would query a real bank directory
        mock_banks = [
            {
                'name': 'Ghana Commercial Bank',
                'swift_code': 'GCBLGHAC',
                'bank_code': 'GCB001',
                'country': 'GH',
                'address': 'Accra, Ghana',
                'supported_types': ['swift', 'local_transfer', 'rtgs']
            },
            {
                'name': 'Ecobank Ghana Limited',
                'swift_code': 'ECOCGHAC',
                'bank_code': 'ECO001',
                'country': 'GH',
                'address': 'Accra, Ghana',
                'supported_types': ['swift', 'local_transfer']
            },
            {
                'name': 'Standard Chartered Bank Ghana Limited',
                'swift_code': 'SCBLGHAC',
                'bank_code': 'SCB001',
                'country': 'GH',
                'address': 'Accra, Ghana',
                'supported_types': ['swift', 'local_transfer', 'rtgs']
            },
            {
                'name': 'Zenith Bank Ghana Limited',
                'swift_code': 'ZEIBGHAC',
                'bank_code': 'ZEN001',
                'country': 'GH',
                'address': 'Accra, Ghana',
                'supported_types': ['local_transfer']
            },
            {
                'name': 'Citibank N.A. Ghana',
                'swift_code': 'CITIGHAC',
                'bank_code': 'CTI001',
                'country': 'GH',
                'address': 'Accra, Ghana',
                'supported_types': ['swift', 'rtgs']
            }
        ]
        
        # Filter banks based on query
        query_lower = query.lower()
        filtered_banks = []
        
        for bank in mock_banks:
            if (query_lower in bank['name'].lower() or 
                query_lower in bank['swift_code'].lower() or 
                query_lower in bank['bank_code'].lower()):
                
                # Check if bank supports the requested transfer type
                if transfer_type in bank['supported_types']:
                    filtered_banks.append(bank)
        
        return jsonify({
            'banks': filtered_banks,
            'query': query,
            'country': country,
            'transfer_type': transfer_type
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Bank search error: {str(e)}")
        return jsonify({'message': 'Bank search failed'}), 500

@interbank_bp.route('/transfer-types', methods=['GET'])
@jwt_required()
def get_transfer_types():
    """Get available interbank transfer types and their details."""
    try:
        transfer_types = {
            'swift': {
                'name': 'SWIFT International Transfer',
                'description': 'International wire transfer using SWIFT network',
                'processing_time': '1-3 business days',
                'fee_structure': 'Fixed fee + correspondent bank charges',
                'min_amount': 100.0,
                'max_amount': 1000000.0,
                'requires_approval': True,
                'supported_currencies': ['USD', 'EUR', 'GBP', 'GHS'],
                'required_fields': [
                    'beneficiary_bank_name', 'beneficiary_bank_code', 'beneficiary_name',
                    'beneficiary_account_number', 'beneficiary_address', 'purpose_of_payment'
                ]
            },
            'rtgs': {
                'name': 'Real-Time Gross Settlement',
                'description': 'Real-time domestic high-value transfer',
                'processing_time': 'Immediate (during business hours)',
                'fee_structure': 'Fixed fee based on amount',
                'min_amount': 5000.0,
                'max_amount': 1000000.0,
                'requires_approval': False,
                'supported_currencies': ['GHS'],
                'required_fields': [
                    'beneficiary_bank_name', 'beneficiary_bank_code', 'beneficiary_name',
                    'beneficiary_account_number', 'purpose_of_payment'
                ]
            },
            'ach': {
                'name': 'Automated Clearing House',
                'description': 'Batch processed domestic transfer',
                'processing_time': '1-2 business days',
                'fee_structure': 'Low fixed fee',
                'min_amount': 1.0,
                'max_amount': 100000.0,
                'requires_approval': False,
                'supported_currencies': ['GHS'],
                'required_fields': [
                    'beneficiary_bank_name', 'beneficiary_bank_code', 'beneficiary_name',
                    'beneficiary_account_number', 'purpose_of_payment'
                ]
            },
            'local_transfer': {
                'name': 'Local Bank Transfer',
                'description': 'Standard domestic bank-to-bank transfer',
                'processing_time': '2-4 hours (business days)',
                'fee_structure': 'Low fixed fee',
                'min_amount': 1.0,
                'max_amount': 50000.0,
                'requires_approval': False,
                'supported_currencies': ['GHS'],
                'required_fields': [
                    'beneficiary_bank_name', 'beneficiary_name', 'beneficiary_account_number'
                ]
            }
        }
        
        return jsonify({'transfer_types': transfer_types}), 200
        
    except Exception as e:
        current_app.logger.error(f"Get transfer types error: {str(e)}")
        return jsonify({'message': 'Failed to fetch transfer types'}), 500

@interbank_bp.route('/transactions', methods=['GET'])
@jwt_required()
def get_interbank_transactions():
    """Get user's interbank transactions."""
    try:
        user_id = get_jwt_identity()
        
        # Get query parameters
        limit = min(int(request.args.get('limit', 20)), 100)
        page = int(request.args.get('page', 1))
        transfer_type = request.args.get('transfer_type')
        status = request.args.get('status')
        
        # Build query
        query = InterbankTransaction.query.filter(
            InterbankTransaction.initiated_by == user_id
        )
        
        # Apply filters
        if transfer_type:
            query = query.filter(InterbankTransaction.transfer_type == transfer_type)
        
        if status:
            query = query.filter(InterbankTransaction.status == status)
        
        # Paginate results
        transactions = query.order_by(InterbankTransaction.created_at.desc()).offset(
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
        current_app.logger.error(f"Get interbank transactions error: {str(e)}")
        return jsonify({'message': 'Failed to fetch transactions'}), 500

@interbank_bp.route('/transactions/<int:transaction_id>', methods=['GET'])
@jwt_required()
def get_interbank_transaction(transaction_id):
    """Get specific interbank transaction details."""
    try:
        user_id = get_jwt_identity()
        
        transaction = InterbankTransaction.query.filter_by(
            id=transaction_id,
            initiated_by=user_id
        ).first()
        
        if not transaction:
            return jsonify({'message': 'Transaction not found'}), 404
        
        return jsonify({'transaction': transaction.to_dict(include_sensitive=True)}), 200
        
    except Exception as e:
        current_app.logger.error(f"Get interbank transaction error: {str(e)}")
        return jsonify({'message': 'Failed to fetch transaction'}), 500

@interbank_bp.route('/transfer', methods=['POST'])
@jwt_required()
@limiter.limit("3 per hour")
def initiate_interbank_transfer():
    """Initiate an interbank transfer."""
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
        schema = InterbankTransferSchema()
        transfer_data = schema.load(request.json)
        
        # Get source account
        from_account = Account.query.filter_by(
            id=transfer_data['from_account_id'],
            user_id=user_id
        ).first()
        
        if not from_account:
            return jsonify({'message': 'Source account not found'}), 404
        
        # Set value date if not provided
        if not transfer_data.get('value_date'):
            transfer_data['value_date'] = date.today()
        
        # Create interbank transaction
        ib_transaction = InterbankTransaction(
            transfer_type=transfer_data['transfer_type'],
            amount=transfer_data['amount'],
            from_account_id=from_account.id,
            beneficiary_bank_name=transfer_data['beneficiary_bank_name'],
            beneficiary_bank_code=transfer_data['beneficiary_bank_code'],
            beneficiary_name=transfer_data['beneficiary_name'],
            beneficiary_account_number=transfer_data['beneficiary_account_number'],
            purpose_of_payment=transfer_data['purpose_of_payment'],
            initiated_by=user_id,
            beneficiary_bank_address=transfer_data.get('beneficiary_bank_address', ''),
            beneficiary_address=transfer_data.get('beneficiary_address', ''),
            beneficiary_phone=transfer_data.get('beneficiary_phone', ''),
            beneficiary_email=transfer_data.get('beneficiary_email', ''),
            payment_details=transfer_data.get('payment_details', ''),
            remittance_information=transfer_data.get('remittance_information', '')
        )
        
        ib_transaction.value_date = transfer_data['value_date']
        
        db.session.add(ib_transaction)
        db.session.flush()  # Get transaction ID
        
        # Check if transaction requires approval
        if ib_transaction.requires_approval():
            db.session.commit()
            
            # Log approval requirement
            AuditLog.log_event(
                action='interbank_requires_approval',
                user_id=user_id,
                resource_type='interbank_transaction',
                resource_id=ib_transaction.id,
                details=f'Interbank transfer {ib_transaction.reference_number} requires approval. Amount: {ib_transaction.amount}',
                compliance_flag=True
            )
            
            return jsonify({
                'message': 'Transfer created successfully. Approval required before processing.',
                'transaction': ib_transaction.to_dict(include_sensitive=True),
                'requires_approval': True
            }), 201
        
        else:
            # Process immediately
            try:
                ib_transaction.process()
                db.session.commit()
                
                return jsonify({
                    'message': 'Transfer initiated successfully',
                    'transaction': ib_transaction.to_dict(include_sensitive=True)
                }), 201
                
            except Exception as process_error:
                db.session.rollback()
                return jsonify({
                    'message': 'Transfer validation failed',
                    'error': str(process_error)
                }), 400
        
    except ValidationError as e:
        return jsonify({'message': 'Validation error', 'errors': e.messages}), 400
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Interbank transfer error: {str(e)}")
        return jsonify({'message': 'Transfer initiation failed'}), 500

@interbank_bp.route('/transactions/<int:transaction_id>/cancel', methods=['POST'])
@jwt_required()
@limiter.limit("3 per minute")
def cancel_interbank_transaction(transaction_id):
    """Cancel a pending interbank transaction."""
    try:
        user_id = get_jwt_identity()
        
        transaction = InterbankTransaction.query.filter_by(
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
        current_app.logger.error(f"Cancel interbank transaction error: {str(e)}")
        return jsonify({'message': 'Transaction cancellation failed'}), 500

@interbank_bp.route('/fees/calculate', methods=['POST'])
@jwt_required()
@limiter.limit("20 per minute")
def calculate_transfer_fees():
    """Calculate fees for an interbank transfer."""
    try:
        data = request.json
        transfer_type = data.get('transfer_type')
        amount = data.get('amount')
        
        if not transfer_type or not amount:
            return jsonify({'message': 'Transfer type and amount are required'}), 400
        
        try:
            amount = Decimal(str(amount))
        except:
            return jsonify({'message': 'Invalid amount format'}), 400
        
        if transfer_type not in ['swift', 'ach', 'rtgs', 'local_transfer']:
            return jsonify({'message': 'Invalid transfer type'}), 400
        
        # Calculate fees based on transfer type
        fee_structure = {}
        
        if transfer_type == 'swift':
            our_bank_fee = Decimal('50.00')
            if amount > 10000:
                our_bank_fee += amount * Decimal('0.001')  # 0.1% for large amounts
            
            correspondent_fee = Decimal('25.00')
            beneficiary_fee = Decimal('15.00')  # Estimated
            
            fee_structure = {
                'our_bank_fee': float(our_bank_fee),
                'correspondent_bank_fee': float(correspondent_fee),
                'beneficiary_bank_fee': float(beneficiary_fee),
                'total_fee': float(our_bank_fee + correspondent_fee),
                'amount_to_debit': float(amount + our_bank_fee + correspondent_fee),
                'amount_to_credit_beneficiary': float(amount - beneficiary_fee)
            }
            
        elif transfer_type == 'rtgs':
            our_bank_fee = Decimal('25.00')
            if amount > 50000:
                our_bank_fee = Decimal('35.00')
            
            fee_structure = {
                'our_bank_fee': float(our_bank_fee),
                'correspondent_bank_fee': 0.0,
                'beneficiary_bank_fee': 0.0,
                'total_fee': float(our_bank_fee),
                'amount_to_debit': float(amount + our_bank_fee),
                'amount_to_credit_beneficiary': float(amount)
            }
            
        elif transfer_type == 'ach':
            our_bank_fee = Decimal('5.00')
            
            fee_structure = {
                'our_bank_fee': float(our_bank_fee),
                'correspondent_bank_fee': 0.0,
                'beneficiary_bank_fee': 0.0,
                'total_fee': float(our_bank_fee),
                'amount_to_debit': float(amount + our_bank_fee),
                'amount_to_credit_beneficiary': float(amount)
            }
            
        elif transfer_type == 'local_transfer':
            our_bank_fee = Decimal('2.00')
            
            fee_structure = {
                'our_bank_fee': float(our_bank_fee),
                'correspondent_bank_fee': 0.0,
                'beneficiary_bank_fee': 0.0,
                'total_fee': float(our_bank_fee),
                'amount_to_debit': float(amount + our_bank_fee),
                'amount_to_credit_beneficiary': float(amount)
            }
        
        fee_structure.update({
            'transfer_type': transfer_type,
            'amount': float(amount),
            'currency': 'GHS',  # Or get from request
            'processing_time': {
                'swift': '1-3 business days',
                'rtgs': 'Immediate (business hours)',
                'ach': '1-2 business days',
                'local_transfer': '2-4 hours'
            }.get(transfer_type, 'Unknown')
        })
        
        return jsonify({'fee_calculation': fee_structure}), 200
        
    except Exception as e:
        current_app.logger.error(f"Calculate fees error: {str(e)}")
        return jsonify({'message': 'Fee calculation failed'}), 500

@interbank_bp.route('/validate-beneficiary', methods=['POST'])
@jwt_required()
@limiter.limit("10 per minute")
def validate_beneficiary():
    """Validate beneficiary details for interbank transfer."""
    try:
        data = request.json
        
        required_fields = ['beneficiary_bank_code', 'beneficiary_account_number', 'transfer_type']
        for field in required_fields:
            if not data.get(field):
                return jsonify({'message': f'{field} is required'}), 400
        
        transfer_type = data['transfer_type']
        bank_code = data['beneficiary_bank_code']
        account_number = data['beneficiary_account_number']
        
        validation_result = {
            'is_valid': True,
            'bank_code': bank_code,
            'account_number': account_number,
            'transfer_type': transfer_type,
            'validation_checks': []
        }
        
        # Basic validation checks
        if transfer_type == 'swift':
            if len(bank_code) not in [8, 11]:
                validation_result['is_valid'] = False
                validation_result['validation_checks'].append('Invalid SWIFT code length')
            
            if not bank_code.isalnum():
                validation_result['is_valid'] = False
                validation_result['validation_checks'].append('SWIFT code should contain only letters and numbers')
        
        else:
            if len(bank_code) < 3:
                validation_result['is_valid'] = False
                validation_result['validation_checks'].append('Bank code too short')
        
        if len(account_number) < 5:
            validation_result['is_valid'] = False
            validation_result['validation_checks'].append('Account number too short')
        
        # In production, you might validate against actual bank directories
        # or use bank validation services
        
        if validation_result['is_valid']:
            validation_result['validation_checks'].append('All validation checks passed')
        
        return jsonify(validation_result), 200
        
    except Exception as e:
        current_app.logger.error(f"Validate beneficiary error: {str(e)}")
        return jsonify({'message': 'Beneficiary validation failed'}), 500

@interbank_bp.route('/status/<int:transaction_id>/track', methods=['GET'])
@jwt_required()
def track_transfer_status(transaction_id):
    """Track interbank transfer status with detailed updates."""
    try:
        user_id = get_jwt_identity()
        
        transaction = InterbankTransaction.query.filter_by(
            id=transaction_id,
            initiated_by=user_id
        ).first()
        
        if not transaction:
            return jsonify({'message': 'Transaction not found'}), 404
        
        tracking_info = {
            'transaction_id': transaction.id,
            'reference_number': transaction.reference_number,
            'our_reference': transaction.our_reference,
            'their_reference': transaction.their_reference,
            'status': transaction.status,
            'transfer_type': transaction.transfer_type,
            'amount': float(transaction.amount),
            'currency': transaction.currency,
            'created_at': transaction.created_at.isoformat(),
            'expected_settlement_date': transaction.expected_settlement_date.isoformat() if transaction.expected_settlement_date else None,
            'actual_settlement_date': transaction.actual_settlement_date.isoformat() if transaction.actual_settlement_date else None,
            'beneficiary_bank_name': transaction.beneficiary_bank_name,
            'beneficiary_name': transaction.beneficiary_name,
            'status_updates': transaction.status_updates or []
        }
        
        # Add estimated completion time based on transfer type
        if transaction.status in ['processing', 'sent_to_bank']:
            if transaction.transfer_type == 'swift':
                tracking_info['estimated_completion'] = 'Within 1-3 business days'
            elif transaction.transfer_type == 'rtgs':
                tracking_info['estimated_completion'] = 'Within business hours today'
            elif transaction.transfer_type == 'ach':
                tracking_info['estimated_completion'] = 'Within 1-2 business days'
            elif transaction.transfer_type == 'local_transfer':
                tracking_info['estimated_completion'] = 'Within 2-4 hours'
        
        return jsonify({'tracking': tracking_info}), 200
        
    except Exception as e:
        current_app.logger.error(f"Track transfer error: {str(e)}")
        return jsonify({'message': 'Transfer tracking failed'}), 500