import asyncio
from types import SimpleNamespace

import pytest

from app import linkedin


class FakeResponse:
    def __init__(self, status_code, payload=None, headers=None):
        self.status_code = status_code
        self.is_error = status_code >= 400
        self.payload = payload if payload is not None else {}
        self.headers = headers or {}

    def json(self):
        return self.payload


class FakeClient:
    def __init__(self, response):
        self.response = response
        self.calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def post(self, url, **kwargs):
        self.calls.append(("POST", url, kwargs))
        return self.response

    async def put(self, url, **kwargs):
        self.calls.append(("PUT", url, kwargs))
        return self.response


def configure_linkedin(monkeypatch):
    monkeypatch.setattr(
        linkedin,
        "get_settings",
        lambda: SimpleNamespace(
            linkedin_version="202611",
            http_timeout_seconds=10,
        ),
    )


def test_register_image_upload_uses_current_images_api(monkeypatch):
    configure_linkedin(monkeypatch)

    response = FakeResponse(
        200,
        {
            "value": {
                "uploadUrl": (
                    "https://www.linkedin.com/dms-uploads/test/upload/0"
                ),
                "image": "urn:li:image:test123",
            }
        },
    )

    client = FakeClient(response)
    monkeypatch.setattr(
        linkedin.httpx,
        "AsyncClient",
        lambda **kwargs: client,
    )

    result = asyncio.run(
        linkedin.register_image_upload("test-token", "member-123")
    )

    assert result["media_urn"] == "urn:li:image:test123"
    assert result["upload_url"].startswith("https://www.linkedin.com/")

    method, url, kwargs = client.calls[0]

    assert method == "POST"
    assert url == linkedin.IMAGES_INITIALIZE_URL
    assert kwargs["json"] == {
        "initializeUploadRequest": {
            "owner": "urn:li:person:member-123"
        }
    }
    assert kwargs["headers"]["Authorization"] == "Bearer test-token"
    assert kwargs["headers"]["Linkedin-Version"] == "202611"
    assert kwargs["headers"]["X-Restli-Protocol-Version"] == "2.0.0"


def test_register_image_upload_rejects_invalid_response(monkeypatch):
    configure_linkedin(monkeypatch)

    response = FakeResponse(
        200,
        {"value": {"uploadUrl": "https://www.linkedin.com/upload/123"}},
    )

    client = FakeClient(response)
    monkeypatch.setattr(
        linkedin.httpx,
        "AsyncClient",
        lambda **kwargs: client,
    )

    with pytest.raises(linkedin.LinkedInError):
        asyncio.run(
            linkedin.register_image_upload("test-token", "member-123")
        )


def test_upload_image_binary_sends_raw_image_bytes(monkeypatch):
    configure_linkedin(monkeypatch)

    response = FakeResponse(201)
    client = FakeClient(response)

    monkeypatch.setattr(
        linkedin.httpx,
        "AsyncClient",
        lambda **kwargs: client,
    )

    image_bytes = b"fake-jpeg-image-data"
    upload_url = "https://www.linkedin.com/dms-uploads/test/upload/0"

    asyncio.run(
        linkedin.upload_image_binary(
            upload_url,
            "test-token",
            image_bytes,
            "image/jpeg",
        )
    )

    method, url, kwargs = client.calls[0]

    assert method == "PUT"
    assert url == upload_url
    assert kwargs["content"] == image_bytes
    assert kwargs["headers"]["Authorization"] == "Bearer test-token"
    assert kwargs["headers"]["Content-Type"] == "image/jpeg"


def test_upload_image_binary_reports_provider_rejection(monkeypatch):
    configure_linkedin(monkeypatch)

    response = FakeResponse(
        403,
        {"message": "Upload permission denied"},
    )

    client = FakeClient(response)

    monkeypatch.setattr(
        linkedin.httpx,
        "AsyncClient",
        lambda **kwargs: client,
    )

    with pytest.raises(linkedin.LinkedInError) as captured:
        asyncio.run(
            linkedin.upload_image_binary(
                "https://www.linkedin.com/dms-uploads/test/upload/0",
                "test-token",
                b"fake-image",
                "image/jpeg",
            )
        )

    assert captured.value.status_code == 403
    assert "Upload permission denied" in str(captured.value)


def test_publish_post_attaches_image_urn(monkeypatch):
    configure_linkedin(monkeypatch)

    response = FakeResponse(
        201,
        headers={"x-restli-id": "urn:li:share:test123"},
    )

    client = FakeClient(response)

    monkeypatch.setattr(
        linkedin.httpx,
        "AsyncClient",
        lambda **kwargs: client,
    )

    result = asyncio.run(
        linkedin.publish_post(
            "test-token",
            "member-123",
            "Test image post",
            "urn:li:image:test123",
        )
    )

    assert result.post_id == "urn:li:share:test123"

    method, url, kwargs = client.calls[0]

    assert method == "POST"
    assert url == linkedin.POSTS_URL
    assert kwargs["json"]["content"]["media"]["id"] == (
        "urn:li:image:test123"
    )


def test_publish_post_rejects_legacy_asset_urn():
    with pytest.raises(linkedin.LinkedInError):
        asyncio.run(
            linkedin.publish_post(
                "test-token",
                "member-123",
                "Test image post",
                "urn:li:digitalmediaAsset:legacy123",
            )
        )