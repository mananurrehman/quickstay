import os
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()


class Config:
    HOTEL_TIMEZONE = os.getenv('HOTEL_TIMEZONE', 'Asia/Karachi')
    HOTEL_ADDRESS = os.getenv('HOTEL_ADDRESS', '')
    HOTEL_PHONE = os.getenv('HOTEL_PHONE', '')
    HOTEL_EMAIL = os.getenv('HOTEL_EMAIL', '')
    SECRET_KEY = os.getenv('SECRET_KEY')
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL', '')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {'hide_parameters': True, 'pool_pre_ping': True}

    MAX_CONTENT_LENGTH = 31 * 1024 * 1024
    MAX_FORM_PARTS = 64
    CONTACT_INBOX = os.getenv('CONTACT_INBOX') or os.getenv('MAIL_USERNAME')
    MAIL_SERVER = os.getenv('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.getenv('MAIL_PORT', '587'))
    MAIL_USE_TLS = True
    MAIL_USERNAME = os.getenv('MAIL_USERNAME')
    MAIL_PASSWORD = os.getenv('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = ('QuickStay', os.getenv('MAIL_DEFAULT_SENDER') or MAIL_USERNAME)

    SESSION_COOKIE_HTTPONLY = REMEMBER_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = REMEMBER_COOKIE_SAMESITE = 'Lax'
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)
    REMEMBER_COOKIE_DURATION = timedelta(days=7)
    SESSION_REFRESH_EACH_REQUEST = True
    SESSION_PROTECTION = 'basic'
    DEBUG = False


class DevelopmentConfig(Config):
    SECRET_KEY = Config.SECRET_KEY or os.urandom(32)


class ProductionConfig(Config):
    PRODUCTION = True
    SESSION_COOKIE_SECURE = REMEMBER_COOKIE_SECURE = True
    SESSION_COOKIE_NAME = '__Host-quickstay'
    REMEMBER_COOKIE_NAME = '__Host-quickstay-remember'
    PREFERRED_URL_SCHEME = 'https'
    TRUSTED_HOSTS = [h.strip() for h in os.getenv('TRUSTED_HOSTS', '').split(',') if h.strip()]
    TRUSTED_PROXY_HOPS = int(os.getenv('TRUSTED_PROXY_HOPS', '0'))


class TestingConfig(Config):
    TESTING = True
    MAIL_DEFAULT_SENDER = 'test@quickstay.test'
    CONTACT_INBOX = 'desk@quickstay.test'
    SECRET_KEY = 'testing-only'
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'


config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': ProductionConfig,
}
