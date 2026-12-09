import logging
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from app.config import get_settings
from app.database import Base, engine
from app.routers import public, auth, app as app_router, api
from app.scheduler import start_scheduler, stop_scheduler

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

# We need to pass the templates instance to the app router so it can render pages
app_router.router.templates = templates
auth.router.templates = templates
public.router.templates = templates
public.router.templates = templates

# Include Routers
app.include_router(public.router)
app.include_router(auth.router)
app.include_router(app_router.router)
app.include_router(api.router, prefix="/api")



