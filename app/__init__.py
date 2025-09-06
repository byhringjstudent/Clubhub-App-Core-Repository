# app/__init__.py
from flask import Flask
from .config import Config
from .extensions import db

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # 1) Init extensions
    db.init_app(app)

    # 2) Register blueprints AFTER extensions are initialized
    from .routes import bp as routes_bp
    app.register_blueprint(routes_bp)

    # 3) Import models and create tables (dev convenience)
    with app.app_context():
        from . import models  # ensures models bind to the shared db instance
        db.create_all()

    return app
