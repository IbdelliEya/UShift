from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .database import Base, engine
from .routers import auth, availability, chat, scheduling, shifts, team, timeclock, today

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.check_production_secret()
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="ShiftSync API",
    version="1.0.0",
    lifespan=lifespan,
    # Hide the interactive API docs in production.
    docs_url=None if settings.environment == "production" else "/docs",
    redoc_url=None,
    openapi_url=None if settings.environment == "production" else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    if settings.environment == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


for router in (
    auth.router, team.router, availability.router, shifts.router, shifts.breaks_router,
    scheduling.router, timeclock.router, today.router, chat.router,
):
    app.include_router(router)


@app.get("/api/health", tags=["health"])
def health():
    return {"status": "ok"}
