import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.routers import auth, chat
from app.routers.auth import ensure_demo_superuser

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables verified.")
        if settings.demo_superuser_enabled:
            with SessionLocal() as db:
                superuser = ensure_demo_superuser(db)
                logger.info("Demo superuser ready: %s", superuser.email)
    except Exception as exc:
        logger.warning(
            "Could not initialize MySQL tables on startup (%s). "
            "Verify DATABASE_URL and ensure MySQL is running.",
            exc,
        )
    yield


app = FastAPI(
    title="Shetkari Awaaz API",
    version="1.0.0",
    lifespan=lifespan,
)

allowed_origins = list(
    {
        origin.strip().rstrip("/")
        for origin in settings.frontend_url.split(",")
        if origin.strip()
    }
)
for origin in list(allowed_origins):
    if "://localhost:" in origin:
        alt = origin.replace("://localhost:", "://127.0.0.1:")
        if alt not in allowed_origins:
            allowed_origins.append(alt)
    elif "://127.0.0.1:" in origin:
        alt = origin.replace("://127.0.0.1:", "://localhost:")
        if alt not in allowed_origins:
            allowed_origins.append(alt)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth.router)
app.include_router(chat.router)


def _cors_headers(request: Request) -> dict[str, str]:
    origin = request.headers.get("origin")
    if origin and origin in allowed_origins:
        return {
            "Access-Control-Allow-Origin": origin,
            "Access-Control-Allow-Credentials": "true",
            "Vary": "Origin",
        }
    return {}


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    logger.error("Database error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=503,
        content={
            "detail": (
                "Database is unavailable. Ensure MySQL is running and "
                "DATABASE_URL is configured correctly in .env."
            )
        },
        headers=_cors_headers(request),
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error. Check backend logs for details."},
        headers=_cors_headers(request),
    )


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}
