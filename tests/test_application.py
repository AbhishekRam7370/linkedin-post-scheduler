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
    monkeypatch.setattr("app.routers.api.current_member", lambda request: "test-member-123")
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
    monkeypatch.setattr("app.routers.api.current_member", lambda request: "test-member-123")
    past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    response = client.post("/api/posts", json={"text": "Too late", "scheduled_at": past})
    assert response.status_code == 422

def test_blank_post_content_is_rejected(client, monkeypatch):
    monkeypatch.setattr("app.routers.api.current_member", lambda request: "test-member-123")
    scheduled_at = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    response = client.post("/api/posts", json={"text": "   ", "scheduled_at": scheduled_at})
    assert response.status_code == 422


def test_linkedin_client_accepts_created_post(monkeypatch):
    import asyncio
    from app.linkedin import publish_post

    class Response:
        status_code = 201
        headers = {"x-restli-id": "urn:li:share:123"}
        is_error = False

    class Client:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def post(self, *args, **kwargs):
            return Response()

    monkeypatch.setattr("app.linkedin.httpx.AsyncClient", lambda **kwargs: Client())
    result = asyncio.run(publish_post("token", "member-123", "Hello LinkedIn"))
    assert result.post_id == "urn:li:share:123"
    assert result.status_code == 201


def test_linkedin_rate_limit_is_retryable(monkeypatch):
    import asyncio
    from app.linkedin import LinkedInError, publish_post

    class Response:
        status_code = 429
        headers = {}
        is_error = True

    class Client:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def post(self, *args, **kwargs):
            return Response()

    monkeypatch.setattr("app.linkedin.httpx.AsyncClient", lambda **kwargs: Client())
    with pytest.raises(LinkedInError) as captured:
        asyncio.run(publish_post("token", "member-123", "Hello LinkedIn"))
    assert captured.value.retryable is True
    assert captured.value.status_code == 429


def _seed_due_post():
    from datetime import datetime, timedelta, timezone
    from app.security import encrypt_token
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    with SessionLocal() as db:
        db.add(LinkedInCredential(member_sub="worker-member", encrypted_access_token=encrypt_token("worker-token")))
        post = ScheduledPost(member_sub="worker-member", text="Worker test post", scheduled_at=now - timedelta(minutes=1), status="scheduled")
        db.add(post)
        db.commit()
        db.refresh(post)
        return post.id


def test_worker_publishes_due_post_and_records_attempt(monkeypatch, client):
    import asyncio
    from app.linkedin import PublishResult
    from app.scheduler import process_due_posts

    post_id = _seed_due_post()

    async def fake_publish(token, member_sub, text):
        assert token == "worker-token"
        assert member_sub == "worker-member"
        assert text == "Worker test post"
        return PublishResult(post_id="urn:li:share:worker-1", status_code=201)

    monkeypatch.setattr("app.scheduler.publish_post", fake_publish)
    process_due_posts()

    with SessionLocal() as db:
        post = db.get(ScheduledPost, post_id)
        attempts = list(db.query(PublishAttempt).filter_by(post_id=post_id))
        assert post.status == "published"
        assert post.provider_post_id == "urn:li:share:worker-1"
        assert post.attempts == 1
        assert len(attempts) == 1
        assert attempts[0].outcome == "published"


def test_worker_requeues_rate_limited_post_with_backoff(monkeypatch, client):
    from app.linkedin import LinkedInError
    from app.scheduler import process_due_posts

    post_id = _seed_due_post()

    async def fake_publish(token, member_sub, text):
        raise LinkedInError("Rate limited", retryable=True, status_code=429)

    monkeypatch.setattr("app.scheduler.publish_post", fake_publish)
    process_due_posts()

    with SessionLocal() as db:
        post = db.get(ScheduledPost, post_id)
        attempt = db.query(PublishAttempt).filter_by(post_id=post_id).one()
        assert post.status == "scheduled"
        assert post.attempts == 1
        assert post.next_attempt_at is not None
        assert attempt.outcome == "retryable_failure"
        assert attempt.http_status == 429


def test_worker_holds_ambiguous_outcome_without_retry(monkeypatch, client):
    from app.linkedin import LinkedInError
    from app.scheduler import process_due_posts

    post_id = _seed_due_post()

    async def fake_publish(token, member_sub, text):
        raise LinkedInError("Publish outcome is uncertain; reconcile manually")

    monkeypatch.setattr("app.scheduler.publish_post", fake_publish)
    process_due_posts()

    with SessionLocal() as db:
        post = db.get(ScheduledPost, post_id)
        assert post.status == "processing"
        assert post.attempts == 1
        assert post.next_attempt_at is None


def test_concurrent_workers_do_not_publish_the_same_record(monkeypatch, client):
    from concurrent.futures import ThreadPoolExecutor
    import threading
    from app.linkedin import PublishResult
    from app.scheduler import process_due_posts

    post_id = _seed_due_post()
    calls = []
    lock = threading.Lock()

    async def fake_publish(token, member_sub, text):
        with lock:
            calls.append(post_id)
        return PublishResult(post_id="urn:li:share:worker-concurrent", status_code=201)

    monkeypatch.setattr("app.scheduler.publish_post", fake_publish)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(process_due_posts) for _ in range(2)]
        for future in futures:
            future.result(timeout=10)

    assert calls == [post_id]
    with SessionLocal() as db:
        post = db.get(ScheduledPost, post_id)
        assert post.status == "published"
        assert post.attempts == 1


def test_oauth_state_is_server_side_single_use():
    from app.security import consume_oauth_state, store_oauth_state

    store_oauth_state("test-oauth-state", "test-browser-nonce")
    assert consume_oauth_state("test-oauth-state", "wrong-browser") is False
    assert consume_oauth_state("test-oauth-state", "test-browser-nonce") is True
    assert consume_oauth_state("test-oauth-state", "test-browser-nonce") is False


def test_oauth_state_cannot_be_consumed_twice_concurrently():
    from concurrent.futures import ThreadPoolExecutor
    from app.security import consume_oauth_state, store_oauth_state

    store_oauth_state("concurrent-oauth-state", "concurrent-browser")
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(
            lambda _: consume_oauth_state("concurrent-oauth-state", "concurrent-browser"),
            range(2),
        ))
    assert sorted(results) == [False, True]
