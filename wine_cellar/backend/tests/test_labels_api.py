"""Seam: label photos of wines over HTTP; files live in the media folder HA reads."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import Settings, create_app
from tests.test_wines_api import CHIANTI

# Smallest bytes that look like a JPEG (SOI marker ... EOI marker).
JPEG = b"\xff\xd8\xff\xe0" + b"label-one" + b"\xff\xd9"
OTHER_JPEG = b"\xff\xd8\xff\xe0" + b"label-two" + b"\xff\xd9"


def client_for(tmp_path: Path) -> TestClient:
    settings = Settings(
        version="0",
        static_dir=tmp_path / "static",
        db_path=tmp_path / "cellar.db",
        media_dir=tmp_path / "media",
    )
    return TestClient(create_app(settings))


def upload(client: TestClient, wine_id: int, data: bytes, content_type: str = "image/jpeg") -> int:
    response = client.put(
        f"/api/wines/{wine_id}/label", content=data, headers={"Content-Type": content_type}
    )
    return int(response.status_code)


def test_label_can_be_added_to_an_existing_wine(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine = client.post("/api/wines", json=CHIANTI).json()
    assert wine["label_url"] is None

    assert upload(client, wine["id"], JPEG) == 200

    label_url = client.get(f"/api/wines/{wine['id']}").json()["label_url"]
    image = client.get(f"/{label_url}")
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/jpeg"
    assert image.content == JPEG


def test_new_label_replaces_the_old_one(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id = client.post("/api/wines", json=CHIANTI).json()["id"]
    upload(client, wine_id, JPEG)
    first_url = client.get(f"/api/wines/{wine_id}").json()["label_url"]

    upload(client, wine_id, OTHER_JPEG)

    second_url = client.get(f"/api/wines/{wine_id}").json()["label_url"]
    assert second_url != first_url
    assert client.get(f"/{second_url}").content == OTHER_JPEG
    assert len(list((tmp_path / "media").rglob("*.jpg"))) == 1


def test_only_jpeg_labels_for_existing_wines_are_accepted(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id = client.post("/api/wines", json=CHIANTI).json()["id"]

    assert upload(client, wine_id, b"\x89PNG...", content_type="image/png") == 415
    assert upload(client, wine_id, b"not really a jpeg") == 422
    assert upload(client, 999, JPEG) == 404
    assert client.get(f"/api/wines/{wine_id}").json()["label_url"] is None


def test_deleting_a_wine_deletes_its_label(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id = client.post("/api/wines", json=CHIANTI).json()["id"]
    upload(client, wine_id, JPEG)

    client.delete(f"/api/wines/{wine_id}")

    assert list((tmp_path / "media").rglob("*.jpg")) == []


def test_back_label_is_stored_next_to_the_front_label(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id = client.post("/api/wines", json=CHIANTI).json()["id"]
    upload(client, wine_id, JPEG)

    response = client.put(
        f"/api/wines/{wine_id}/label?side=back",
        content=OTHER_JPEG,
        headers={"Content-Type": "image/jpeg"},
    )

    assert response.status_code == 200
    wine = client.get(f"/api/wines/{wine_id}").json()
    assert client.get(f"/{wine['label_url']}").content == JPEG
    assert client.get(f"/{wine['back_label_url']}").content == OTHER_JPEG

    client.delete(f"/api/wines/{wine_id}")
    assert list((tmp_path / "media").rglob("*.jpg")) == []
