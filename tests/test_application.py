from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import delete
from app.main import app
from app.database import Base, SessionLocal, engine
from app.models import LinkedInCredential, PublishAttempt, ScheduledPost
from app.security import decrypt_token, encrypt_token


@pytest.fixture()
def client(monkeypatch):
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        db.execute(delete(PublishAttempt))
        db.execute(delete(ScheduledPost))
        db.execute(delete(LinkedInCredential))
        db.commit()
    with TestClient(app) as test_client:
        yield test_client


def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_post_endpoints_require_linkedin_session(client):
    response = client.get("/api/posts")
    assert response.status_code == 401


def test_invalid_oauth_state_is_rejected(client):
    response = client.get("/oauth/callback", params={"code": "not-a-real-code", "state": "forged"})
    assert response.status_code == 400


def test_token_encryption_round_trip():
    token = "sample-access-token-that-must-not-be-stored-in-plain-text"
    ciphertext = encrypt_token(token)
    assert ciphertext != token
    assert decrypt_token(ciphertext) == token


def test_authenticated_member_can_schedule_and_cancel_post(client, monkeypatch):
    monkeypatch.setattr("app.main.current_member", lambda request: "test-member-123")
    scheduled_at = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    created = client.post("/api/posts", json={"text": "A scheduled test post", "scheduled_at": scheduled_at})
    assert created.status_code == 201
    post_id = created.json()["id"]
    assert created.json()["status"] == "scheduled"

    listed = client.get("/api/posts")
    assert listed.status_code == 200
    assert any(item["id"] == post_id for item in listed.json())

    cancelled = client.post(f"/api/posts/{post_id}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"


def test_past_schedule_is_rejected(client, monkeypatch):
    monkeypatch.setattr("app.main.current_member", lambda request: "test-member-123")
    past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    response = client.post("/api/posts", json={"text": "Too late", "scheduled_at": past})
    assert response.status_code == 422
