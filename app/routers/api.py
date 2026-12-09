from datetime import datetime, timezone
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database import get_db
from app.linkedin import register_image_upload, upload_image_binary
from app.models import LinkedInCredential, ScheduledPost
from app.security import decrypt_token

router = APIRouter()

class PostCreate(BaseModel):
    text: str = Field(min_length=1, max_length=3000)
    scheduled_at: datetime

    @field_validator("text")
    @classmethod
    def text_must_contain_visible_content(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Post content cannot be blank")
        return cleaned

def current_member(request: Request) -> str:
    member = request.session.get("member_sub")
    if not member:
        raise HTTPException(status_code=401, detail="Connect your LinkedIn account first")
    return member

@router.post("/posts", status_code=201)
def create_post(payload: PostCreate, request: Request, db: Session = Depends(get_db)):
    member = current_member(request)
    scheduled_at = payload.scheduled_at
    if scheduled_at.tzinfo is None:
        scheduled_at = scheduled_at.replace(tzinfo=timezone.utc)
    scheduled_at = scheduled_at.astimezone(timezone.utc).replace(tzinfo=None)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if scheduled_at <= now:
        raise HTTPException(status_code=422, detail="Scheduled time must be in the future")
    post = ScheduledPost(member_sub=member, text=payload.text.strip(), scheduled_at=scheduled_at, status="scheduled")
    db.add(post)
    db.commit()
    db.refresh(post)
    return {"id": post.id, "status": post.status, "scheduled_at": post.scheduled_at.isoformat()}

@router.get("/posts")
def list_posts(request: Request, db: Session = Depends(get_db)):
    member = current_member(request)
    posts = db.scalars(select(ScheduledPost).where(ScheduledPost.member_sub == member).order_by(ScheduledPost.scheduled_at.desc()).limit(100))
    return [{"id": p.id, "text": p.text, "scheduled_at": p.scheduled_at.isoformat(), "status": p.status, "attempts": p.attempts, "provider_post_id": p.provider_post_id, "last_error": p.last_error} for p in posts]

@router.post("/posts/{post_id}/cancel")
def cancel_post(post_id: int, request: Request, db: Session = Depends(get_db)):
    member = current_member(request)
    post = db.scalar(select(ScheduledPost).where(ScheduledPost.id == post_id, ScheduledPost.member_sub == member))
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    if post.status != "scheduled":
        raise HTTPException(status_code=409, detail="Only scheduled posts can be cancelled")
    db.delete(post)
    db.commit()
    return {"status": "cancelled"}

@router.get("/status")
def status():
    from app.config import get_settings
    s = get_settings()
    return {
        "oauth_configured": s.oauth_ready,
        "publishing_configured": s.publishing_ready,
        "scheduler_enabled": s.scheduler_enabled,
        "linkedin_version_configured": bool(s.linkedin_version),
    }

@router.post("/upload-image")
async def upload_image(request: Request, db: Session = Depends(get_db), file: UploadFile = File(...)):
    member = current_member(request)
    if file.content_type not in ["image/jpeg", "image/png", "image/gif"]:
        raise HTTPException(status_code=400, detail="Unsupported file type. Use JPEG, PNG, or GIF.")
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File size exceeds 5MB limit.")
    
    credential = db.scalar(select(LinkedInCredential).where(LinkedInCredential.member_sub == member))
    if not credential:
        raise HTTPException(status_code=404, detail="LinkedIn credential not found.")
    
    token = decrypt_token(credential.encrypted_access_token)
    try:
        upload_data = await register_image_upload(token, member)
        await upload_image_binary(upload_data["upload_url"], token, content, file.content_type)
        return {"media_urn": upload_data["media_urn"], "status": "success"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")
