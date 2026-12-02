"""Seam: pairing over HTTP (module 3, #12), with Home Assistant's AI Task faked at the boundary."""

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from tests.fake_ha import FakeHomeAssistant
from tests.test_rack_photo import AS_ADMIN, client_for

PAIRING_TASK = "wine cellar pairing"
LAURO = {"X-Remote-User-Display-Name": "Lauro"}


def answer(*picks: tuple[str, str, str, str]) -> dict[str, str]:
    """The AI's flat answer: up to 3 picks of (wine, taste, why, rule); the rest empty."""
    data: dict[str, str] = {}
    for i in range(1, 4):
        wine, taste, why, rule = picks[i - 1] if i <= len(picks) else ("", "", "", "")
        data |= {f"pick{i}_wine": wine, f"pick{i}_taste": taste, f"pick{i}_why": why, f"pick{i}_rule": rule}
    return data


def add_wine(client: TestClient, producer: str, count: int = 1, **fields: Any) -> int:
    body = {"producer": producer, "type": "white", "bottles": {"count": count}} | fields
    return int(client.post("/api/wines", json=body).json()["id"])


def ask(
    client: TestClient, question: str = "Fisch mit Zitronenbutter", lang: str = "de", user: str = "Lauro"
) -> dict[str, Any]:
    headers = {"X-Remote-User-Display-Name": user}
    response = client.post("/api/pairing", json={"question": question, "lang": lang}, headers=headers)
    assert response.status_code == 200
    result: dict[str, Any] = response.json()
    return result


def test_pairing_suggests_wines_from_the_cellar_with_taste_why_and_rule(tmp_path: Path) -> None:
    ha = FakeHomeAssistant()
    client = client_for(tmp_path, ha)
    fendant = add_wine(client, "Chappaz", 2, name="Fendant", vintage=2022, country="Schweiz", region="Wallis")
    barolo = add_wine(client, "Conterno", type="red", name="Barolo")
    ha.task_answers[PAIRING_TASK] = answer(
        (str(fendant), "Frisch, Zitrus, leicht mineralisch", "Die Säure passt zur Zitronenbutter", "Säure zu Säure"),
    )

    result = ask(client)

    assert result["status"] == "ok"
    [pick] = result["picks"]
    assert (pick["wine_id"], pick["producer"], pick["name"], pick["vintage"]) == (fendant, "Chappaz", "Fendant", 2022)
    assert (pick["taste"], pick["why"], pick["rule"]) == (
        "Frisch, Zitrus, leicht mineralisch",
        "Die Säure passt zur Zitronenbutter",
        "Säure zu Säure",
    )
    assert pick["cellar"] == 2
    (call,) = ha.ai_calls(PAIRING_TASK)
    assert all(field["required"] for field in call["structure"].values())
    assert len(call["structure"]) == 12
    assert "Fisch mit Zitronenbutter" in call["instructions"]
    assert f"#{fendant}" in call["instructions"] and f"#{barolo}" in call["instructions"]
    assert "Lauro" not in call["instructions"]


def test_the_ai_learns_each_wines_drinking_window_and_this_year(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(task_answers={PAIRING_TASK: answer()})
    client = client_for(tmp_path, ha)
    wine_id = add_wine(client, "Palmer", type="red")
    with __import__("sqlite3").connect(tmp_path / "cellar.db") as conn:
        conn.execute("UPDATE wine SET drink_from = 2028, drink_until = 2045 WHERE id = ?", (wine_id,))

    ask(client)

    (call,) = ha.ai_calls(PAIRING_TASK)
    assert "2028–2045" in call["instructions"]
    assert str(__import__("datetime").date.today().year) in call["instructions"]


def test_open_bottles_are_not_offered_to_the_ai(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(task_answers={PAIRING_TASK: answer()})
    client = client_for(tmp_path, ha)
    only_open = add_wine(client, "Offen")
    client.post(f"/api/wines/{only_open}/open", headers=LAURO)
    in_cellar = add_wine(client, "Im Keller")

    ask(client)

    (call,) = ha.ai_calls(PAIRING_TASK)
    assert f"#{in_cellar}" in call["instructions"]
    assert f"#{only_open}" not in call["instructions"]


def test_unknown_or_repeated_wines_from_the_ai_are_dropped(tmp_path: Path) -> None:
    ha = FakeHomeAssistant()
    client = client_for(tmp_path, ha)
    first = add_wine(client, "Erster")
    second = add_wine(client, "Zweiter")
    ha.task_answers[PAIRING_TASK] = answer(
        ("#9999", "t", "w", "r"),  # not in the cellar
        (f"#{first}", "t1", "w1", "r1"),  # "#12" is read as 12
        (str(first), "t2", "w2", "r2"),  # the same wine again
    )
    assert [p["wine_id"] for p in ask(client)["picks"]] == [first]
    assert second  # in the cellar, just not picked


def test_no_fitting_wine_is_an_answer_too(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(task_answers={PAIRING_TASK: answer()})
    client = client_for(tmp_path, ha)
    add_wine(client, "Irgendwer")

    result = ask(client)

    assert (result["status"], result["picks"], result["detail"]) == ("ok", [], "")


def test_an_answer_with_only_unknown_wines_is_unusable(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(task_answers={PAIRING_TASK: answer(("Château Erfunden", "t", "w", "r"))})
    client = client_for(tmp_path, ha)
    add_wine(client, "Echt")

    result = ask(client)

    assert (result["status"], result["picks"]) == ("failed", [])


def test_an_empty_cellar_needs_no_ai_call(tmp_path: Path) -> None:
    ha = FakeHomeAssistant()
    client = client_for(tmp_path, ha)

    assert ask(client)["status"] == "empty"
    assert ha.ai_calls() == []


def test_each_pick_says_where_its_bottles_lie(tmp_path: Path) -> None:
    ha = FakeHomeAssistant()
    client = client_for(tmp_path, ha)
    wine_id = add_wine(client, "Gantenbein", 3, type="red")
    rack_id = int(client.post("/api/racks", json={"rows": 5, "per_row": 4}, headers=AS_ADMIN).json()["id"])
    bottles = [b["id"] for b in client.get(f"/api/wines/{wine_id}").json()["bottles"]]
    client.put(f"/api/bottles/{bottles[0]}/location", json={"rack_id": rack_id, "row": 2})
    client.put(f"/api/bottles/{bottles[1]}/location", json={"rack_id": rack_id, "row": 2})
    ha.task_answers[PAIRING_TASK] = answer((str(wine_id), "t", "w", "r"))

    [pick] = ask(client)["picks"]

    assert pick["places"] == [{"rack_id": rack_id, "rack": "A", "row": 2, "box_id": None, "box": None, "count": 2}]
    assert pick["not_placed"] == 1


def test_the_answer_language_follows_the_app(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(task_answers={PAIRING_TASK: answer()})
    client = client_for(tmp_path, ha)
    add_wine(client, "Any")

    ask(client, "fish with lemon butter", lang="en")
    ask(client, "Fisch", lang="de")

    english, german = ha.ai_calls(PAIRING_TASK)
    assert "in English" in english["instructions"]
    assert "in German" in german["instructions"] and "ss instead of ß" in german["instructions"]


def test_the_daily_ai_limit_applies(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(task_answers={PAIRING_TASK: answer()})
    client = client_for(tmp_path, ha, ai_daily_limit=1)
    add_wine(client, "Any")

    assert [ask(client)["status"], ask(client)["status"]] == ["ok", "limit"]


def test_without_an_ai_provider_pairing_is_unavailable(tmp_path: Path) -> None:
    client = client_for(tmp_path, supervisor_token=None)
    add_wine(client, "Any")

    assert ask(client)["status"] == "unavailable"


def test_an_empty_question_is_refused(tmp_path: Path) -> None:
    client = client_for(tmp_path)

    assert client.post("/api/pairing", json={"question": "  ", "lang": "de"}).status_code == 422


# History (#14): one shared list for the household, newest 50 kept.


def history(client: TestClient) -> list[dict[str, Any]]:
    response = client.get("/api/pairings")
    assert response.status_code == 200
    result: list[dict[str, Any]] = response.json()
    return result


def test_an_answer_is_saved_with_who_asked_and_can_be_shown_again_without_ai(tmp_path: Path) -> None:
    ha = FakeHomeAssistant()
    client = client_for(tmp_path, ha)
    wine_id = add_wine(client, "Chappaz", 2)
    ha.task_answers[PAIRING_TASK] = answer((str(wine_id), "Frisch", "Säure", "Säure zu Säure"))

    first = ask(client, "Lachs", user="Anna")
    [entry] = history(client)
    again = client.get(f"/api/pairings/{entry['id']}").json()

    assert first["id"] == entry["id"]
    assert (entry["question"], entry["asked_by"]) == ("Lachs", "Anna")
    assert entry["asked_at"]
    assert again["question"] == "Lachs"
    [pick] = again["picks"]
    assert (pick["wine_id"], pick["taste"], pick["why"], pick["rule"], pick["cellar"]) == (
        wine_id, "Frisch", "Säure", "Säure zu Säure", 2
    )
    assert len(ha.ai_calls(PAIRING_TASK)) == 1


def test_a_saved_answer_shows_the_cellar_as_it_is_now(tmp_path: Path) -> None:
    ha = FakeHomeAssistant()
    client = client_for(tmp_path, ha)
    wine_id = add_wine(client, "Einzeln", 1)
    ha.task_answers[PAIRING_TASK] = answer((str(wine_id), "t", "w", "r"))
    entry_id = ask(client)["id"]

    client.post(f"/api/wines/{wine_id}/open", headers=LAURO)
    [pick] = client.get(f"/api/pairings/{entry_id}").json()["picks"]

    assert pick["cellar"] == 0  # shown as "no longer in the cellar"
    assert pick["places"] == [] and pick["not_placed"] == 0


def test_a_deleted_wine_disappears_from_saved_answers(tmp_path: Path) -> None:
    ha = FakeHomeAssistant()
    client = client_for(tmp_path, ha)
    gone = add_wine(client, "Weg")
    stays = add_wine(client, "Bleibt")
    ha.task_answers[PAIRING_TASK] = answer((str(gone), "t", "w", "r"), (str(stays), "t", "w", "r"))
    entry_id = ask(client)["id"]

    client.delete(f"/api/wines/{gone}")

    assert [p["wine_id"] for p in client.get(f"/api/pairings/{entry_id}").json()["picks"]] == [stays]


def test_history_is_newest_first_and_shared_by_everyone(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(task_answers={PAIRING_TASK: answer()})
    client = client_for(tmp_path, ha)
    add_wine(client, "Any")

    ask(client, "Raclette", user="Lauro")
    ask(client, "Curry", user="Anna")

    assert [(e["question"], e["asked_by"]) for e in history(client)] == [("Curry", "Anna"), ("Raclette", "Lauro")]


def test_failures_limits_and_an_empty_cellar_are_not_saved(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(task_answers={PAIRING_TASK: answer(("Erfunden", "t", "w", "r"))})
    client = client_for(tmp_path, ha, ai_daily_limit=1)
    assert ask(client)["status"] == "empty"
    add_wine(client, "Any")

    failed, limited = ask(client), ask(client)

    assert (failed["status"], limited["status"]) == ("failed", "limit")
    assert failed["id"] is None and limited["id"] is None
    assert history(client) == []


def test_deleting_an_entry_removes_it_at_once(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(task_answers={PAIRING_TASK: answer()})
    client = client_for(tmp_path, ha)
    add_wine(client, "Any")
    keep, drop = ask(client, "A")["id"], ask(client, "B")["id"]

    assert client.delete(f"/api/pairings/{drop}").status_code == 204

    assert [e["id"] for e in history(client)] == [keep]
    assert client.get(f"/api/pairings/{drop}").status_code == 404
    assert client.delete(f"/api/pairings/{drop}").status_code == 404


def test_only_the_newest_50_answers_are_kept(tmp_path: Path) -> None:
    ha = FakeHomeAssistant(task_answers={PAIRING_TASK: answer()})
    client = client_for(tmp_path, ha, ai_daily_limit=100)
    add_wine(client, "Any")

    for n in range(52):
        ask(client, f"Frage {n}")

    questions = [e["question"] for e in history(client)]
    assert len(questions) == 50
    assert questions[0] == "Frage 51" and questions[-1] == "Frage 2"
