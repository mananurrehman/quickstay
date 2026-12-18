"""Entrypoint for the isolated Docker Compose preview only."""
from app import create_app
from app.config import DevelopmentConfig, config
from app.demo import seed_rooms


class LocalConfig(DevelopmentConfig):
    DEBUG = False
    TEMPLATES_AUTO_RELOAD = True
    CONTACT_INBOX = 'desk@quickstay.test'
    MAIL_SERVER = 'mail'
    MAIL_PORT = 1025
    MAIL_USE_TLS = False
    MAIL_USERNAME = MAIL_PASSWORD = None
    MAIL_DEFAULT_SENDER = ('QuickStay', 'preview@quickstay.test')


config['local'] = LocalConfig
app = create_app('local')
app.cli.add_command(seed_rooms)
