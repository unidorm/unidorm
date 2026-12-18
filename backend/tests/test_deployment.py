"""Production setup: database URLs from hosting providers and the website served by FastAPI."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.web.frontend import mount_frontend


def test_hosting_database_urls_get_the_psycopg_driver():
    neon = "postgresql://user:pw@ep-x.eu-central-1.aws.neon.tech/neondb?sslmode=require"
    assert Settings(database_url=neon).database_url == (
        "postgresql+psycopg://user:pw@ep-x.eu-central-1.aws.neon.tech/neondb?sslmode=require"
    )
    assert Settings(database_url="postgres://u:p@h/db").database_url == "postgresql+psycopg://u:p@h/db"
    local = "postgresql+psycopg://u:p@localhost:5432/unidorm"
    assert Settings(database_url=local).database_url == local


def _site(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<div id=root></div>")
    (tmp_path / "assets" / "app-123.js").write_text("console.log(1)")
    (tmp_path / "robots.txt").write_text("User-agent: *")
    app = FastAPI()

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    assert mount_frontend(app, tmp_path)
    return TestClient(app)


def test_website_pages_assets_and_api(tmp_path):
    client = _site(tmp_path)

    assert client.get("/api/health").json() == {"status": "ok"}
    for page in ("/", "/login", "/student/survey", "/manager/rooms/5"):
        response = client.get(page)
        assert response.status_code == 200
        assert "id=root" in response.text
        assert response.headers["cache-control"] == "no-cache"
    assert client.get("/assets/app-123.js").text == "console.log(1)"
    assert client.get("/robots.txt").text == "User-agent: *"


def test_unknown_api_address_is_json_404_not_the_page(tmp_path):
    client = _site(tmp_path)

    response = client.get("/api/nothing-here")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_files_outside_the_build_are_not_served(tmp_path):
    (tmp_path / "secret.txt").write_text("secret")
    dist = tmp_path / "dist"
    dist.mkdir()
    client = _site(dist)

    response = client.get("/..%2Fsecret.txt")
    assert "secret" not in response.text


def test_no_build_means_api_only(tmp_path):
    assert mount_frontend(FastAPI(), tmp_path) is False
