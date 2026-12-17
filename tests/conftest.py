"""Integration tests run against a separate PostgreSQL test database."""
import os

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app import config
from app.database import Base, get_db, get_session_factory
from app.main import app

load_dotenv(".env")
TEST_URL = make_url(os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg2://postgres:postgres@localhost:5432/customer_test_db",
))
API_KEY = "test-key"
SECRET = "test-secret"


@pytest.fixture(scope="session")
def engine():
    # The tables get dropped, so refuse anything that is not a test database
    if not TEST_URL.database.endswith("_test_db"):
        raise RuntimeError("TEST_DATABASE_URL must point to a database ending in _test_db")

    admin = create_engine(TEST_URL.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"),
                             {"n": TEST_URL.database})
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{TEST_URL.database}"'))
    admin.dispose()

    engine = create_engine(TEST_URL)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def session_factory(engine):
    yield sessionmaker(bind=engine)
    with engine.begin() as conn:    # every test starts with empty tables
        conn.execute(text("TRUNCATE customers, webhook_events RESTART IDENTITY"))


@pytest.fixture
def client(session_factory, monkeypatch):
    def override_db():
        with session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    monkeypatch.setattr(config, "API_KEY", API_KEY)
    monkeypatch.setattr(config, "WEBHOOK_SECRET", SECRET)
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def auth():
    return {"X-API-Key": API_KEY}


@pytest.fixture
def customer(client, auth):
    resp = client.post("/customers", headers=auth,
                       json={"name": "Asha", "email": "asha@example.com", "city": "Chennai"})
    return resp.json()
