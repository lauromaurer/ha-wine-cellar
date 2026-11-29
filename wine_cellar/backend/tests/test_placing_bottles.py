"""Seam: where Bottles lie (Rack + Row, Box or not placed), through the HTTP API, real SQLite."""

import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import Settings, create_app

AS_ADMIN = {"X-Remote-User-Id": "admin"}


async def only_admin_is_admin(user_id: str | None) -> bool:
    return user_id == "admin"


def client_for(tmp_path: Path) -> TestClient:
    settings = Settings(version="0", static_dir=tmp_path / "static", db_path=tmp_path / "cellar.db")
    return TestClient(create_app(settings, admin_check=only_admin_is_admin))


def wine(client: TestClient, producer: str, count: int, type: str = "red") -> list[int]:
    """Capture a Wine with `count` Bottles; returns the Bottle ids."""
    body = {"producer": producer, "type": type, "bottles": {"count": count}}
    wine_id = client.post("/api/wines", json=body).json()["id"]
    return [b["id"] for b in client.get(f"/api/wines/{wine_id}").json()["bottles"]]


def wine_id_of(client: TestClient, bottle_id: int) -> int:
    cellar = client.get("/api/cellar").json()
    every = [b for b in cellar["not_placed"]]
    every += [b for r in cellar["racks"] for row in r["bottles"] for b in row]
    every += [b for x in cellar["boxes"] for b in x["bottles"]]
    return int(next(b["wine_id"] for b in every if b["id"] == bottle_id))


def rack(client: TestClient, rows: int = 13, per_row: int = 8) -> int:
    response = client.post("/api/racks", json={"rows": rows, "per_row": per_row}, headers=AS_ADMIN)
    return int(response.json()["id"])


def box(client: TestClient, wine_id: int, capacity: int = 6) -> int:
    body = {"name": "Kiste", "wine_id": wine_id, "capacity": capacity}
    return int(client.post("/api/boxes", json=body, headers=AS_ADMIN).json()["id"])


def place(client: TestClient, bottle_id: int, **where: Any) -> int:
    return client.put(f"/api/bottles/{bottle_id}/location", json=where).status_code


def row_ids(client: TestClient, rack_index: int, row: int) -> list[int]:
    racks = client.get("/api/cellar").json()["racks"]
    return [b["id"] for b in racks[rack_index]["bottles"][row - 1]]


def test_a_placed_bottle_fills_its_row_in_the_cellar_view(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    first, second = wine(client, "Vietti", 2)
    rack_id = rack(client)

    assert place(client, first, rack_id=rack_id, row=5) == 200

    assert row_ids(client, 0, 5) == [first]
    assert [b["id"] for b in client.get("/api/cellar").json()["not_placed"]] == [second]


def test_a_full_row_takes_no_further_bottle(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    *eight, ninth = wine(client, "Vietti", 9)
    rack_id = rack(client, per_row=8)
    for bottle_id in eight:
        assert place(client, bottle_id, rack_id=rack_id, row=1) == 200

    response = client.put(f"/api/bottles/{ninth}/location", json={"rack_id": rack_id, "row": 1})

    assert response.status_code == 409
    assert response.json()["detail"] == "row_full"
    assert len(row_ids(client, 0, 1)) == 8


def test_rows_outside_the_rack_and_unknown_places_are_refused(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    [bottle] = wine(client, "Vietti", 1)
    rack_id = rack(client, rows=13)

    assert place(client, bottle, rack_id=rack_id, row=14) == 422
    assert place(client, bottle, rack_id=rack_id, row=0) == 422
    assert place(client, bottle, rack_id=999, row=1) == 404
    assert place(client, bottle, box_id=999) == 404
    assert place(client, 999, rack_id=rack_id, row=1) == 404
    assert place(client, bottle, rack_id=rack_id, row=1, box_id=1) == 422


def test_a_box_holds_only_its_own_wine_and_only_up_to_its_capacity(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    barolo = wine(client, "Vietti", 3)
    [chianti] = wine(client, "Castello di Ama", 1)
    box_id = box(client, wine_id_of(client, barolo[0]), capacity=2)

    assert place(client, barolo[0], box_id=box_id) == 200
    assert place(client, barolo[1], box_id=box_id) == 200
    full = client.put(f"/api/bottles/{barolo[2]}/location", json={"box_id": box_id})
    other = client.put(f"/api/bottles/{chianti}/location", json={"box_id": box_id})

    assert (full.status_code, full.json()["detail"]) == (409, "box_full")
    assert (other.status_code, other.json()["detail"]) == (409, "box_other_wine")
    [shown] = client.get("/api/cellar").json()["boxes"]
    assert sorted(b["id"] for b in shown["bottles"]) == sorted(barolo[:2])


def test_moving_a_bottle_frees_its_old_place(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    barolo = wine(client, "Vietti", 2)
    rack_id = rack(client, per_row=1)
    box_id = box(client, wine_id_of(client, barolo[0]))
    place(client, barolo[0], rack_id=rack_id, row=3)

    # Moving within its own (full) row is fine; to another row, into a box, and out again too.
    assert place(client, barolo[0], rack_id=rack_id, row=3) == 200
    assert place(client, barolo[0], rack_id=rack_id, row=4) == 200
    assert place(client, barolo[1], rack_id=rack_id, row=3) == 200  # row 3 is free again
    assert place(client, barolo[0], box_id=box_id) == 200
    assert row_ids(client, 0, 4) == []
    assert place(client, barolo[0]) == 200  # no place: back to "not placed"
    cellar = client.get("/api/cellar").json()
    assert [b["id"] for b in cellar["not_placed"]] == [barolo[0]]
    assert cellar["boxes"][0]["bottles"] == []


def test_wine_detail_shows_where_each_bottle_lies(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    first, second = wine(client, "Vietti", 2)
    rack_id = rack(client)
    place(client, first, rack_id=rack_id, row=5)

    detail = client.get(f"/api/wines/{wine_id_of(client, first)}").json()

    where = {b["id"]: (b["rack_name"], b["rack_row"], b["box_name"]) for b in detail["bottles"]}
    assert where == {first: ("A", 5, None), second: (None, None, None)}


def test_opening_frees_the_place_and_put_back_returns_the_bottle_there(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    [bottle] = wine(client, "Vietti", 1)
    rack_id = rack(client)
    place(client, bottle, rack_id=rack_id, row=5)

    assert client.post(f"/api/bottles/{bottle}/open").status_code == 200
    assert row_ids(client, 0, 5) == []
    assert client.post(f"/api/bottles/{bottle}/put-back").status_code == 200

    assert row_ids(client, 0, 5) == [bottle]


def test_put_back_leaves_the_bottle_not_placed_when_its_place_is_taken(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    barolo = wine(client, "Vietti", 3)
    rack_id = rack(client, per_row=1)
    box_id = box(client, wine_id_of(client, barolo[0]), capacity=1)
    place(client, barolo[0], rack_id=rack_id, row=1)
    place(client, barolo[1], box_id=box_id)
    for bottle_id in barolo[:2]:
        client.post(f"/api/bottles/{bottle_id}/open")

    place(client, barolo[2], rack_id=rack_id, row=1)  # takes the freed row meanwhile
    for bottle_id in barolo[:2]:
        assert client.post(f"/api/bottles/{bottle_id}/put-back").status_code == 200

    cellar = client.get("/api/cellar").json()
    assert row_ids(client, 0, 1) == [barolo[2]]
    assert [b["id"] for b in cellar["boxes"][0]["bottles"]] == [barolo[1]]  # the box was free
    assert [b["id"] for b in cellar["not_placed"]] == [barolo[0]]


def test_put_back_after_the_rack_was_deleted_leaves_the_bottle_not_placed(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    [bottle] = wine(client, "Vietti", 1)
    rack_id = rack(client)
    place(client, bottle, rack_id=rack_id, row=5)
    client.post(f"/api/bottles/{bottle}/open")
    assert client.delete(f"/api/racks/{rack_id}", headers=AS_ADMIN).status_code == 204

    assert client.post(f"/api/bottles/{bottle}/put-back").status_code == 200

    assert [b["id"] for b in client.get("/api/cellar").json()["not_placed"]] == [bottle]


def test_a_finished_bottle_forgets_its_place(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    [bottle] = wine(client, "Vietti", 1)
    rack_id = rack(client)
    place(client, bottle, rack_id=rack_id, row=5)
    client.post(f"/api/bottles/{bottle}/open")

    assert client.post(f"/api/bottles/{bottle}/finish").status_code == 200

    assert row_ids(client, 0, 5) == []
    assert client.delete(f"/api/racks/{rack_id}", headers=AS_ADMIN).status_code == 204


def test_opening_a_wine_from_its_detail_frees_the_place_of_the_opened_bottle(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    [bottle] = wine(client, "Vietti", 1)
    rack_id = rack(client)
    place(client, bottle, rack_id=rack_id, row=2)

    assert client.post(f"/api/wines/{wine_id_of(client, bottle)}/open").status_code == 200

    assert row_ids(client, 0, 2) == []
    refused = client.put(f"/api/bottles/{bottle}/location", json={"rack_id": rack_id, "row": 2})
    assert (refused.status_code, refused.json()["detail"]) == (409, "bottle_not_in_cellar")


def other_device_just_before(
    monkeypatch: pytest.MonkeyPatch, db_path: Path, statement: str, sql: str, params: tuple[Any, ...]
) -> None:
    """Stand in for a second device: commit `sql` right before the app runs `statement`.

    Every app connection gets a trace callback; the first statement that starts with
    `statement` makes a second connection commit its change first.
    """
    real_connect = sqlite3.connect
    done = False

    def connect(*args: Any, **kwargs: Any) -> sqlite3.Connection:
        conn: sqlite3.Connection = real_connect(*args, **kwargs)

        def trace(executed: str) -> None:
            nonlocal done
            if not done and executed.lstrip().startswith(statement):
                done = True
                other = real_connect(db_path)
                other.execute(sql, params)
                other.commit()
                other.close()

        conn.set_trace_callback(trace)
        return conn

    monkeypatch.setattr(sqlite3, "connect", connect)


def test_a_rack_shrunk_while_placing_refuses_the_row_instead_of_failing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = client_for(tmp_path)
    [bottle] = wine(client, "Vietti", 1)
    rack_id = rack(client, rows=13)
    shrink = "UPDATE rack SET rows = 5 WHERE id = ?"
    other_device_just_before(monkeypatch, tmp_path / "cellar.db", "UPDATE bottle", shrink, (rack_id,))

    response = client.put(f"/api/bottles/{bottle}/location", json={"rack_id": rack_id, "row": 10})

    assert (response.status_code, response.json()["detail"]) == (422, "row_outside_rack")
    assert [b["id"] for b in client.get("/api/cellar").json()["not_placed"]] == [bottle]


def test_a_bottle_placed_while_the_rack_shrinks_keeps_the_rack_from_shrinking(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = client_for(tmp_path)
    [bottle] = wine(client, "Vietti", 1)
    rack_id = rack(client, rows=13)
    put = "UPDATE bottle SET rack_id = ?, rack_row = 10 WHERE id = ?"
    other_device_just_before(monkeypatch, tmp_path / "cellar.db", "UPDATE rack", put, (rack_id, bottle))

    response = client.put(
        f"/api/racks/{rack_id}", json={"name": "A", "rows": 5, "per_row": 8}, headers=AS_ADMIN
    )

    assert (response.status_code, response.json()["detail"]) == (409, "rack_rows_in_use")
    assert row_ids(client, 0, 10) == [bottle]
