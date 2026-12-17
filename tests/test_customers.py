import pytest
from sqlalchemy.exc import OperationalError

from app import config
from app.database import get_db
from app.main import app

NEW = {"name": "Ravi", "email": "ravi@example.com"}


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_health_database_down(client):
    class BrokenSession:
        def execute(self, *args):
            raise OperationalError("SELECT 1", {}, Exception("down"))

    app.dependency_overrides[get_db] = lambda: BrokenSession()
    assert client.get("/health").status_code == 503


def test_create(client, auth):
    resp = client.post("/customers", json=NEW, headers=auth)
    assert resp.status_code == 201
    assert resp.json()["email"] == NEW["email"]


def test_list_and_pagination(client, auth):
    for i in range(12):
        client.post("/customers", headers=auth,
                    json={"name": f"User {i}", "email": f"u{i}@example.com"})
    body = client.get("/customers?page=2&per_page=10", headers=auth).json()
    assert (len(body["items"]), body["total"]) == (2, 12)


def test_search(client, auth, customer):
    assert client.get("/customers?name=ash", headers=auth).json()["total"] == 1
    assert client.get("/customers?name=%25", headers=auth).json()["total"] == 0


def test_get_update_delete(client, auth, customer):
    url = f"/customers/{customer['id']}"
    assert client.get(url, headers=auth).status_code == 200
    updated = client.put(url, headers=auth, json={**NEW, "city": "Madurai"})
    assert updated.status_code == 200
    assert updated.json()["city"] == "Madurai"
    assert client.delete(url, headers=auth).status_code == 204
    assert client.get(url, headers=auth).status_code == 404


ENDPOINTS = [("GET", "/customers"), ("POST", "/customers"), ("GET", "/customers/1"),
             ("PUT", "/customers/1"), ("DELETE", "/customers/1")]


@pytest.mark.parametrize("method,url", ENDPOINTS)
@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "wrong"}])
def test_401(client, method, url, headers):
    assert client.request(method, url, json=NEW, headers=headers).status_code == 401


def test_api_key_not_configured(client, auth, monkeypatch):
    monkeypatch.setattr(config, "API_KEY", "")
    assert client.get("/customers", headers=auth).status_code == 500


@pytest.mark.parametrize("method", ["GET", "PUT", "DELETE"])
def test_404(client, auth, method):
    resp = client.request(method, "/customers/999", json=NEW, headers=auth)
    assert resp.status_code == 404


def test_409_on_create(client, auth, customer):
    resp = client.post("/customers", headers=auth, json={**NEW, "email": "ASHA@example.com"})
    assert resp.status_code == 409


def test_409_on_update(client, auth, customer):
    other = client.post("/customers", json=NEW, headers=auth).json()
    resp = client.put(f"/customers/{other['id']}", headers=auth,
                      json={**NEW, "email": customer["email"]})
    assert resp.status_code == 409


@pytest.mark.parametrize("method,url,body", [
    ("POST", "/customers", {"name": "A", "email": "not-an-email"}),
    ("POST", "/customers", {"email": "a@example.com"}),
    ("PUT", "/customers/1", {"name": "", "email": "a@example.com"}),
    ("GET", "/customers?page=0", None),
    ("GET", "/customers?per_page=101", None),
    ("GET", "/customers/abc", None),
    ("DELETE", "/customers/0", None),
])
def test_422(client, auth, method, url, body):
    assert client.request(method, url, json=body, headers=auth).status_code == 422
