import logging
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware
from app.config import get_settings
from app.database import Base, engine, get_db, SessionLocal, SessionLocal
from app.linkedin import authorization_url, exchange_code, fetch_member, LinkedInError
from app.models import LinkedInCredential, ScheduledPost, utcnow
from app.scheduler import start_scheduler, stop_scheduler
from app.security import encrypt_token

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger(__name__)
settings = get_settings()
@asynccontextmanager
async def lifespan(application: FastAPI):
    Base.metadata.create_all(bind=engine)
    if settings.scheduler_enabled:
        start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(title="LinkedIn Post Scheduler", version="1.0.0", lifespan=lifespan)
app.add_middleware(SessionMiddleware, secret_key=settings.app_secret_key, https_only=settings.session_https_only, same_site="lax")
BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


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


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(get_db)):
    member = request.session.get("member_sub")
    posts = []
    if member:
        posts = list(db.scalars(select(ScheduledPost).where(ScheduledPost.member_sub == member).order_by(ScheduledPost.scheduled_at.desc()).limit(50)))
    return templates.TemplateResponse("index.html", {
        "request": request,
        "member": request.session.get("member_name"),
        "connected": bool(member),
        "posts": posts,
        "oauth_ready": settings.oauth_ready,
        "publishing_ready": settings.publishing_ready,
    })


@app.get("/oauth/login")
def oauth_login(request: Request):
    try:
        state = secrets.token_urlsafe(32)
        request.session["oauth_state"] = state
        request.session["oauth_state_created"] = datetime.now(timezone.utc).timestamp()
        return RedirectResponse(authorization_url(state), status_code=302)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@app.get("/oauth/callback")
async def oauth_callback(request: Request, code: str | None = None, state: str | None = None, error: str | None = None):
    expected = request.session.pop("oauth_state", None)
    created = request.session.pop("oauth_state_created", 0)
    if error:
        raise HTTPException(status_code=400, detail="LinkedIn authorization was not completed")
    if not code or not state or not expected or not secrets.compare_digest(state, expected):
        raise HTTPException(status_code=400, detail="Invalid OAuth state or missing authorization code")
    if datetime.now(timezone.utc).timestamp() - float(created) > 600:
        raise HTTPException(status_code=400, detail="OAuth session expired; please try again")
    try:
        token_data = await exchange_code(code)
        access_token = token_data["access_token"]
        member = await fetch_member(access_token)
        expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(seconds=int(token_data.get("expires_in", 0)))
        with SessionLocal() as db:
            credential = db.scalar(select(LinkedInCredential).where(LinkedInCredential.member_sub == member["sub"]))
            if credential is None:
                credential = LinkedInCredential(member_sub=member["sub"], encrypted_access_token=encrypt_token(access_token))
                db.add(credential)
            else:
                credential.encrypted_access_token = encrypt_token(access_token)
            credential.expires_at = expires_at
            credential.scopes = token_data.get("scope", "")
            db.commit()
        request.session["member_sub"] = member["sub"]
        request.session["member_name"] = member.get("name", "LinkedIn member")
        return RedirectResponse("/", status_code=303)
    except LinkedInError as exc:
        logger.warning("LinkedIn OAuth callback failed: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc))


@app.post("/oauth/logout")
def oauth_logout(request: Request):
    request.session.clear()
    return RedirectResponse("/", status_code=303)


@app.post("/api/posts", status_code=201)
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


@app.get("/api/posts")
def list_posts(request: Request, db: Session = Depends(get_db)):
    member = current_member(request)
    posts = db.scalars(select(ScheduledPost).where(ScheduledPost.member_sub == member).order_by(ScheduledPost.scheduled_at.desc()).limit(100))
    return [{"id": p.id, "text": p.text, "scheduled_at": p.scheduled_at.isoformat(), "status": p.status, "attempts": p.attempts, "provider_post_id": p.provider_post_id, "last_error": p.last_error} for p in posts]


@app.post("/api/posts/{post_id}/cancel")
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


@app.get("/api/status")
def status():
    return {
        "oauth_configured": settings.oauth_ready,
        "publishing_configured": settings.publishing_ready,
        "scheduler_enabled": settings.scheduler_enabled,
        "linkedin_version_configured": bool(settings.linkedin_version),
    }
