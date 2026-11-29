"""Seam: the cellar layout HTTP API (Racks and Boxes, admins only), real SQLite in a temp folder."""

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.main import Settings, create_app

ADMIN, KID = "user-admin-1", "user-kid-2"
AS_ADMIN = {"X-Remote-User-Id": ADMIN}
AS_KID = {"X-Remote-User-Id": KID}

BAROLO: dict[str, Any] = {
    "producer": "Vietti",
    "name": "Barolo Castiglione",
    "vintage": 2018,
    "type": "red",
    "bottles": {"count": 6, "size_ml": 750},
}


async def only_admin_is_admin(user_id: str | None) -> bool:
    return user_id == ADMIN


def client_for(tmp_path: Path) -> TestClient:
    settings = Settings(version="0", static_dir=tmp_path / "static", db_path=tmp_path / "cellar.db")
    return TestClient(create_app(settings, admin_check=only_admin_is_admin))


def test_admin_sets_up_two_racks_and_a_box_that_the_cellar_view_shows(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id = client.post("/api/wines", json=BAROLO).json()["id"]

    a = client.post("/api/racks", json={"rows": 13, "per_row": 8}, headers=AS_ADMIN)
    b = client.post("/api/racks", json={"rows": 13, "per_row": 8}, headers=AS_ADMIN)
    box = client.post(
        "/api/boxes", json={"name": "Barolo", "wine_id": wine_id, "capacity": 6}, headers=AS_ADMIN
    )

    assert (a.status_code, b.status_code, box.status_code) == (201, 201, 201)
    cellar = client.get("/api/cellar").json()
    assert [(r["name"], r["rows"], r["per_row"]) for r in cellar["racks"]] == [
        ("A", 13, 8),
        ("B", 13, 8),
    ]
    assert len(cellar["racks"][0]["bottles"]) == 13  # one list of Bottles per Row
    [shown] = cellar["boxes"]
    assert (shown["name"], shown["capacity"], shown["wine_id"], shown["type"]) == (
        "Barolo",
        6,
        wine_id,
        "red",
    )
    assert shown["bottles"] == []
    assert len(cellar["not_placed"]) == 6  # captured Bottles start without a place


def test_only_admins_may_change_the_layout(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id = client.post("/api/wines", json=BAROLO).json()["id"]
    rack = {"name": "A", "rows": 13, "per_row": 8}
    box = {"name": "Barolo", "wine_id": wine_id, "capacity": 6}

    assert client.post("/api/racks", json=rack, headers=AS_KID).status_code == 403
    assert client.post("/api/boxes", json=box, headers=AS_KID).status_code == 403
    rack_id = client.post("/api/racks", json=rack, headers=AS_ADMIN).json()["id"]
    box_id = client.post("/api/boxes", json=box, headers=AS_ADMIN).json()["id"]
    assert client.put(f"/api/racks/{rack_id}", json=rack, headers=AS_KID).status_code == 403
    assert client.delete(f"/api/racks/{rack_id}", headers=AS_KID).status_code == 403
    assert client.put(f"/api/boxes/{box_id}", json=box, headers=AS_KID).status_code == 403
    assert client.delete(f"/api/boxes/{box_id}", headers=AS_KID).status_code == 403
    order = {"ids": [rack_id]}
    assert client.put("/api/racks/order", json=order, headers=AS_KID).status_code == 403
    # Everyone may look at the cellar.
    assert client.get("/api/cellar", headers=AS_KID).status_code == 200


def placed_rack(client: TestClient, rows: int, per_row: int) -> tuple[int, list[int]]:
    """A Rack with three Bottles: two in Row 2, one in Row 5. Returns (rack id, bottle ids)."""
    wine_id = client.post("/api/wines", json=BAROLO).json()["id"]
    bottles = [b["id"] for b in client.get(f"/api/wines/{wine_id}").json()["bottles"]][:3]
    rack_id = client.post(
        "/api/racks", json={"rows": rows, "per_row": per_row}, headers=AS_ADMIN
    ).json()["id"]
    for bottle_id, row in zip(bottles, (2, 2, 5)):
        where = {"rack_id": rack_id, "row": row}
        assert client.put(f"/api/bottles/{bottle_id}/location", json=where).status_code == 200
    return rack_id, bottles


def test_a_rack_with_bottles_cannot_be_deleted(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    rack_id, bottles = placed_rack(client, rows=13, per_row=8)

    refused = client.delete(f"/api/racks/{rack_id}", headers=AS_ADMIN)

    assert (refused.status_code, refused.json()["detail"]) == (409, "rack_not_empty")
    for bottle_id in bottles:
        client.put(f"/api/bottles/{bottle_id}/location", json={})
    assert client.delete(f"/api/racks/{rack_id}", headers=AS_ADMIN).status_code == 204
    assert client.get("/api/cellar").json()["racks"] == []


def test_a_rack_shrinks_only_where_no_bottle_would_be_left_out(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    rack_id, _ = placed_rack(client, rows=13, per_row=8)

    def resize(rows: int, per_row: int) -> tuple[int, str | None]:
        change = {"name": "A", "rows": rows, "per_row": per_row}
        response = client.put(f"/api/racks/{rack_id}", json=change, headers=AS_ADMIN)
        return response.status_code, response.json().get("detail")

    assert resize(4, 8) == (409, "rack_rows_in_use")  # Row 5 holds a Bottle
    assert resize(13, 1) == (409, "rack_rows_overfull")  # Row 2 holds two
    assert resize(5, 2)[0] == 200
    assert resize(20, 10)[0] == 200  # growing is always fine
    [shown] = client.get("/api/cellar").json()["racks"]
    assert (shown["rows"], shown["per_row"]) == (20, 10)


def test_a_box_with_bottles_cannot_be_deleted_or_given_another_wine(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id = client.post("/api/wines", json=BAROLO).json()["id"]
    other = client.post("/api/wines", json=BAROLO | {"vintage": 2019}).json()["id"]
    first, second = [b["id"] for b in client.get(f"/api/wines/{wine_id}").json()["bottles"]][:2]
    body = {"name": "Barolo", "wine_id": wine_id, "capacity": 6}
    box_id = client.post("/api/boxes", json=body, headers=AS_ADMIN).json()["id"]
    for bottle_id in (first, second):
        client.put(f"/api/bottles/{bottle_id}/location", json={"box_id": box_id})

    def change(**fields: Any) -> tuple[int, str | None]:
        response = client.put(f"/api/boxes/{box_id}", json=body | fields, headers=AS_ADMIN)
        return response.status_code, response.json().get("detail")

    deleted = client.delete(f"/api/boxes/{box_id}", headers=AS_ADMIN)
    assert (deleted.status_code, deleted.json()["detail"]) == (409, "box_not_empty")
    assert change(wine_id=other) == (409, "box_not_empty")
    assert change(capacity=1) == (409, "box_too_small")
    assert change(name="Barolo 2018", capacity=2)[0] == 200
    [shown] = client.get("/api/cellar").json()["boxes"]
    assert (shown["name"], shown["capacity"], len(shown["bottles"])) == ("Barolo 2018", 2, 2)


def test_racks_and_boxes_keep_the_order_they_are_given(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    ids = [
        client.post("/api/racks", json={"rows": 2, "per_row": 2}, headers=AS_ADMIN).json()["id"]
        for _ in range(3)
    ]

    reordered = client.put("/api/racks/order", json={"ids": ids[::-1]}, headers=AS_ADMIN)

    assert reordered.status_code == 200
    assert [r["name"] for r in client.get("/api/cellar").json()["racks"]] == ["C", "B", "A"]


def test_rack_names_are_unique_whatever_their_case(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    size = {"rows": 2, "per_row": 2}

    def rack(name: str | None = None, rack_id: int | None = None) -> tuple[int, Any]:
        body = size | ({"name": name} if name else {})
        if rack_id is None:
            response = client.post("/api/racks", json=body, headers=AS_ADMIN)
        else:
            response = client.put(f"/api/racks/{rack_id}", json=body, headers=AS_ADMIN)
        return response.status_code, response.json()

    rack("Weisse")
    other = rack("Rote")[1]["id"]

    assert rack("weisse") == (409, {"detail": "rack_name_taken"})
    assert rack("WEISSE", other) == (409, {"detail": "rack_name_taken"})
    assert rack("rote", other)[0] == 200  # its own name in another case is fine
    assert rack("a")[0] == 201
    assert rack()[1]["name"] == "B"  # "a" already takes the letter A
    names = [r["name"] for r in client.get("/api/cellar").json()["racks"]]
    assert names == ["Weisse", "rote", "a", "B"]


def test_box_names_are_unique_whatever_their_case(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    wine_id = client.post("/api/wines", json=BAROLO).json()["id"]
    body = {"name": "Barolo", "wine_id": wine_id, "capacity": 6}
    client.post("/api/boxes", json=body, headers=AS_ADMIN)
    other = client.post("/api/boxes", json=body | {"name": "Kiste 2"}, headers=AS_ADMIN).json()

    twin = client.post("/api/boxes", json=body | {"name": "BAROLO"}, headers=AS_ADMIN)
    renamed = client.put(
        f"/api/boxes/{other['id']}", json=body | {"name": "barolo"}, headers=AS_ADMIN
    )

    assert (twin.status_code, twin.json()["detail"]) == (409, "box_name_taken")
    assert (renamed.status_code, renamed.json()["detail"]) == (409, "box_name_taken")
