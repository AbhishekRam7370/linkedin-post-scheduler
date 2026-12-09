import secrets
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from app.config import get_settings
from app.database import SessionLocal
from app.linkedin import LinkedInError, authorization_url, exchange_code, fetch_member
from app.models import LinkedInCredential
from app.security import consume_oauth_state, encrypt_token, store_oauth_state

router = APIRouter()
settings = get_settings()

@router.get("/login")
def login_page(request: Request):
    if request.session.get("member_sub"):
        return RedirectResponse(url="/dashboard", status_code=303)
    return router.templates.TemplateResponse(request, "auth/login.html", {
        "oauth_ready": settings.oauth_ready
    })

@router.get("/register")
def register_page(request: Request):
    if request.session.get("member_sub"):
        return RedirectResponse(url="/dashboard", status_code=303)
    return router.templates.TemplateResponse(request, "auth/register.html", {
        "oauth_ready": settings.oauth_ready
    })

@router.get("/oauth/login")
def oauth_login(request: Request):
    try:
        state = secrets.token_urlsafe(32)
        browser_nonce = secrets.token_urlsafe(32)
        request.session["oauth_browser_nonce"] = browser_nonce
        store_oauth_state(state, browser_nonce)
        return RedirectResponse(authorization_url(state), status_code=302)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))

@router.get("/oauth/callback")
async def oauth_callback(request: Request, code: str | None = None, state: str | None = None, error: str | None = None):
    browser_nonce = request.session.pop("oauth_browser_nonce", None)
    if not state or not browser_nonce or not consume_oauth_state(state, browser_nonce):
        raise HTTPException(status_code=400, detail="Invalid, expired, or already-used OAuth state")
    if error:
        raise HTTPException(status_code=400, detail="LinkedIn authorization was not completed")
    if not code:
        raise HTTPException(status_code=400, detail="Missing authorization code")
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
        return RedirectResponse("/dashboard", status_code=303)
    except LinkedInError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

@router.post("/oauth/logout")
def oauth_logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)
