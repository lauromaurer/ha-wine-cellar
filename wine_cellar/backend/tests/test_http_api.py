"""Seam: the backend's HTTP API, exercised through FastAPI's test client."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import Settings, create_app


def make_client(tmp_path: Path) -> TestClient:
    settings = Settings(version="1.2.3", static_dir=tmp_path, db_path=tmp_path / "db" / "cellar.db")
    return TestClient(create_app(settings))


def test_health_reports_ok_and_version(tmp_path: Path) -> None:
    response = make_client(tmp_path).get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "1.2.3"}


def test_serves_frontend_page_and_assets(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<h1>Weinkeller</h1>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("console.log('hi')")
    client = make_client(tmp_path)

    page = client.get("/")
    asset = client.get("/assets/app.js")

    assert page.status_code == 200
    assert "<h1>Weinkeller</h1>" in page.text
    assert asset.status_code == 200
    assert "console.log" in asset.text


def test_unknown_api_path_is_404_not_the_page(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<h1>Weinkeller</h1>")

    response = make_client(tmp_path).get("/api/does-not-exist")

    assert response.status_code == 404
    assert "Weinkeller" not in response.text
