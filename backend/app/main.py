import asyncio
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import get_settings
from app.core.database import close_mongo_connection, get_database, init_database_indexes
from app.features import ask, auth, documents, sessions, usage, users, widget
from app.shared.embedder import get_embedder
from app.shared.errors import AppError
from app.spa import mount_spa

logger = logging.getLogger(__name__)


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.append((b"x-content-type-options", b"nosniff"))
                path = scope.get("path", "")
                if not (path.startswith("/api/v1/widget/") or path == "/widget.js"):
                    headers.append((b"x-frame-options", b"DENY"))
                csp_directives = (
                    b"default-src 'self' https://*.onrender.com "
                    b"https://*.railway.app https://*.up.railway.app; "
                    b"img-src 'self' data: https://*.onrender.com "
                    b"https://*.railway.app https://*.up.railway.app https:; "
                    b"connect-src 'self' https://*.onrender.com "
                    b"https://*.railway.app https://*.up.railway.app "
                    b"http://localhost:* ws: wss:; "
                    b"script-src 'self' 'unsafe-inline' https://*.onrender.com "
                    b"https://*.railway.app https://*.up.railway.app; "
                    b"style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                    b"font-src 'self' https://fonts.gstatic.com data:;"
                )
                headers.append((b"content-security-policy", csp_directives))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_wrapper)


def _set_header(headers: list[tuple[bytes, bytes]], key: bytes, value: bytes) -> None:
    key_lower = key.lower()
    headers[:] = [h for h in headers if h[0].lower() != key_lower]
    headers.append((key, value))


class WidgetCorsMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        method = scope.get("method", "")
        is_widget = path.startswith("/api/v1/widget/") or path == "/widget.js"

        if not is_widget:
            await self.app(scope, receive, send)
            return

        request_headers = dict(scope.get("headers", []))
        origin_bytes = request_headers.get(b"origin")
        allowed_origin = origin_bytes if origin_bytes else b"*"

        if method == "OPTIONS":
            req_headers = request_headers.get(
                b"access-control-request-headers",
                b"Content-Type, Authorization, X-Requested-With, Accept, X-Session-ID",
            )
            headers = [
                (b"access-control-allow-origin", allowed_origin),
                (b"access-control-allow-methods", b"GET, POST, OPTIONS"),
                (b"access-control-allow-headers", req_headers),
                (b"access-control-max-age", b"86400"),
                (b"content-length", b"0"),
            ]
            if allowed_origin != b"*":
                headers.append((b"access-control-allow-credentials", b"true"))
            await send({"type": "http.response.start", "status": 200, "headers": headers})
            await send({"type": "http.response.body", "body": b"", "more_body": False})
            return

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                _set_header(headers, b"access-control-allow-origin", allowed_origin)
                _set_header(headers, b"access-control-allow-methods", b"GET, POST, OPTIONS")
                _set_header(
                    headers,
                    b"access-control-allow-headers",
                    b"Content-Type, Authorization, X-Requested-With, Accept, X-Session-ID",
                )
                if allowed_origin != b"*":
                    _set_header(headers, b"access-control-allow-credentials", b"true")
                if path == "/widget.js":
                    _set_header(headers, b"content-type", b"application/javascript; charset=utf-8")
                    _set_header(headers, b"cache-control", b"public, max-age=3600")
                    _set_header(headers, b"cross-origin-resource-policy", b"cross-origin")
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_wrapper)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    db = get_database()
    try:
        await init_database_indexes(db)
    except Exception as e:
        logger.warning("Index initialization warning: %s", e)
    warmup_task = asyncio.create_task(asyncio.to_thread(get_embedder))
    yield
    warmup_task.cancel()
    await close_mongo_connection()


app = FastAPI(
    title="AskDocs API",
    version="0.1.0",
    docs_url="/docs",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

settings = get_settings()

cors_origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins if cors_origins else ["*"],
    allow_origin_regex=r"https://.*(\.onrender\.com|\.railway\.app|\.up\.railway\.app)",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)


app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(WidgetCorsMiddleware)


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    logger.warning(
        "AppError %s [%s] on %s %s: %s",
        exc.status_code,
        exc.code,
        request.method,
        request.url.path,
        exc.message,
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.code, "message": exc.message, "details": exc.details},
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception(
        "Unhandled exception on %s %s: %s",
        request.method,
        request.url.path,
        exc,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "code": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected server error occurred. Please try again.",
        },
    )


# System health endpoints
@app.get("/health", tags=["system"])
@app.get("/api/v1/health", tags=["system"])
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/ready", tags=["system"])
async def ready_check() -> dict[str, str]:
    # Check MongoDB ping
    try:
        db = get_database()
        await db.command("ping")
        return {"status": "ready", "database": "connected"}
    except Exception as e:
        return JSONResponse(  # type: ignore[return-value]
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "degraded", "error": str(e)},
        )


# Feature Routers (v1)
app.include_router(auth.router, prefix="/api/v1")
app.include_router(sessions.router, prefix="/api/v1")
app.include_router(documents.router, prefix="/api/v1")
app.include_router(ask.router, prefix="/api/v1")
app.include_router(usage.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(widget.router, prefix="/api/v1")

# Dedicated standalone widget.js route (works in backend-only Railway/Docker deploys)
@app.get("/widget.js", include_in_schema=False, response_model=None)
async def serve_widget_script() -> FileResponse | JSONResponse:
    base_dir = Path(__file__).resolve().parent
    candidates = [
        base_dir / "features" / "widget" / "static" / "widget.js",
        base_dir.parents[1] / "frontend" / "public" / "widget.js",
        base_dir.parents[1] / "frontend" / "dist" / "widget.js",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return FileResponse(
                str(candidate),
                media_type="application/javascript; charset=utf-8",
            )
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"code": "NOT_FOUND", "message": "Widget script not found"},
    )


# Mount Single-Page Application (Frontend static assets and fallback)
mount_spa(app)

