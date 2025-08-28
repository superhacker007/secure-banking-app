from flask_socketio import emit, join_room, leave_room
from app import socketio
from app.models.user import User
from app.models.account import Account
import logging

class RealtimeService:
    """Service for handling real-time balance updates and notifications."""
    
    @staticmethod
    def emit_balance_update(account_id, user_id=None):
        """Emit balance update for a specific account."""
        try:
            account = Account.query.get(account_id)
            if not account:
                logging.error(f"Account {account_id} not found for balance update")
                return
            
            # If user_id is not provided, get it from the account
            if not user_id:
                user_id = account.user_id
            
            balance_data = {
                'account_id': account.id,
                'account_number': account.account_number,
                'balance': float(account.balance),
                'available_balance': float(account.available_balance),
                'currency': account.currency,
                'updated_at': account.updated_at.isoformat() if account.updated_at else None
            }
            
            # Emit to specific user room
            socketio.emit('balance_updated', balance_data, room=f'user_{user_id}')
            
            # Also emit to admin dashboard for monitoring
            socketio.emit('admin_balance_update', {
                'user_id': user_id,
                'account_data': balance_data
            }, room='admin_dashboard')
            
            logging.info(f"Balance update emitted for account {account.account_number}")
            
        except Exception as e:
            logging.error(f"Error emitting balance update for account {account_id}: {str(e)}")
    
    @staticmethod
    def emit_transaction_notification(transaction, affected_user_ids):
        """Emit transaction notification to affected users."""
        try:
            transaction_data = transaction.to_dict(include_sensitive=False)
            
            # Emit to all affected users
            for user_id in affected_user_ids:
                socketio.emit('transaction_completed', transaction_data, room=f'user_{user_id}')
            
            # Emit to admin dashboard
            socketio.emit('admin_transaction_update', {
                'transaction': transaction_data,
                'affected_users': affected_user_ids
            }, room='admin_dashboard')
            
            logging.info(f"Transaction notification emitted for transaction {transaction.reference_number}")
            
        except Exception as e:
            logging.error(f"Error emitting transaction notification: {str(e)}")
    
    @staticmethod
    def emit_account_status_update(account_id, status_change):
        """Emit account status changes (frozen, unfrozen, etc.)."""
        try:
            account = Account.query.get(account_id)
            if not account:
                return
            
            status_data = {
                'account_id': account.id,
                'account_number': account.account_number,
                'status': account.status,
                'is_frozen': account.is_frozen,
                'freeze_reason': account.freeze_reason,
                'change_type': status_change
            }
            
            # Emit to account owner
            socketio.emit('account_status_changed', status_data, room=f'user_{account.user_id}')
            
            # Emit to admin dashboard
            socketio.emit('admin_account_status_update', status_data, room='admin_dashboard')
            
            logging.info(f"Account status update emitted for account {account.account_number}")
            
        except Exception as e:
            logging.error(f"Error emitting account status update: {str(e)}")

@socketio.on('connect')
def handle_connect(auth):
    """Handle client connection."""
    try:
        # In a real implementation, you'd authenticate the user here
        # For now, we'll use a simple auth token
        user_id = auth.get('user_id') if auth else None
        user_role = auth.get('role') if auth else 'user'
        
        if user_id:
            # Join user-specific room
            join_room(f'user_{user_id}')
            logging.info(f"User {user_id} connected to real-time updates")
            
            # Join admin room if user is admin
            if user_role == 'admin':
                join_room('admin_dashboard')
                logging.info(f"Admin user {user_id} joined admin dashboard room")
                
            emit('connected', {'status': 'connected', 'user_id': user_id})
        else:
            emit('error', {'message': 'Authentication required'})
            
    except Exception as e:
        logging.error(f"Error handling connection: {str(e)}")
        emit('error', {'message': 'Connection failed'})

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection."""
    logging.info("Client disconnected from real-time updates")

@socketio.on('join_user_room')
def handle_join_user_room(data):
    """Allow users to join their specific room for updates."""
    try:
        user_id = data.get('user_id')
        if user_id:
            join_room(f'user_{user_id}')
            emit('joined_room', {'room': f'user_{user_id}'})
            logging.info(f"User {user_id} joined their room")
    except Exception as e:
        logging.error(f"Error joining user room: {str(e)}")
        emit('error', {'message': 'Failed to join room'})

@socketio.on('join_admin_room')
def handle_join_admin_room(data):
    """Allow admin users to join the admin dashboard room."""
    try:
        # In a real implementation, verify admin privileges
        user_role = data.get('role')
        if user_role == 'admin':
            join_room('admin_dashboard')
            emit('joined_room', {'room': 'admin_dashboard'})
            logging.info("Admin user joined dashboard room")
        else:
            emit('error', {'message': 'Admin privileges required'})
    except Exception as e:
        logging.error(f"Error joining admin room: {str(e)}")
        emit('error', {'message': 'Failed to join admin room'})