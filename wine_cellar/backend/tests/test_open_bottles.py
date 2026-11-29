"""Seam: the bottle state HTTP API (in cellar -> opened -> drunk), real SQLite in a temp folder."""

import sqlite3
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.main import Settings, create_app

LAURO = {"X-Remote-User-Display-Name": "Lauro"}

CHIANTI: dict[str, Any] = {
    "producer": "Castello di Ama",
    "name": "Chianti Classico",
    "vintage": 2019,
    "type": "red",
    "bottles": {"count": 2, "size_ml": 750},
}


def client_for(tmp_path: Path) -> TestClient:
    settings = Settings(version="0", static_dir=tmp_path / "static", db_path=tmp_path / "cellar.db")
    return TestClient(create_app(settings))


def test_opening_a_bottle_moves_it_from_the_cellar_to_opened(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id = client.post("/api/wines", json=CHIANTI).json()["id"]

    response = client.post(f"/api/wines/{wine_id}/open", headers=LAURO)

    assert response.status_code == 200
    assert (response.json()["bottle_count"], response.json()["opened_count"]) == (1, 1)
    listed = client.get("/api/wines").json()[0]
    assert (listed["bottle_count"], listed["opened_count"]) == (1, 1)


def opened(client: TestClient) -> list[dict[str, Any]]:
    response = client.get("/api/bottles/opened")
    assert response.status_code == 200
    result: list[dict[str, Any]] = response.json()
    return result


def open_one(client: TestClient, wine: dict[str, Any] = CHIANTI) -> tuple[int, int]:
    """Capture a wine and open one of its bottles; returns (wine id, bottle id)."""
    wine_id = client.post("/api/wines", json=wine).json()["id"]
    client.post(f"/api/wines/{wine_id}/open", headers=LAURO)
    return wine_id, opened(client)[0]["id"]


def test_opened_tab_lists_the_bottle_with_its_wine_and_who_opened_it(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id, _ = open_one(client)

    [bottle] = opened(client)

    assert bottle["wine_id"] == wine_id
    assert (bottle["producer"], bottle["name"], bottle["vintage"], bottle["type"]) == (
        "Castello di Ama",
        "Chianti Classico",
        2019,
        "red",
    )
    assert bottle["opened_by"] == "Lauro"
    assert bottle["opened_at"]


def test_put_back_returns_the_bottle_to_the_cellar(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id, bottle_id = open_one(client)

    response = client.post(f"/api/bottles/{bottle_id}/put-back", headers=LAURO)

    assert response.status_code == 200
    assert response.json() == []
    wine = client.get(f"/api/wines/{wine_id}").json()
    assert (wine["bottle_count"], wine["opened_count"]) == (2, 0)


def test_finished_bottle_leaves_the_cellar_and_the_opened_tab(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id, bottle_id = open_one(client)

    response = client.post(f"/api/bottles/{bottle_id}/finish", headers=LAURO)

    assert response.status_code == 200
    assert opened(client) == []
    wine = client.get(f"/api/wines/{wine_id}").json()
    assert (wine["bottle_count"], wine["opened_count"]) == (1, 0)
    assert [b["id"] for b in wine["bottles"]] != [bottle_id]
    assert len(wine["bottles"]) == 1


def test_invalid_moves_are_rejected(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id = client.post("/api/wines", json=CHIANTI).json()["id"]
    in_cellar = client.get(f"/api/wines/{wine_id}").json()["bottles"][0]["id"]

    # A bottle still in the cellar can be neither finished nor put back.
    assert client.post(f"/api/bottles/{in_cellar}/finish").status_code == 409
    assert client.post(f"/api/bottles/{in_cellar}/put-back").status_code == 409
    # An opened bottle cannot be opened again.
    client.post(f"/api/bottles/{in_cellar}/open")
    assert client.post(f"/api/bottles/{in_cellar}/open").status_code == 409
    # A drunk bottle can be neither opened, put back nor finished again.
    client.post(f"/api/bottles/{in_cellar}/finish")
    for action in ("open", "put-back", "finish"):
        assert client.post(f"/api/bottles/{in_cellar}/{action}").status_code == 409
    # Unknown bottles and wines.
    assert client.post("/api/bottles/999/open").status_code == 404
    assert client.post("/api/wines/999/open").status_code == 404
    # Nothing changed by the rejected moves.
    wine = client.get(f"/api/wines/{wine_id}").json()
    assert (wine["bottle_count"], wine["opened_count"]) == (1, 0)


def test_opening_the_last_bottle_keeps_the_wine_with_none_in_the_cellar(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id, _ = open_one(client, CHIANTI | {"bottles": {"count": 1}})

    wine = client.get(f"/api/wines/{wine_id}").json()

    assert (wine["bottle_count"], wine["opened_count"]) == (0, 1)
    assert [w["id"] for w in client.get("/api/wines").json()] == [wine_id]
    assert client.post(f"/api/wines/{wine_id}/open").status_code == 409


def test_wine_with_all_bottles_drunk_is_kept_but_not_listed(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id, bottle_id = open_one(client, CHIANTI | {"bottles": {"count": 1}})

    client.post(f"/api/bottles/{bottle_id}/finish")

    assert client.get("/api/wines").json() == []
    assert client.get(f"/api/wines/{wine_id}").json()["bottle_count"] == 0


def test_bottle_states_survive_an_app_restart(tmp_path: Path) -> None:
    open_one(client_for(tmp_path))

    client = client_for(tmp_path)

    assert len(opened(client)) == 1
    assert client.get("/api/wines").json()[0]["bottle_count"] == 1


def test_duplicate_counts_only_bottles_in_the_cellar(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    open_one(client)

    duplicate = client.get(
        "/api/wines/duplicate",
        params={"producer": "Castello di Ama", "name": "Chianti Classico", "vintage": 2019},
    ).json()

    assert duplicate["bottle_count"] == 1


def test_every_move_is_recorded_as_an_event(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    _, bottle_id = open_one(client)
    client.post(f"/api/bottles/{bottle_id}/put-back", headers={"X-Remote-User-Display-Name": "Anna"})
    client.post(f"/api/bottles/{bottle_id}/open", headers=LAURO)
    client.post(f"/api/bottles/{bottle_id}/finish", headers=LAURO)

    # Nothing reads events yet (statistics, module 4), so look into the database file.
    with sqlite3.connect(tmp_path / "cellar.db") as conn:
        events = conn.execute(
            "SELECT bottle_id, type, by_user FROM event ORDER BY id"
        ).fetchall()

    assert events == [
        (bottle_id, "opened", "Lauro"),
        (bottle_id, "put_back", "Anna"),
        (bottle_id, "opened", "Lauro"),
        (bottle_id, "finished", "Lauro"),
    ]
