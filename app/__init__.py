from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, current_user

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Please log in to continue."


def create_app():
    app = Flask(__name__)
    app.config.from_object("config.Config")

    db.init_app(app)
    login_manager.init_app(app)

    from app.routes import main, auth, items, admin, notifications
    app.register_blueprint(main.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(items.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(notifications.bp)

    @app.context_processor
    def inject_unread():
        """Makes the unread notification count available in every template."""
        if current_user.is_authenticated:
            from app.models import Notification
            count = Notification.query.filter_by(
                user_id=current_user.id, is_read=False).count()
            return {"unread_count": count}
        return {"unread_count": 0}

    with app.app_context():
        from app import models
        db.create_all()

    return app