from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.config import get_settings
from app.database import get_db
from app.models import ScheduledPost

router = APIRouter()
settings = get_settings()

def check_auth(request: Request):
    if not request.session.get("member_sub"):
        return RedirectResponse(url="/login", status_code=303)
    return request.session.get("member_name")

@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    member_name = check_auth(request)
    if isinstance(member_name, RedirectResponse): return member_name
    
    member = request.session.get("member_sub")
    posts = list(db.scalars(select(ScheduledPost).where(ScheduledPost.member_sub == member).order_by(ScheduledPost.scheduled_at.desc()).limit(50)))
    
    return router.templates.TemplateResponse(request, "app/dashboard.html", {
        "request": request, "member": member_name, "posts": posts,
        "oauth_ready": settings.oauth_ready, "publishing_ready": settings.publishing_ready,
    })

@router.get("/create-post", response_class=HTMLResponse)
def create_post_page(request: Request):
    member_name = check_auth(request)
    if isinstance(member_name, RedirectResponse): return member_name
    return router.templates.TemplateResponse(request, "app/create_post.html", { "request": request, "member": member_name })

@router.get("/posts", response_class=HTMLResponse)
def posts_page(request: Request, db: Session = Depends(get_db)):
    member_name = check_auth(request)
    if isinstance(member_name, RedirectResponse): return member_name
    
    member = request.session.get("member_sub")
    posts = list(db.scalars(select(ScheduledPost).where(ScheduledPost.member_sub == member).order_by(ScheduledPost.scheduled_at.desc()).limit(100)))
    
    return router.templates.TemplateResponse(request, "app/posts.html", { "request": request, "member": member_name, "posts": posts })


@router.get("/analytics", response_class=HTMLResponse)
def analytics_page(request: Request, db: Session = Depends(get_db)):
    member_name = check_auth(request)
    if isinstance(member_name, RedirectResponse): return member_name
    
    member = request.session.get("member_sub")
    posts = list(db.scalars(select(ScheduledPost).where(ScheduledPost.member_sub == member).order_by(ScheduledPost.scheduled_at.desc()).limit(100)))
    
    return router.templates.TemplateResponse(request, "app/analytics.html", { 
        "request": request, "member": member_name, "posts": posts,
        "oauth_ready": settings.oauth_ready, "publishing_ready": settings.publishing_ready
    })

@router.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request):
    member_name = check_auth(request)
    if isinstance(member_name, RedirectResponse): return member_name
    return router.templates.TemplateResponse(request, "app/settings.html", { 
        "request": request, "member": member_name,
        "oauth_ready": settings.oauth_ready, "publishing_ready": settings.publishing_ready
    })

