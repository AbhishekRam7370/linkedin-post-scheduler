from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import httpx
from app.config import get_settings

AUTH_URL = "https://www.linkedin.com/oauth/v2/authorization"
TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"
USERINFO_URL = "https://api.linkedin.com/v2/userinfo"
POSTS_URL = "https://api.linkedin.com/rest/posts"


@dataclass
class PublishResult:
    post_id: str
    status_code: int


class LinkedInError(Exception):
    def __init__(self, message: str, retryable: bool = False, status_code: int | None = None):
        super().__init__(message)
        self.retryable = retryable
        self.status_code = status_code


def authorization_url(state: str) -> str:
    s = get_settings()
    if not s.oauth_ready:
        raise RuntimeError("LinkedIn OAuth client credentials are not configured")
    params = {
        "response_type": "code",
        "client_id": s.linkedin_client_id,
        "redirect_uri": s.linkedin_redirect_uri,
        "state": state,
        "scope": s.linkedin_scopes,
    }
    return str(httpx.URL(AUTH_URL).copy_merge_params(params))


async def exchange_code(code: str) -> dict:
    s = get_settings()
    async with httpx.AsyncClient(timeout=s.http_timeout_seconds) as client:
        response = await client.post(TOKEN_URL, data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": s.linkedin_redirect_uri,
            "client_id": s.linkedin_client_id,
            "client_secret": s.linkedin_client_secret,
        }, headers={"Content-Type": "application/x-www-form-urlencoded"})
    if response.is_error:
        raise LinkedInError("LinkedIn token exchange failed", status_code=response.status_code)
    data = response.json()
    if not data.get("access_token"):
        raise LinkedInError("LinkedIn token response did not contain an access token")
    return data


async def fetch_member(token: str) -> dict:
    s = get_settings()
    async with httpx.AsyncClient(timeout=s.http_timeout_seconds) as client:
        response = await client.get(USERINFO_URL, headers={"Authorization": f"Bearer {token}"})
    if response.is_error:
        raise LinkedInError("Could not retrieve the authenticated LinkedIn member", status_code=response.status_code)
    data = response.json()
    if not data.get("sub"):
        raise LinkedInError("LinkedIn userinfo response did not contain a member subject")
    return data


async def publish_post(token: str, member_sub: str, text: str) -> PublishResult:
    s = get_settings()
    if not s.linkedin_version:
        raise RuntimeError("LINKEDIN_VERSION must be set to a currently supported YYYYMM version")
    payload = {
        "author": f"urn:li:person:{member_sub}",
        "commentary": text,
        "visibility": "PUBLIC",
        "distribution": {
            "feedDistribution": "MAIN_FEED",
            "targetEntities": [],
            "thirdPartyDistributionChannels": [],
        },
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    try:
        async with httpx.AsyncClient(timeout=s.http_timeout_seconds) as client:
            response = await client.post(POSTS_URL, json=payload, headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "Linkedin-Version": s.linkedin_version,
                "X-Restli-Protocol-Version": "2.0.0",
            })
    except (httpx.TimeoutException, httpx.NetworkError) as exc:
        # The request may have reached LinkedIn. Retrying could publish a duplicate.
        raise LinkedInError("Publish outcome is uncertain after a network failure; manual reconciliation is required") from exc

    if response.status_code == 201:
        post_id = response.headers.get("x-restli-id")
        if not post_id:
            raise LinkedInError("LinkedIn accepted the request but returned no post identifier; outcome requires reconciliation")
        return PublishResult(post_id=post_id, status_code=response.status_code)
    if response.status_code == 429 or response.status_code >= 500:
        raise LinkedInError(f"LinkedIn returned a temporary HTTP {response.status_code} response", retryable=True, status_code=response.status_code)
    raise LinkedInError(f"LinkedIn rejected the post with HTTP {response.status_code}", status_code=response.status_code)

async def register_image_upload(token: str, member_sub: str) -> dict:
    # TODO: Implement LinkedIn upload registration
    # POST https://api.linkedin.com/v2/assets?action=registerUpload
    # Return {"upload_url": "...", "media_urn": "..."}
    raise NotImplementedError("Image upload registration not implemented")

async def upload_image_binary(upload_url: str, token: str, file_bytes: bytes, content_type: str) -> None:
    # TODO: Implement binary upload to LinkedIn
    # PUT {upload_url} with file_bytes
    raise NotImplementedError("Image binary upload not implemented")
