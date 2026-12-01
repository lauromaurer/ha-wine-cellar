"""Seam: the Drunk tab's HTTP API (finished Bottles), real SQLite in a temp folder."""

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from tests.test_open_bottles import CHIANTI, LAURO, client_for, open_one

BAROLO: dict[str, Any] = {
    "producer": "Borgogno",
    "name": "Barolo",
    "vintage": 2017,
    "type": "red",
    "bottles": {"count": 1, "size_ml": 1500},
}


def drunk(client: TestClient) -> list[dict[str, Any]]:
    response = client.get("/api/bottles/drunk")
    assert response.status_code == 200
    result: list[dict[str, Any]] = response.json()
    return result


def test_drunk_tab_is_empty_until_a_bottle_is_finished(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    open_one(client)

    assert drunk(client) == []


def test_finished_bottle_is_listed_with_its_wine_and_who_finished_it(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id, bottle_id = open_one(client)
    client.post(f"/api/bottles/{bottle_id}/finish", headers={"X-Remote-User-Display-Name": "Anna"})

    [bottle] = drunk(client)

    assert (bottle["id"], bottle["wine_id"]) == (bottle_id, wine_id)
    assert (bottle["producer"], bottle["name"], bottle["vintage"], bottle["type"]) == (
        CHIANTI["producer"],
        CHIANTI["name"],
        CHIANTI["vintage"],
        "red",
    )
    assert bottle["size_ml"] == 750
    assert bottle["finished_by"] == "Anna"
    assert bottle["finished_at"]
    assert bottle["label_url"] is None


def test_drunk_bottles_are_listed_newest_first(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    _, first = open_one(client)
    client.post(f"/api/bottles/{first}/finish", headers=LAURO)
    _, second = open_one(client, BAROLO)
    client.post(f"/api/bottles/{second}/finish", headers=LAURO)

    assert [b["id"] for b in drunk(client)] == [second, first]


def test_opened_and_drunk_bottles_carry_country_and_region_for_the_filters(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine = {**CHIANTI, "country": "Italien", "region": "Toskana"}
    _, first = open_one(client, wine)
    _, second = open_one(client, wine)
    client.post(f"/api/bottles/{first}/finish", headers=LAURO)

    [still_open] = client.get("/api/bottles/opened").json()
    [finished] = drunk(client)

    assert still_open["id"] == second
    assert (still_open["country"], still_open["region"]) == ("Italien", "Toskana")
    assert (finished["country"], finished["region"]) == ("Italien", "Toskana")
