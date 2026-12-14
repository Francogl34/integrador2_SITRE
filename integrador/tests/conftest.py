import pytest
from app import create_app
from app.extensions import db
from app.models.user import User
from app.models.config_threshold import ConfigThreshold
from scripts.seed_database import DEFAULT_THRESHOLDS, DEFAULT_USERS, seed_resources

@pytest.fixture(scope="session")
def app():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()

@pytest.fixture(autouse=True)
def clean_db(app):
    with app.app_context():
        db.session.remove()
        db.drop_all()
        db.create_all()
        for item in DEFAULT_THRESHOLDS:
            db.session.add(ConfigThreshold(**item))
        for username, password, full_name, role in DEFAULT_USERS:
            u = User(username=username, full_name=full_name, role=role, is_active=True)
            u.set_password(password)
            db.session.add(u)
        db.session.commit()
        seed_resources()
        yield
        db.session.remove()

@pytest.fixture
def client(app):
    return app.test_client()

@pytest.fixture
def runner(app):
    return app.test_cli_runner()

def login_client(client, username, password):
    return client.post(
        "/auth/login",
        json={"username": username, "password": password}
    )
