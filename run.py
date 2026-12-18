"""WSGI entrypoint. Development must be explicitly selected."""
import os

from app import create_app

config_name = os.getenv('FLASK_ENV', 'production')
if config_name not in ('production', 'development', 'testing'):
    raise RuntimeError('Unknown FLASK_ENV')
app = create_app(config_name)

if __name__ == '__main__':
    if config_name != 'development':
        raise SystemExit('Use gunicorn run:app in production, or set FLASK_ENV=development locally.')
    app.run(host='127.0.0.1', port=5000, debug=False)
