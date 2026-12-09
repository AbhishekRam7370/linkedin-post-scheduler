from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

router = APIRouter()


@router.get("/")
def root_redirect():
    return RedirectResponse(url="/home", status_code=302)


@router.get("/home")
def home_page(request: Request):
    return router.templates.TemplateResponse(request, "public/home.html")


@router.get("/about")
def about_page(request: Request):
    return router.templates.TemplateResponse(request, "public/about.html")


@router.get("/contact")
def contact_page(request: Request):
    return router.templates.TemplateResponse(request, "public/contact.html")


@router.get("/privacy")
def privacy_page(request: Request):
    return router.templates.TemplateResponse(request, "public/privacy.html")


@router.get("/terms")
def terms_page(request: Request):
    return router.templates.TemplateResponse(request, "public/terms.html")


@router.get("/health")
def health():
    return {"status": "ok"}
