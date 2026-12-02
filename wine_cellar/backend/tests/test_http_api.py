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


def test_page_is_always_revalidated_and_fingerprinted_assets_are_cached_for_good(tmp_path: Path) -> None:
    """After an app update every browser must get the new page (which names the new assets)."""
    (tmp_path / "index.html").write_text("<h1>Weinkeller</h1>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "index-AbC123.js").write_text("console.log('hi')")
    client = make_client(tmp_path)

    assert client.get("/").headers["cache-control"] == "no-cache"
    assert client.get("/index.html").headers["cache-control"] == "no-cache"
    assert client.get("/assets/index-AbC123.js").headers["cache-control"] == (
        "public, max-age=31536000, immutable"
    )
    assert "cache-control" not in client.get("/api/health").headers


def test_unknown_api_path_is_404_not_the_page(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<h1>Weinkeller</h1>")

    response = make_client(tmp_path).get("/api/does-not-exist")

    assert response.status_code == 404
    assert "Weinkeller" not in response.text


def test_the_changelog_is_served_for_the_info_page(tmp_path: Path) -> None:
    changelog = tmp_path / "CHANGELOG.md"
    changelog.write_text("# Changelog\n\n## 1.0.0\n\n- First\n", encoding="utf-8")
    settings = Settings(
        version="1.0.0", static_dir=tmp_path, db_path=tmp_path / "db" / "cellar.db", changelog_path=changelog
    )

    response = TestClient(create_app(settings)).get("/api/changelog")

    assert response.status_code == 200
    assert response.json() == {"markdown": "# Changelog\n\n## 1.0.0\n\n- First\n"}


def test_without_a_changelog_file_it_is_empty(tmp_path: Path) -> None:
    assert make_client(tmp_path).get("/api/changelog").json() == {"markdown": ""}
