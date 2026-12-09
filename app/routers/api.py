import logging
from datetime import datetime, timezone

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Request,
    UploadFile,
)
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.linkedin import (
    LinkedInError,
    register_image_upload,
    upload_image_binary,
)
from app.models import LinkedInCredential, ScheduledPost, UploadedImage
from app.security import decrypt_token


logger = logging.getLogger(__name__)

router = APIRouter()

MAX_IMAGE_BYTES = 5 * 1024 * 1024


def detect_image_content_type(content: bytes) -> str | None:
    """Identify supported image formats using their file signatures."""

    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"

    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"

    if content.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"

    return None


class PostCreate(BaseModel):
    text: str = Field(min_length=1, max_length=3000)
    scheduled_at: datetime
    media_urn: str | None = Field(default=None, max_length=300)

    @field_validator("text")
    @classmethod
    def text_must_contain_visible_content(cls, value: str) -> str:
        cleaned = value.strip()

        if not cleaned:
            raise ValueError("Post content cannot be blank")

        return cleaned

    @field_validator("media_urn")
    @classmethod
    def validate_media_urn(cls, value: str | None) -> str | None:
        if value is None:
            return None

        cleaned = value.strip()

        if not cleaned.startswith("urn:li:image:"):
            raise ValueError("A valid LinkedIn image URN is required")

        if len(cleaned) <= len("urn:li:image:"):
            raise ValueError("LinkedIn image URN is incomplete")

        return cleaned


def current_member(request: Request) -> str:
    member = request.session.get("member_sub")

    if not member:
        raise HTTPException(
            status_code=401,
            detail="Connect your LinkedIn account first",
        )

    return member


@router.post("/posts", status_code=201)
def create_post(
    payload: PostCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    member = current_member(request)

    if payload.media_urn:
        owned_image = db.scalar(
            select(UploadedImage.id).where(
                UploadedImage.media_urn == payload.media_urn,
                UploadedImage.member_sub == member,
            )
        )

        if owned_image is None:
            raise HTTPException(
                status_code=403,
                detail="The selected image is not registered to your LinkedIn account.",
            )

    scheduled_at = payload.scheduled_at

    if scheduled_at.tzinfo is None:
        scheduled_at = scheduled_at.replace(tzinfo=timezone.utc)

    scheduled_at = scheduled_at.astimezone(timezone.utc).replace(
        tzinfo=None
    )

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    if scheduled_at <= now:
        raise HTTPException(
            status_code=422,
            detail="Scheduled time must be in the future",
        )

    post = ScheduledPost(
        member_sub=member,
        text=payload.text.strip(),
        scheduled_at=scheduled_at,
        status="scheduled",
        media_urn=payload.media_urn,
    )

    db.add(post)
    db.commit()
    db.refresh(post)

    return {
        "id": post.id,
        "status": post.status,
        "scheduled_at": post.scheduled_at.isoformat(),
    }


@router.get("/posts")
def list_posts(
    request: Request,
    db: Session = Depends(get_db),
):
    member = current_member(request)

    posts = db.scalars(
        select(ScheduledPost)
        .where(ScheduledPost.member_sub == member)
        .order_by(ScheduledPost.scheduled_at.desc())
        .limit(100)
    )

    return [
        {
            "id": post.id,
            "text": post.text,
            "scheduled_at": post.scheduled_at.isoformat(),
            "status": post.status,
            "attempts": post.attempts,
            "provider_post_id": post.provider_post_id,
            "last_error": post.last_error,
        }
        for post in posts
    ]


@router.post("/posts/{post_id}/cancel")
def cancel_post(
    post_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    member = current_member(request)

    post = db.scalar(
        select(ScheduledPost).where(
            ScheduledPost.id == post_id,
            ScheduledPost.member_sub == member,
        )
    )

    if post is None:
        raise HTTPException(
            status_code=404,
            detail="Post not found",
        )

    if post.status != "scheduled":
        raise HTTPException(
            status_code=409,
            detail="Only scheduled posts can be cancelled",
        )

    db.delete(post)
    db.commit()

    return {"status": "cancelled"}


@router.get("/status")
def status():
    from app.config import get_settings

    settings = get_settings()

    return {
        "oauth_configured": settings.oauth_ready,
        "publishing_configured": settings.publishing_ready,
        "scheduler_enabled": settings.scheduler_enabled,
        "linkedin_version_configured": bool(
            settings.linkedin_version
        ),
    }


@router.post("/upload-image")
async def upload_image(
    request: Request,
    db: Session = Depends(get_db),
    file: UploadFile = File(...),
):
    member = current_member(request)

    # Check the connected LinkedIn account.
    credential = db.scalar(
        select(LinkedInCredential).where(
            LinkedInCredential.member_sub == member
        )
    )

    if not credential:
        raise HTTPException(
            status_code=404,
            detail="LinkedIn credential not found.",
        )

    # Read no more than 5 MB plus one byte.
    # This prevents loading an arbitrarily large file into memory.
    try:
        content = await file.read(MAX_IMAGE_BYTES + 1)
    except Exception:
        logger.exception(
            "Could not read uploaded image for member %s",
            member,
        )
        raise HTTPException(
            status_code=400,
            detail="Could not read the uploaded image.",
        ) from None
    finally:
        await file.close()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded image is empty.",
        )

    if len(content) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds the 5 MB limit.",
        )

    # Verify the actual file format instead of trusting
    # the MIME type supplied by the browser.
    verified_content_type = detect_image_content_type(content)

    if verified_content_type is None:
        raise HTTPException(
            status_code=400,
            detail="Invalid image. Upload a valid JPEG, PNG, or GIF file.",
        )

    try:
        token = decrypt_token(
            credential.encrypted_access_token
        )

        # Initialize a new upload using LinkedIn's Images API.
        upload_data = await register_image_upload(
            token,
            member,
        )

        # Upload the verified image bytes.
        await upload_image_binary(
            upload_data["upload_url"],
            token,
            content,
            verified_content_type,
        )

        db.add(
            UploadedImage(
                media_urn=upload_data["media_urn"],
                member_sub=member,
            )
        )
        db.commit()

        return {
            "media_urn": upload_data["media_urn"],
            "status": "success",
        }

    except LinkedInError as exc:
        logger.warning(
            "LinkedIn image upload failed for member %s "
            "(HTTP status: %s): %s",
            member,
            exc.status_code,
            exc,
        )

        raise HTTPException(
            status_code=502,
            detail=f"LinkedIn image upload failed: {exc}",
        ) from exc

    except Exception:
        logger.exception(
            "Unexpected image upload failure for member %s",
            member,
        )

        raise HTTPException(
            status_code=500,
            detail="Image upload failed due to an internal error.",
        ) from None