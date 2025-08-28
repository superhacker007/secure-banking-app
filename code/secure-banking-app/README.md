# Secure Banking Application

A comprehensive, security-first Flask banking application with mobile money integration, interbank transfers, and enterprise-grade security features designed to meet industry standards including PCI DSS compliance.

## 🏦 Features

### Core Banking

- **User Management**: Secure registration, authentication with JWT tokens
- **Account Management**: Multiple account types (savings, checking, business, loan)
- **Transaction Processing**: Internal transfers, deposits, withdrawals with real-time processing
- **Balance Management**: Real-time balance updates with transaction limits

### Mobile Money Integration

- **MTN Mobile Money**: Complete integration with MTN MoMo APIs
- **Airtel Money**: Full support for Airtel Money transactions
- **Vodafone Cash**: M-Pesa integration for Vodafone customers
- **Bi-directional Transfers**: Pay-in and pay-out capabilities

### Interbank Transfers

- **SWIFT Transfers**: International wire transfers
- **RTGS**: Real-time gross settlement for high-value transactions
- **ACH**: Automated clearing house for batch processing
- **Local Transfers**: Domestic bank-to-bank transfers

### Security & Compliance

- **PCI DSS Compliance**: Built with Payment Card Industry standards
- **End-to-End Encryption**: AES-256 encryption for sensitive data
- **JWT Authentication**: Secure token-based authentication
- **Rate Limiting**: Protection against brute force attacks
- **Audit Logging**: Comprehensive transaction and security logging
- **Risk Management**: Real-time transaction risk scoring

## 🛡️ Security Features

### Authentication & Authorization

- Multi-factor authentication ready
- Account lockout after failed attempts
- Password complexity requirements
- Session management with token blacklisting

### Data Protection

- Encrypted sensitive data at rest
- Secure password hashing with bcrypt
- Input validation and sanitization
- SQL injection prevention
- XSS protection

### Security Headers

- Content Security Policy (CSP)
- HTTP Strict Transport Security (HSTS)
- X-Frame-Options
- X-Content-Type-Options
- X-XSS-Protection

### Monitoring & Compliance

- Real-time security alerts
- Suspicious activity detection
- Comprehensive audit trails
- Compliance reporting
- Transaction monitoring

## 🚀 Quick Start

### Prerequisites

- Python 3.8+
- PostgreSQL (for production) or SQLite (for development)
- Redis (for rate limiting and caching)

### Installation

1. **Clone the repository**

   ```bash
   git clone https://github.com/your-repo/secure-banking-app.git
   cd secure-banking-app
   ```

2. **Create virtual environment**

   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

4. **Environment configuration**

   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

5. **Initialize database**

   ```bash
   python app.py init-db
   ```

6. **Seed sample data** (optional)

   ```bash
   python app.py seed-data
   ```

7. **Run the application**
   ```bash
   python app.py
   ```

The application will be available at `http://localhost:5001`

### Production Deployment

For production deployment with Gunicorn:

```bash
gunicorn --bind 0.0.0.0:8000 --workers 4 wsgi:application
```

## 📊 API Documentation

### Authentication Endpoints

#### Register User

```http
POST /api/auth/register
Content-Type: application/json

{
  "email": "user@example.com",
  "username": "username",
  "password": "SecurePass123!",
  "first_name": "John",
  "last_name": "Doe",
  "phone": "233244123456",
  "date_of_birth": "1990-01-01"
}
```

#### Login

```http
POST /api/auth/login
Content-Type: application/json

{
  "identifier": "user@example.com",
  "password": "SecurePass123!"
}
```

### Account Management

#### Get User Accounts

```http
GET /api/accounts/
Authorization: Bearer <token>
```

#### Create Account

```http
POST /api/accounts/
Authorization: Bearer <token>
Content-Type: application/json

{
  "account_type": "savings",
  "account_name": "My Savings Account",
  "currency": "GHS",
  "initial_deposit": 1000.00
}
```

### Transaction Endpoints

#### Transfer Funds

```http
POST /api/transactions/transfer
Authorization: Bearer <token>
Content-Type: application/json

{
  "from_account_id": 1,
  "to_account_number": "1234567890",
  "amount": 500.00,
  "description": "Transfer to friend"
}
```

#### Mobile Money Pay-out

```http
POST /api/mobile-money/pay-out
Authorization: Bearer <token>
Content-Type: application/json

{
  "provider": "mtn",
  "amount": 100.00,
  "mobile_number": "233244123456",
  "account_id": 1,
  "description": "Mobile money transfer"
}
```

#### Interbank Transfer

```http
POST /api/interbank/transfer
Authorization: Bearer <token>
Content-Type: application/json

{
  "transfer_type": "swift",
  "amount": 5000.00,
  "from_account_id": 1,
  "beneficiary_bank_name": "Ghana Commercial Bank",
  "beneficiary_bank_code": "GCBLGHAC",
  "beneficiary_name": "John Doe",
  "beneficiary_account_number": "0123456789",
  "purpose_of_payment": "Business payment"
}
```

## 🧪 Testing

Run the test suite:

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app --cov-report=html

# Run specific test categories
pytest -m security  # Security tests only
pytest tests/test_auth.py  # Authentication tests only
```

### Security Testing

The application includes comprehensive security tests:

- Authentication and authorization
- Input validation and sanitization
- SQL injection prevention
- XSS protection
- Rate limiting
- Password security
- Audit logging
- Compliance features

## 🔧 Configuration

### Environment Variables

Key configuration variables in `.env`:

```bash
# Flask Configuration
FLASK_ENV=development
SECRET_KEY=your-super-secret-key
JWT_SECRET_KEY=your-jwt-secret-key

# Database
DATABASE_URL=sqlite:///banking.db

# Security
BCRYPT_LOG_ROUNDS=12
JWT_ACCESS_TOKEN_EXPIRES=900
ENCRYPTION_KEY=your-32-byte-base64-key

# Mobile Money APIs
MTN_MOMO_API_KEY=your-mtn-api-key
MTN_MOMO_USER_ID=your-mtn-user-id
MTN_MOMO_SUBSCRIPTION_KEY=your-mtn-subscription-key

AIRTEL_MOMO_CLIENT_ID=your-airtel-client-id
AIRTEL_MOMO_CLIENT_SECRET=your-airtel-client-secret

VODAFONE_MOMO_API_KEY=your-vodafone-api-key

# Rate Limiting
RATELIMIT_STORAGE_URL=redis://localhost:6379
```

### Mobile Money Setup

#### MTN Mobile Money

1. Register at [MTN MoMo Developer Portal](https://momodeveloper.mtn.com)
2. Create subscription keys for Collections and Disbursements
3. Generate API user and key
4. Configure sandbox/production environment

#### Airtel Money

1. Register at [Airtel Developer Portal](https://developers.airtel.africa)
2. Create application and get client credentials
3. Configure OAuth2 authentication

#### Vodafone M-Pesa

1. Contact Vodafone for API access
2. Configure service provider codes
3. Set up webhook endpoints

## 📋 CLI Commands

The application includes helpful CLI commands:

```bash
# Database management
python app.py init-db          # Initialize database
python app.py seed-data        # Add sample data

# User management
python app.py create-admin     # Create admin user

# Security and maintenance
python app.py run-security-audit  # Run security audit
python app.py cleanup-logs        # Clean old audit logs
python app.py check-config        # Verify configuration
```

## 🏗️ Architecture

### Project Structure

```
secure-banking-app/
├── app/
│   ├── __init__.py           # Application factory
│   ├── models/               # Database models
│   │   ├── user.py
│   │   ├── account.py
│   │   ├── transaction.py
│   │   ├── mobile_money_transaction.py
│   │   ├── interbank_transaction.py
│   │   └── audit_log.py
│   ├── routes/               # API endpoints
│   │   ├── auth.py
│   │   ├── accounts.py
│   │   ├── transactions.py
│   │   ├── mobile_money.py
│   │   └── interbank.py
│   ├── services/             # Business logic
│   │   └── mobile_money.py
│   └── utils/                # Utilities
├── config/                   # Configuration
├── tests/                    # Test suite
├── migrations/               # Database migrations
└── logs/                    # Application logs
```

### Database Design

The application uses a comprehensive database schema with:

- **Users**: Authentication and profile data
- **Accounts**: Bank accounts with balance management
- **Transactions**: All transaction types with audit trails
- **Mobile Money Transactions**: Specialized mobile money operations
- **Interbank Transactions**: Cross-bank transfer management
- **Audit Logs**: Comprehensive security and compliance logging

## 🔐 Security Best Practices

### Implementation Guidelines

1. **Never store sensitive data in plaintext**
2. **Always validate and sanitize user inputs**
3. **Use parameterized queries to prevent SQL injection**
4. **Implement proper error handling without information disclosure**
5. **Log all security-relevant events**
6. **Regular security audits and penetration testing**
7. **Keep dependencies updated**
8. **Use HTTPS in production**

### PCI DSS Compliance

The application implements key PCI DSS requirements:

- **Secure network architecture**
- **Strong access controls**
- **Encrypted data transmission**
- **Regular security testing**
- **Comprehensive monitoring**

## 📈 Monitoring & Logging

### Audit Trail

- All user actions logged
- Transaction history maintained
- Security events tracked
- Compliance reporting available

### Performance Monitoring

- Transaction processing times
- API response times
- Database query performance
- Error rates and patterns

### Security Monitoring

- Failed authentication attempts
- Suspicious transaction patterns
- Unusual access patterns
- Compliance violations

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Implement changes with tests
4. Ensure security compliance
5. Submit pull request

### Code Standards

- Follow PEP 8 style guidelines
- Include comprehensive tests
- Document security implications
- Update API documentation

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🆘 Support

For support and questions:

- Create an issue on GitHub
- Check the documentation
- Review security guidelines

## ⚠️ Security Notice

This application handles sensitive financial data. Always:

- Use strong passwords and API keys
- Enable HTTPS in production
- Regular security audits
- Monitor for suspicious activities
- Keep all dependencies updated
- Follow banking industry security standards

---

**Note**: This application is designed for educational and demonstration purposes. For production use in a banking environment, additional security measures, regulatory compliance, and thorough security auditing are required.
