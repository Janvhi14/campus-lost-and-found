from datetime import date

import pytest
from werkzeug.security import generate_password_hash

import config
from app import create_app, db
from app.models import User, Item


@pytest.fixture
def app(tmp_path):
    config.Config.SQLALCHEMY_DATABASE_URI = f"sqlite:///{tmp_path / 'test.db'}"
    config.Config.UPLOAD_FOLDER = str(tmp_path / "uploads")
    config.Config.SECRET_KEY = "test-secret"
    config.Config.TESTING = True
    app = create_app()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def make_user(app):
    def _make(name, email, role="student"):
        with app.app_context():
            user = User(name=name, email=email, role=role,
                        password_hash=generate_password_hash("secret123"))
            db.session.add(user)
            db.session.commit()
            return user.id
    return _make


@pytest.fixture
def make_item(app):
    def _make(user_id, kind="found", title="Pink bottle",
              category="Bottle", status="open"):
        with app.app_context():
            item = Item(kind=kind, title=title, description="pink steel bottle",
                        category=category, location="Library",
                        date=date.today(), user_id=user_id, status=status)
            db.session.add(item)
            db.session.commit()
            return item.id
    return _make


@pytest.fixture
def login_as():
    def _login(client, user_id):
        with client.session_transaction() as sess:
            sess["_user_id"] = str(user_id)
            sess["_fresh"] = True
    return _login