import hmac

from flask import render_template
from werkzeug.exceptions import SecurityError
from .security import QuickStay, configure_security
from .config import config
from .extensions import db, migrate, login_manager, mail, csrf


def create_app(config_name='default'):
    """
    App Factory Function
    """

    # 1. Create Flask app
    app = QuickStay(__name__)

    # 2. Load config
    app.config.from_object(config[config_name])

    if not app.secret_key:
        raise RuntimeError("Set SECRET_KEY before starting QuickStay")

    # 3. Initialize extensions
    configure_security(app)
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    mail.init_app(app)
    csrf.init_app(app)

    # 4. Register blueprints
    _register_blueprints(app)

    # 5. Register error handlers
    _register_error_handlers(app)

    # 6. Setup login manager
    _setup_login_manager()

    # 7. Import models
    with app.app_context():
        from . import models

    @app.template_filter('date_pk')
    def date_pk(value):
        return value.strftime('%d %b %Y')

    @app.template_filter('localtime')
    def localtime(value):
        from datetime import timezone
        from zoneinfo import ZoneInfo
        zone = ZoneInfo(app.config['HOTEL_TIMEZONE'])
        return value.replace(tzinfo=timezone.utc).astimezone(zone).strftime('%d %b %Y, %I:%M %p %Z')

    @app.template_filter('money')
    def money(amount, currency='PKR'):
        return f'{currency} {amount:,.2f}'

    if config_name == 'development':
        from .demo import seed_rooms
        app.cli.add_command(seed_rooms)

    return app


def _register_blueprints(app):
    """Register all blueprints (controllers)"""
    from .controllers.main_controller import main
    from .controllers.auth_controller import auth
    from .controllers.recovery import recovery
    from .controllers.profile_controller import profile
    from .controllers.booking_controller import booking
    from .controllers.admin.dashboard_controller import admin_dashboard

    app.register_blueprint(main)
    app.register_blueprint(auth)
    app.register_blueprint(recovery)
    app.register_blueprint(profile)
    app.register_blueprint(booking)
    app.register_blueprint(admin_dashboard)


def _register_error_handlers(app):
    @app.errorhandler(SecurityError)
    def untrusted_host(error):
        # Host validation fails before Flask can construct a URL adapter.
        return 'Invalid request host.', 400, {'Content-Type': 'text/plain; charset=utf-8'}

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(409)
    @app.errorhandler(413)
    def request_error(error):
        return render_template('extra/request_error.html', error=error), error.code

    @app.errorhandler(404)
    def not_found(error):
        try:
            return render_template('extra/404.html'), 404
        except Exception:
            return "Page not found", 404

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        try:
            return render_template('extra/500.html'), 500
        except Exception:
            return "Internal server error", 500

def _setup_login_manager():
    """Configure Flask-Login user loader"""

    @login_manager.user_loader
    def load_user(user_id):
        from .models.user import User
        identifier, _, signature = user_id.partition('.')
        if not identifier.isdigit() or not signature:
            return None
        user = db.session.get(User, int(identifier))
        if user and user.is_active and hmac.compare_digest(user.get_id(), user_id):
            return user
        return None
