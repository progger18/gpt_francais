from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.auth import router as auth_router
from app.config import settings
from app.database import engine
from app.routers.pages import router as pages_router
from app.routers.api import router as api_router

BASE_DIR = Path(__file__).resolve().parent.parent
settings.data_dir.mkdir(parents=True, exist_ok=True)
(settings.data_dir / "audio").mkdir(parents=True, exist_ok=True)
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    (settings.data_dir / "audio").mkdir(parents=True, exist_ok=True)
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version="0.2.0",
    description="Учебная платформа французского языка",
    lifespan=lifespan,
)
app.state.templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.mount("/media", StaticFiles(directory=str(settings.data_dir)), name="media")
app.include_router(auth_router)
app.include_router(pages_router)
app.include_router(api_router)


@app.get("/healthz", tags=["system"])
async def healthz():
    return {"status": "ok"}


@app.get("/api/v1/info", tags=["api"])
async def api_info():
    return {"name": settings.app_name, "version": "0.2.0", "status": "mvp"}
