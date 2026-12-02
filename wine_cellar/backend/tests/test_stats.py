"""Seam: the Statistik tab's HTTP API (#9), real SQLite in a temp folder."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from tests.test_open_bottles import LAURO, client_for

FENDANT: dict[str, Any] = {
    "producer": "Chappaz",
    "name": "Fendant",
    "vintage": 2022,
    "type": "white",
    "country": "Schweiz",
    "region": "Wallis",
    "bottles": {"count": 3, "size_ml": 750},
}
BAROLO: dict[str, Any] = {
    "producer": "Conterno",
    "name": "Barolo",
    "vintage": 2016,
    "type": "red",
    "country": "Italien",
    "region": "Piemont",
    "bottles": {"count": 2, "size_ml": 750},
}


def stats(client: TestClient) -> dict[str, Any]:
    response = client.get("/api/stats")
    assert response.status_code == 200
    result: dict[str, Any] = response.json()
    return result


def test_an_empty_cellar_has_no_stats(tmp_path: Path) -> None:
    assert stats(client_for(tmp_path)) == {"stock": [], "timeline": []}


def test_stock_counts_bottles_in_the_cellar_and_opened_per_wine(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    fendant = client.post("/api/wines", json=FENDANT).json()["id"]
    client.post("/api/wines", json=BAROLO)
    client.post(f"/api/wines/{fendant}/open", headers=LAURO)

    stock = {row["producer"]: row for row in stats(client)["stock"]}

    assert (stock["Chappaz"]["cellar"], stock["Chappaz"]["opened"]) == (2, 1)
    assert (stock["Chappaz"]["country"], stock["Chappaz"]["region"]) == ("Schweiz", "Wallis")
    assert (stock["Conterno"]["cellar"], stock["Conterno"]["opened"], stock["Conterno"]["vintage"]) == (2, 0, 2016)


def test_drunk_bottles_leave_the_stock_and_count_as_finished_this_month(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id = client.post("/api/wines", json=FENDANT).json()["id"]
    client.post(f"/api/wines/{wine_id}/open", headers=LAURO)
    bottle_id = client.get("/api/bottles/opened").json()[0]["id"]
    client.post(f"/api/bottles/{bottle_id}/finish", headers=LAURO)

    result = stats(client)

    [row] = result["stock"]
    assert (row["cellar"], row["opened"]) == (2, 0)
    month = datetime.now(UTC).strftime("%Y-%m")
    assert result["timeline"] == [
        {"month": month, "type": "white", "country": "Schweiz", "added": 3, "finished": 1}
    ]


def test_a_wine_drunk_completely_has_no_stock_row(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine = {**BAROLO, "bottles": {"count": 1, "size_ml": 750}}
    wine_id = client.post("/api/wines", json=wine).json()["id"]
    client.post(f"/api/wines/{wine_id}/open", headers=LAURO)
    bottle_id = client.get("/api/bottles/opened").json()[0]["id"]
    client.post(f"/api/bottles/{bottle_id}/finish", headers=LAURO)

    assert stats(client)["stock"] == []


def test_stock_carries_the_paid_price_and_the_ai_price_estimate(tmp_path: Path) -> None:
    """For the cellar value (#19): the price paid per bottle, else the middle of the AI's range."""
    client = client_for(tmp_path)
    client.post("/api/wines", json={**FENDANT, "price": 24.5})
    estimate_only = {**BAROLO, "profile": {"profile": {"price_chf": {"low": 30, "high": 50}}}}
    client.post("/api/wines", json=estimate_only)
    client.post("/api/wines", json={"producer": "Unbekannt", "type": "red", "bottles": {"count": 1}})

    stock = {row["producer"]: row for row in stats(client)["stock"]}

    assert (stock["Chappaz"]["price"], stock["Chappaz"]["price_estimate"]) == (24.5, None)
    assert (stock["Conterno"]["price"], stock["Conterno"]["price_estimate"]) == (None, 40.0)
    assert (stock["Unbekannt"]["price"], stock["Unbekannt"]["price_estimate"]) == (None, None)
