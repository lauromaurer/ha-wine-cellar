"""Seam: the wine/bottle HTTP API, backed by a real SQLite file in a temp folder."""

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.main import Settings, create_app


def client_for(tmp_path: Path) -> TestClient:
    settings = Settings(version="0", static_dir=tmp_path / "static", db_path=tmp_path / "cellar.db")
    return TestClient(create_app(settings))


def test_new_cellar_has_no_wines(tmp_path: Path) -> None:
    response = client_for(tmp_path).get("/api/wines")

    assert response.status_code == 200
    assert response.json() == []


def test_wines_survive_an_app_restart(tmp_path: Path) -> None:
    client_for(tmp_path).post("/api/wines", json=CHIANTI)

    wines = client_for(tmp_path).get("/api/wines").json()

    assert [w["producer"] for w in wines] == ["Castello di Ama"]


CHIANTI: dict[str, Any] = {
    "producer": "Castello di Ama",
    "name": "Chianti Classico",
    "vintage": 2019,
    "type": "red",
    "country": "Italien",
    "region": "Toskana",
    "grapes": ["Sangiovese", "Merlot"],
    "bottles": {"count": 3, "size_ml": 750},
}


def test_capture_creates_the_wine_with_its_bottles_and_who_added_them(tmp_path: Path) -> None:
    client = client_for(tmp_path)

    response = client.post(
        "/api/wines", json=CHIANTI, headers={"X-Remote-User-Display-Name": "Lauro"}
    )

    assert response.status_code == 201
    wine = response.json()
    assert wine["bottle_count"] == 3
    assert wine["grapes"] == ["Sangiovese", "Merlot"]
    assert [(b["size_ml"], b["added_by"]) for b in wine["bottles"]] == [(750, "Lauro")] * 3
    # Same wine on reload; only the background profile status moved on.
    reloaded = client.get(f"/api/wines/{wine['id']}").json()
    assert reloaded | {"profile_status": None} == wine | {"profile_status": None}


def test_list_can_be_searched_and_filtered_by_type(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    client.post("/api/wines", json=CHIANTI)
    client.post("/api/wines", json=CHABLIS)

    def producers(**params: str) -> list[str]:
        return [w["producer"] for w in client.get("/api/wines", params=params).json()]

    assert producers() == ["Castello di Ama", "William Fèvre"]
    assert producers(q="toskana") == ["Castello di Ama"]
    assert producers(type="white") == ["William Fèvre"]
    assert producers(q="toskana", type="white") == []


def test_invalid_capture_is_rejected(tmp_path: Path) -> None:
    client = client_for(tmp_path)

    bad_inputs = [
        CHIANTI | {"type": "orange"},
        CHIANTI | {"producer": "   "},
        CHIANTI | {"bottles": {"count": 0}},
        CHIANTI | {"vintage": 3019},
    ]

    assert [client.post("/api/wines", json=b).status_code for b in bad_inputs] == [422] * 4
    assert client.get("/api/wines").json() == []


def test_wine_can_be_corrected_and_keeps_its_bottles(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id = client.post("/api/wines", json=CHIANTI).json()["id"]
    corrected = {k: v for k, v in CHIANTI.items() if k != "bottles"} | {"vintage": 2018}

    response = client.put(f"/api/wines/{wine_id}", json=corrected)

    assert response.status_code == 200
    assert response.json()["vintage"] == 2018
    assert response.json()["bottle_count"] == 3


def test_deleted_wine_is_gone(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id = client.post("/api/wines", json=CHIANTI).json()["id"]

    assert client.delete(f"/api/wines/{wine_id}").status_code == 204
    assert client.get(f"/api/wines/{wine_id}").status_code == 404
    assert client.get("/api/wines").json() == []


CHABLIS: dict[str, Any] = {
    "producer": "William Fèvre",
    "name": "Chablis",
    "vintage": 2022,
    "type": "white",
    "country": "Frankreich",
    "region": "Burgund",
    "bottles": {"count": 1, "size_ml": 1500},
}


def test_search_ignores_case_of_umlauts(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    client.post("/api/wines", json=CHIANTI | {"producer": "Weingut Bründlmayer", "country": "Österreich"})

    found = client.get("/api/wines", params={"q": "österreich"}).json()

    assert [w["producer"] for w in found] == ["Weingut Bründlmayer"]
