"""Seam: rating a Bottle over HTTP (module 4, #17), real SQLite in a temp folder."""

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from tests.test_open_bottles import CHIANTI, LAURO, client_for, open_one

ANNA = {"X-Remote-User-Display-Name": "Anna"}


def rate(client: TestClient, bottle_id: int, rating: int | None, note: str = "", headers: Any = ANNA) -> Any:
    return client.put(f"/api/bottles/{bottle_id}/rating", json={"rating": rating, "note": note}, headers=headers)


def test_an_open_bottle_gets_stars_a_note_and_who_rated(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    _, bottle_id = open_one(client)

    response = rate(client, bottle_id, 4, "  Schön rund, noch jung  ")

    assert response.status_code == 200
    saved = response.json()
    assert (saved["bottle_id"], saved["rating"], saved["note"], saved["rated_by"]) == (
        bottle_id, 4, "Schön rund, noch jung", "Anna"
    )
    assert saved["rated_at"]
    [listed] = client.get("/api/bottles/opened").json()
    assert (listed["rating"], listed["rating_note"], listed["rated_by"]) == (4, "Schön rund, noch jung", "Anna")


def test_the_rating_stays_when_the_bottle_is_finished_and_can_still_change(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    _, bottle_id = open_one(client)
    rate(client, bottle_id, 3)
    client.post(f"/api/bottles/{bottle_id}/finish", headers=LAURO)

    [drunk] = client.get("/api/bottles/drunk").json()
    assert drunk["rating"] == 3

    assert rate(client, bottle_id, 5, headers=LAURO).status_code == 200
    [drunk] = client.get("/api/bottles/drunk").json()
    assert (drunk["rating"], drunk["rated_by"]) == (5, "Lauro")


def test_the_last_rating_counts_one_per_bottle(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    _, bottle_id = open_one(client)

    rate(client, bottle_id, 2, "zu jung", headers=LAURO)
    rate(client, bottle_id, 4, headers=ANNA)

    [listed] = client.get("/api/bottles/opened").json()
    assert (listed["rating"], listed["rating_note"], listed["rated_by"]) == (4, "", "Anna")


def test_a_rating_can_be_removed(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    _, bottle_id = open_one(client)
    rate(client, bottle_id, 4, "gut")

    removed = rate(client, bottle_id, None).json()

    assert (removed["rating"], removed["note"], removed["rated_by"], removed["rated_at"]) == (None, "", "", None)
    [listed] = client.get("/api/bottles/opened").json()
    assert listed["rating"] is None


def test_a_bottle_still_in_the_cellar_cannot_be_rated(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id = client.post("/api/wines", json=CHIANTI).json()["id"]
    bottle_id = client.get(f"/api/wines/{wine_id}").json()["bottles"][0]["id"]

    assert rate(client, bottle_id, 4).status_code == 409
    assert rate(client, 9999, 4).status_code == 404


def test_only_one_to_five_stars_and_a_short_note(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    _, bottle_id = open_one(client)

    assert rate(client, bottle_id, 0).status_code == 422
    assert rate(client, bottle_id, 6).status_code == 422
    assert rate(client, bottle_id, 4, "x" * 301).status_code == 422


def test_the_wine_page_shows_its_average_and_each_rating_newest_first(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id = client.post("/api/wines", json=CHIANTI).json()["id"]  # 2 bottles
    client.post(f"/api/wines/{wine_id}/open", headers=LAURO)
    client.post(f"/api/wines/{wine_id}/open", headers=LAURO)
    first, second = sorted(b["id"] for b in client.get("/api/bottles/opened").json())
    rate(client, first, 3, "noch jung", headers=LAURO)
    client.post(f"/api/bottles/{first}/finish", headers=LAURO)
    rate(client, second, 4, headers=ANNA)

    wine = client.get(f"/api/wines/{wine_id}").json()

    assert wine["rating_avg"] == 3.5
    assert [(r["bottle_id"], r["rating"], r["note"], r["rated_by"]) for r in wine["ratings"]] == [
        (second, 4, "", "Anna"),
        (first, 3, "noch jung", "Lauro"),
    ]
    assert all(r["rated_at"] for r in wine["ratings"])


def test_a_wine_without_ratings_has_no_average(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id = client.post("/api/wines", json=CHIANTI).json()["id"]

    wine = client.get(f"/api/wines/{wine_id}").json()

    assert (wine["rating_avg"], wine["ratings"]) == (None, [])
