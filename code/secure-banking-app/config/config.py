import os
from datetime import timedelta
from dotenv import load_dotenv
import redis

load_dotenv()

class Config:
    """Base configuration class with security-first defaults."""
    
    # Flask Configuration
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-fallback-key'
    FLASK_ENV = os.environ.get('FLASK_ENV') or 'production'
    
    # Database Configuration
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///banking.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_pre_ping': True,
        'pool_recycle': 300,
    }
    
    # JWT Configuration
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or SECRET_KEY
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(seconds=int(os.environ.get('JWT_ACCESS_TOKEN_EXPIRES', 900)))
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(seconds=int(os.environ.get('JWT_REFRESH_TOKEN_EXPIRES', 2592000)))
    JWT_BLACKLIST_ENABLED = True
    JWT_BLACKLIST_TOKEN_CHECKS = ['access', 'refresh']
    JWT_CSRF_METHODS = []  # Disable CSRF for all methods
    JWT_CSRF_IN_COOKIES = False
    JWT_IDENTITY_CLAIM = 'sub'
    JWT_ENCODE_ISSUER = None
    
    # Security Configuration
    BCRYPT_LOG_ROUNDS = int(os.environ.get('BCRYPT_LOG_ROUNDS', 12))
    WTF_CSRF_ENABLED = True
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    
    # Redis Configuration
    REDIS_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')
    
    # Rate Limiting Configuration
    RATELIMIT_STORAGE_URL = os.environ.get('RATELIMIT_STORAGE_URL', 'redis://localhost:6379/1')
    RATELIMIT_DEFAULT = "1000 per hour"
    RATELIMIT_HEADERS_ENABLED = True
    
    # Session Configuration
    SESSION_TYPE = 'redis'
    SESSION_REDIS = redis.from_url(os.environ.get('REDIS_URL', 'redis://localhost:6379/0'))
    SESSION_PERMANENT = False
    SESSION_USE_SIGNER = True
    SESSION_KEY_PREFIX = 'banking_session:'
    
    # Mobile Money API Configuration
    MTN_MOMO_API_KEY = os.environ.get('MTN_MOMO_API_KEY')
    MTN_MOMO_USER_ID = os.environ.get('MTN_MOMO_USER_ID')
    MTN_MOMO_SUBSCRIPTION_KEY = os.environ.get('MTN_MOMO_SUBSCRIPTION_KEY')
    MTN_MOMO_BASE_URL = os.environ.get('MTN_MOMO_BASE_URL', 'https://sandbox.momodeveloper.mtn.com')
    
    AIRTEL_MOMO_CLIENT_ID = os.environ.get('AIRTEL_MOMO_CLIENT_ID')
    AIRTEL_MOMO_CLIENT_SECRET = os.environ.get('AIRTEL_MOMO_CLIENT_SECRET')
    AIRTEL_MOMO_BASE_URL = os.environ.get('AIRTEL_MOMO_BASE_URL', 'https://openapiuat.airtel.africa')
    
    VODAFONE_MOMO_API_KEY = os.environ.get('VODAFONE_MOMO_API_KEY')
    VODAFONE_MOMO_BASE_URL = os.environ.get('VODAFONE_MOMO_BASE_URL', 'https://api.mpesa.vm.co.mz')
    
    # Interbank Transfer Configuration
    SWIFT_CODE = os.environ.get('SWIFT_CODE', 'BANKGHAC')
    BANK_CODE = os.environ.get('BANK_CODE', 'GCB001')
    INTERBANK_API_KEY = os.environ.get('INTERBANK_API_KEY')
    
    # Encryption Configuration
    ENCRYPTION_KEY = os.environ.get('ENCRYPTION_KEY')
    
    # Logging Configuration
    LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')
    LOG_FILE = os.environ.get('LOG_FILE', 'logs/banking.log')
    
    # Email Configuration
    MAIL_SERVER = os.environ.get('MAIL_SERVER', 'localhost')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'True').lower() == 'true'
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    
    # Application Settings
    MAX_LOGIN_ATTEMPTS = int(os.environ.get('MAX_LOGIN_ATTEMPTS', 5))
    ACCOUNT_LOCKOUT_DURATION = int(os.environ.get('ACCOUNT_LOCKOUT_DURATION', 1800))
    MIN_PASSWORD_LENGTH = int(os.environ.get('MIN_PASSWORD_LENGTH', 8))
    
    # Security Headers Configuration
    FORCE_HTTPS = True
    SESSION_COOKIE_SECURE = True
    PREFERRED_URL_SCHEME = 'https'


class DevelopmentConfig(Config):
    """Development configuration with relaxed security for local development."""
    DEBUG = True
    FORCE_HTTPS = False
    SESSION_COOKIE_SECURE = False
    PREFERRED_URL_SCHEME = 'http'
    BCRYPT_LOG_ROUNDS = 4  # Faster for development


class ProductionConfig(Config):
    """Production configuration with maximum security."""
    DEBUG = False
    TESTING = False
    FORCE_HTTPS = True
    BCRYPT_LOG_ROUNDS = 15  # More secure for production
    

class TestingConfig(Config):
    """Testing configuration."""
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    BCRYPT_LOG_ROUNDS = 4  # Fast for testing
    WTF_CSRF_ENABLED = False
    FORCE_HTTPS = False
    SESSION_COOKIE_SECURE = False


config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}