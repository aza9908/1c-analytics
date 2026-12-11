"""API key protection for the FastAPI backend (no database needed)."""

import pytest
from fastapi.testclient import TestClient

from api import deps
from api.main import app
from api.settings import settings


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(settings, "api_key", "test-key")
    # No `with` block: the lifespan (DB pool) does not run, so auth is checked
    # before any handler touches the database.
    return TestClient(app, raise_server_exceptions=False)


PROTECTED = ["/data", "/available-range", "/available-months", "/etl-status", "/live/dashboard"]


@pytest.mark.parametrize("path", PROTECTED)
def test_protected_endpoints_need_key(client, path):
    assert client.get(path).status_code == 401
    assert client.get(path, headers={"X-API-Key": "wrong"}).status_code == 401


@pytest.mark.parametrize("path", PROTECTED)
def test_valid_key_passes_auth(client, path):
    # Past auth the handler fails on the missing DB pool or on validation,
    # which is fine: the point is that it is not 401.
    assert client.get(path, headers={"X-API-Key": "test-key"}).status_code != 401


def test_health_stays_open(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_open_api_allowed_in_development(monkeypatch):
    monkeypatch.setattr(settings, "api_key", "")
    monkeypatch.setattr(settings, "env", "development")
    deps.check_startup_config()  # no error


@pytest.mark.parametrize("env", ["production", "prod", "PRODUCTION"])
def test_production_refuses_to_start_without_key(monkeypatch, env):
    monkeypatch.setattr(settings, "api_key", "")
    monkeypatch.setattr(settings, "env", env)
    with pytest.raises(RuntimeError):
        deps.check_startup_config()


def test_production_starts_with_key(monkeypatch):
    monkeypatch.setattr(settings, "api_key", "k")
    monkeypatch.setattr(settings, "env", "production")
    deps.check_startup_config()
