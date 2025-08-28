#!/usr/bin/env python3
"""
Secure Banking Application
A Flask-based banking application with comprehensive security features,
mobile money integration, and interbank transfer capabilities.
"""

import os
from app import create_app, db, socketio
from app.models import User, Account, Transaction, MobileMoneyTransaction, InterbankTransaction, AuditLog

# Create application instance
flask_app = create_app()

# Import realtime service to register socketio handlers
import app.services.realtime

@flask_app.shell_context_processor
def make_shell_context():
    """Make database models available in Flask shell."""
    return {
        'db': db,
        'User': User,
        'Account': Account,
        'Transaction': Transaction,
        'MobileMoneyTransaction': MobileMoneyTransaction,
        'InterbankTransaction': InterbankTransaction,
        'AuditLog': AuditLog
    }

@flask_app.cli.command()
def init_db():
    """Initialize the database with tables."""
    db.create_all()
    print("Database tables created successfully!")

@flask_app.cli.command()
def create_admin():
    """Create an admin user."""
    from datetime import date
    
    admin_email = input("Enter admin email: ")
    admin_password = input("Enter admin password: ")
    
    # Check if admin already exists
    existing_admin = User.query.filter_by(email=admin_email).first()
    if existing_admin:
        print("Admin user already exists!")
        return
    
    # Create admin user
    admin = User(
        email=admin_email,
        username='admin',
        password=admin_password,
        first_name='System',
        last_name='Administrator',
        phone='0000000000',
        date_of_birth=date(1990, 1, 1)
    )
    
    admin.is_verified = True
    admin.kyc_status = 'approved'
    
    db.session.add(admin)
    db.session.commit()
    
    print(f"Admin user created successfully: {admin_email}")

@flask_app.cli.command()
def seed_data():
    """Seed the database with sample data for testing."""
    from datetime import date
    from decimal import Decimal
    
    print("Seeding database with sample data...")
    
    # Create sample users
    users_data = [
        {
            'email': 'john.doe@example.com',
            'username': 'johndoe',
            'password': 'SecurePass123!',
            'first_name': 'John',
            'last_name': 'Doe',
            'phone': '233244123456',
            'date_of_birth': date(1985, 5, 15)
        },
        {
            'email': 'jane.smith@example.com',
            'username': 'janesmith',
            'password': 'SecurePass456!',
            'first_name': 'Jane',
            'last_name': 'Smith',
            'phone': '233244789012',
            'date_of_birth': date(1990, 8, 22)
        }
    ]
    
    for user_data in users_data:
        existing_user = User.query.filter_by(email=user_data['email']).first()
        if not existing_user:
            user = User(**user_data)
            user.is_verified = True
            user.kyc_status = 'approved'
            db.session.add(user)
            db.session.flush()
            
            # Create sample accounts for each user
            accounts_data = [
                {
                    'user_id': user.id,
                    'account_type': 'savings',
                    'account_name': f'{user.first_name} Savings Account',
                    'currency': 'GHS'
                },
                {
                    'user_id': user.id,
                    'account_type': 'checking',
                    'account_name': f'{user.first_name} Checking Account',
                    'currency': 'GHS'
                }
            ]
            
            for account_data in accounts_data:
                account = Account(**account_data)
                # Add initial balance
                account.balance = Decimal('5000.00')
                account.available_balance = Decimal('5000.00')
                db.session.add(account)
    
    db.session.commit()
    print("Sample data seeded successfully!")

@flask_app.cli.command()
def run_security_audit():
    """Run security audit checks."""
    print("Running security audit...")
    
    # Check for users without KYC
    users_no_kyc = User.query.filter(User.kyc_status != 'approved').count()
    print(f"Users without approved KYC: {users_no_kyc}")
    
    # Check for high-risk transactions
    high_risk_transactions = Transaction.query.filter(Transaction.risk_score > 0.7).count()
    print(f"High-risk transactions: {high_risk_transactions}")
    
    # Check for failed login attempts
    failed_logins = AuditLog.query.filter(
        AuditLog.action == 'login_failed'
    ).count()
    print(f"Failed login attempts: {failed_logins}")
    
    # Check for security alerts
    security_alerts = AuditLog.query.filter(AuditLog.security_alert == True).count()
    print(f"Security alerts: {security_alerts}")
    
    print("Security audit completed!")

@flask_app.cli.command()
def cleanup_logs():
    """Clean up old audit logs (older than 90 days)."""
    from datetime import datetime, timedelta
    
    cutoff_date = datetime.utcnow() - timedelta(days=90)
    
    old_logs = AuditLog.query.filter(AuditLog.created_at < cutoff_date)
    count = old_logs.count()
    
    if count > 0:
        old_logs.delete()
        db.session.commit()
        print(f"Cleaned up {count} old audit log entries")
    else:
        print("No old audit logs to clean up")

@flask_app.cli.command()
def check_config():
    """Check application configuration."""
    print("Checking application configuration...")
    
    required_configs = [
        'SECRET_KEY',
        'JWT_SECRET_KEY',
        'DATABASE_URL',
        'ENCRYPTION_KEY'
    ]
    
    missing_configs = []
    for config in required_configs:
        if not flask_app.config.get(config):
            missing_configs.append(config)
    
    if missing_configs:
        print(f"⚠️  Missing configurations: {', '.join(missing_configs)}")
    else:
        print("✅ All required configurations are present")
    
    # Check mobile money configurations
    momo_configs = {
        'MTN': ['MTN_MOMO_API_KEY', 'MTN_MOMO_USER_ID', 'MTN_MOMO_SUBSCRIPTION_KEY'],
        'Airtel': ['AIRTEL_MOMO_CLIENT_ID', 'AIRTEL_MOMO_CLIENT_SECRET'],
        'Vodafone': ['VODAFONE_MOMO_API_KEY']
    }
    
    for provider, configs in momo_configs.items():
        missing = [c for c in configs if not flask_app.config.get(c)]
        if missing:
            print(f"⚠️  {provider} MoMo missing configs: {', '.join(missing)}")
        else:
            print(f"✅ {provider} MoMo configuration complete")
    
    print("Configuration check completed!")

if __name__ == '__main__':
    import sys
    port = 5000
    if len(sys.argv) > 1 and sys.argv[1] == '--port' and len(sys.argv) > 2:
        port = int(sys.argv[2])
    socketio.run(flask_app, debug=True, host='0.0.0.0', port=port, allow_unsafe_werkzeug=True)