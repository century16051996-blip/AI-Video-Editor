from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import settings
from .db.database import init_db
from .services.job_runner import get_runner
from .routers import assets_manager, editor, exports, jobs, matching, projects, reference, system, uploads

init_db(settings.db_path)
runner = get_runner()


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    runner.shutdown()


app = FastAPI(title="AI Video Analyzer API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(system.router, prefix="/api")
app.include_router(projects.router, prefix="/api/projects")
app.include_router(uploads.router, prefix="/api/projects")
app.include_router(jobs.router, prefix="/api/jobs")
app.include_router(reference.router, prefix="/api/projects")
app.include_router(assets_manager.router)
app.include_router(matching.router)
app.include_router(editor.router)
app.include_router(exports.router)
app.mount("/media", StaticFiles(directory=settings.storage_dir), name="media")


@app.get("/")
def root() -> dict:
    return {"name": app.title, "docs": "/docs", "health": "/api/health"}
