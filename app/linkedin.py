from dataclasses import dataclass

import httpx

from app.config import get_settings


AUTH_URL = "https://www.linkedin.com/oauth/v2/authorization"
TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"
USERINFO_URL = "https://api.linkedin.com/v2/userinfo"
POSTS_URL = "https://api.linkedin.com/rest/posts"
IMAGES_INITIALIZE_URL = "https://api.linkedin.com/rest/images?action=initializeUpload"


@dataclass
class PublishResult:
    post_id: str
    status_code: int


class LinkedInError(Exception):
    def __init__(
        self,
        message: str,
        retryable: bool = False,
        status_code: int | None = None,
        outcome_uncertain: bool = False,
    ):
        super().__init__(message)
        self.retryable = retryable
        self.status_code = status_code
        self.outcome_uncertain = outcome_uncertain


def _provider_error_detail(response: httpx.Response) -> str:
    """Extract a limited, safe error description from a LinkedIn response."""
    json_reader = getattr(response, "json", None)

    # Some mocked responses used in tests do not implement json().
    if not callable(json_reader):
        return ""

    try:
        data = json_reader()
    except (ValueError, TypeError, AttributeError):
        return ""

    if not isinstance(data, dict):
        return ""

    message = (
        data.get("message")
        or data.get("error_description")
        or data.get("error")
    )

    if isinstance(message, (dict, list)):
        message = str(message)

    if not isinstance(message, str):
        message = ""

    service_code = data.get("serviceErrorCode")
    error_code = data.get("code")

    details = message.strip()

    if service_code is not None:
        details = f"{details} (service code: {service_code})".strip()

    if error_code is not None:
        details = f"{details} (code: {error_code})".strip()

    return details[:500]


def _linkedin_upload_url_is_valid(upload_url: str) -> bool:
    """Only allow HTTPS upload URLs hosted on LinkedIn domains."""
    try:
        parsed_url = httpx.URL(upload_url)
    except (TypeError, ValueError):
        return False

    hostname = (parsed_url.host or "").lower().rstrip(".")

    valid_host = (
        hostname == "linkedin.com"
        or hostname.endswith(".linkedin.com")
    )

    return parsed_url.scheme == "https" and valid_host


def authorization_url(state: str) -> str:
    s = get_settings()

    if not s.oauth_ready:
        raise RuntimeError(
            "LinkedIn OAuth client credentials are not configured"
        )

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

    async with httpx.AsyncClient(
        timeout=s.http_timeout_seconds
    ) as client:
        response = await client.post(
            TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": s.linkedin_redirect_uri,
                "client_id": s.linkedin_client_id,
                "client_secret": s.linkedin_client_secret,
            },
            headers={
                "Content-Type": "application/x-www-form-urlencoded"
            },
        )

    if response.is_error:
        raise LinkedInError(
            "LinkedIn token exchange failed",
            status_code=response.status_code,
        )

    data = response.json()

    if not data.get("access_token"):
        raise LinkedInError(
            "LinkedIn token response did not contain an access token"
        )

    return data


async def fetch_member(token: str) -> dict:
    s = get_settings()

    async with httpx.AsyncClient(
        timeout=s.http_timeout_seconds
    ) as client:
        response = await client.get(
            USERINFO_URL,
            headers={
                "Authorization": f"Bearer {token}"
            },
        )

    if response.is_error:
        raise LinkedInError(
            "Could not retrieve the authenticated LinkedIn member",
            status_code=response.status_code,
        )

    data = response.json()

    if not data.get("sub"):
        raise LinkedInError(
            "LinkedIn userinfo response did not contain a member subject"
        )

    return data


async def publish_post(
    token: str,
    member_sub: str,
    text: str,
    media_urn: str | None = None,
) -> PublishResult:
    s = get_settings()

    if not s.linkedin_version:
        raise RuntimeError(
            "LINKEDIN_VERSION must be set to a currently supported YYYYMM version"
        )

    if media_urn and not media_urn.startswith("urn:li:image:"):
        raise LinkedInError(
            "Invalid LinkedIn image URN. Upload the image again using the Images API."
        )

    payload: dict[str, object] = {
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

    if media_urn:
        payload["content"] = {
            "media": {
                "id": media_urn
            }
        }

    try:
        async with httpx.AsyncClient(
            timeout=s.http_timeout_seconds
        ) as client:
            response = await client.post(
                POSTS_URL,
                json=payload,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                    "Linkedin-Version": s.linkedin_version,
                    "X-Restli-Protocol-Version": "2.0.0",
                },
            )

    except httpx.RequestError as exc:
        raise LinkedInError(
            "Publish outcome is uncertain after a network failure; "
            "manual reconciliation is required",
            outcome_uncertain=True,
        ) from exc

    if response.status_code == 201:
        post_id = response.headers.get("x-restli-id")

        if not post_id:
            raise LinkedInError(
                "LinkedIn accepted the request but returned no post "
                "identifier; outcome requires reconciliation",
                outcome_uncertain=True,
            )

        return PublishResult(
            post_id=post_id,
            status_code=response.status_code,
        )

    if response.status_code == 429:
        detail = _provider_error_detail(response)

        message = (
            f"LinkedIn returned a rate-limit HTTP {response.status_code} response"
        )

        if detail:
            message = f"{message}: {detail}"

        raise LinkedInError(
            message,
            retryable=True,
            status_code=response.status_code,
        )

    if response.status_code == 408 or response.status_code >= 500:
        detail = _provider_error_detail(response)

        message = (
            f"LinkedIn returned HTTP {response.status_code}; "
            "the publishing outcome may be uncertain and requires reconciliation"
        )

        if detail:
            message = f"{message}: {detail}"

        raise LinkedInError(
            message,
            status_code=response.status_code,
            outcome_uncertain=True,
        )

    detail = _provider_error_detail(response)

    message = (
        f"LinkedIn rejected the post with HTTP {response.status_code}"
    )

    if detail:
        message = f"{message}: {detail}"

    raise LinkedInError(
        message,
        status_code=response.status_code,
    )


async def register_image_upload(
    token: str,
    member_sub: str,
) -> dict:
    """Initialize an image upload using LinkedIn's current Images API."""
    s = get_settings()

    if not s.linkedin_version:
        raise RuntimeError(
            "LINKEDIN_VERSION must be set to a currently supported YYYYMM version"
        )

    if not token or not member_sub:
        raise LinkedInError(
            "LinkedIn access token or member identifier is missing"
        )

    payload = {
        "initializeUploadRequest": {
            "owner": f"urn:li:person:{member_sub}"
        }
    }

    try:
        async with httpx.AsyncClient(
            timeout=s.http_timeout_seconds
        ) as client:
            response = await client.post(
                IMAGES_INITIALIZE_URL,
                json=payload,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Linkedin-Version": s.linkedin_version,
                    "X-Restli-Protocol-Version": "2.0.0",
                    "Content-Type": "application/json",
                },
            )

    except httpx.RequestError as exc:
        raise LinkedInError(
            "LinkedIn image upload registration failed because of a network error"
        ) from exc

    if response.is_error:
        detail = _provider_error_detail(response)

        message = (
            "LinkedIn rejected image upload registration: "
            f"HTTP {response.status_code}"
        )

        if detail:
            message = f"{message}: {detail}"

        raise LinkedInError(
            message,
            status_code=response.status_code,
        )

    try:
        data = response.json()
    except ValueError as exc:
        raise LinkedInError(
            "LinkedIn returned an invalid image upload registration response"
        ) from exc

    if not isinstance(data, dict):
        raise LinkedInError(
            "LinkedIn image upload registration returned an unexpected response"
        )

    value = data.get("value")

    if not isinstance(value, dict):
        raise LinkedInError(
            "LinkedIn image upload response did not contain the expected value object"
        )

    upload_url = value.get("uploadUrl")
    media_urn = value.get("image")

    if not isinstance(upload_url, str) or not upload_url:
        raise LinkedInError(
            "LinkedIn image upload response did not contain uploadUrl"
        )

    if not isinstance(media_urn, str) or not media_urn.startswith(
        "urn:li:image:"
    ):
        raise LinkedInError(
            "LinkedIn image upload response did not contain a valid image URN"
        )

    if not _linkedin_upload_url_is_valid(upload_url):
        raise LinkedInError(
            "LinkedIn returned an invalid or unexpected image upload URL"
        )

    return {
        "upload_url": upload_url,
        "media_urn": media_urn,
    }


async def upload_image_binary(
    upload_url: str,
    token: str,
    file_bytes: bytes,
    content_type: str,
) -> None:
    """Upload image bytes to the URL returned by LinkedIn."""
    s = get_settings()

    if not token:
        raise LinkedInError(
            "LinkedIn access token is missing for image upload"
        )

    if not file_bytes:
        raise LinkedInError(
            "Cannot upload an empty image file"
        )

    if content_type not in {
        "image/jpeg",
        "image/png",
        "image/gif",
    }:
        raise LinkedInError(
            "Unsupported image content type"
        )

    if not _linkedin_upload_url_is_valid(upload_url):
        raise LinkedInError(
            "Invalid or unexpected LinkedIn image upload URL"
        )

    try:
        async with httpx.AsyncClient(
            timeout=s.http_timeout_seconds
        ) as client:
            response = await client.put(
                upload_url,
                content=file_bytes,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": content_type,
                },
            )

    except httpx.RequestError as exc:
        raise LinkedInError(
            "Image upload outcome is uncertain after a network failure. "
            "Initialize a new upload before trying again."
        ) from exc

    if response.status_code not in (200, 201, 204):
        detail = _provider_error_detail(response)

        message = (
            "LinkedIn rejected image binary upload: "
            f"HTTP {response.status_code}"
        )

        if detail:
            message = f"{message}: {detail}"

        raise LinkedInError(
            message,
            status_code=response.status_code,
        )