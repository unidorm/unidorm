"""Serves the built React app (frontend/dist) from FastAPI, so production is one service on one address.

The browser then calls /api on the same address: no CORS setup and no VITE_API_URL are needed.
In development nothing changes: Vite serves the app on :5173 and proxies /api to FastAPI.
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

# index.html must always be fresh after a deploy; the files in assets/ have hashed names and can be cached.
_NO_CACHE = {"Cache-Control": "no-cache"}


def mount_frontend(app: FastAPI, dist: Path) -> bool:
    """Adds the website routes if `dist` holds a build. Call after all API routers. Returns True if mounted."""
    index = dist / "index.html"
    if not index.is_file():
        return False
    root = dist.resolve()
    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def website(path: str) -> FileResponse:
        # Unknown API addresses stay JSON 404s instead of returning the web page.
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")
        file = (root / path).resolve()
        if path and file.is_file() and root in file.parents:
            return FileResponse(file)  # favicon, robots.txt and other files from public/
        # Every other address is a page of the React app (React Router decides what to show).
        return FileResponse(index, headers=_NO_CACHE)

    return True
