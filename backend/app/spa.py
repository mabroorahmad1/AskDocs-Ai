from pathlib import Path

from fastapi import FastAPI, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles


def mount_spa(app: FastAPI) -> None:
    candidates = [
        Path(__file__).resolve().parents[2] / "frontend" / "dist",
        Path(__file__).resolve().parents[1] / "frontend" / "dist",
        Path("/app/frontend/dist"),
        Path("/app/dist"),
        Path("dist"),
        Path("frontend/dist"),
    ]
    dist_dir: Path | None = None
    for c in candidates:
        if c.exists() and (c / "index.html").is_file():
            dist_dir = c
            break

    if not dist_dir:
        return

    assets_dir = dist_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="spa-assets")

    static_files = [
        "favicon.png",
        "logo-mark.png",
        "logo-mark-white.png",
        "robots.txt",
        "widget.js",
    ]
    for filename in static_files:
        file_path = dist_dir / filename
        if not file_path.is_file():
            fallback_pub = Path(__file__).resolve().parents[2] / "frontend" / "public" / filename
            if fallback_pub.is_file():
                file_path = fallback_pub
        if file_path.is_file():
            def _create_handler(target_path: Path):  # type: ignore[no-untyped-def]
                async def _serve_file() -> FileResponse:
                    media_type = "application/javascript" if target_path.suffix == ".js" else None
                    return FileResponse(str(target_path), media_type=media_type)
                return _serve_file
            app.add_api_route(
                f"/{filename}",
                _create_handler(file_path),
                methods=["GET"],
                include_in_schema=False,
            )

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa_fallback(full_path: str) -> Response:
        if full_path.startswith("api/") or full_path == "api":
            return JSONResponse(
                status_code=404,
                content={"code": "NOT_FOUND", "message": "API endpoint not found"},
            )
        target = dist_dir / full_path
        if full_path and target.is_file():
            return FileResponse(str(target))
        return FileResponse(str(dist_dir / "index.html"))

