import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import study_storage  # noqa: E402
import api  # noqa: E402

NOTES = (
    "Plants make food using sunlight. Chlorophyll absorbs light energy. "
    "Water enters through the roots. Oxygen is released during photosynthesis. "
    "Glucose stores chemical energy. Carbon dioxide enters the leaves."
)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(study_storage, "DATABASE_PATH", tmp_path / "test.sqlite3")
    with TestClient(api.app) as test_client:
        yield test_client


def create(client, **overrides):
    data = {"subject": "Natural sciences", "topic": "Photosynthesis", "notes": NOTES}
    data.update(overrides)
    return client.post("/api/packs", data=data)


def test_create_list_get_delete(client):
    response = create(client)
    assert response.status_code == 201
    pack = response.json()
    assert "STUDY GUIDE: Photosynthesis" in pack["guide"]
    assert client.get("/api/packs").json()[0]["id"] == pack["id"]
    assert client.get(f"/api/packs/{pack['id']}").json()["topic"] == "Photosynthesis"
    assert client.delete(f"/api/packs/{pack['id']}").status_code == 204
    assert client.get(f"/api/packs/{pack['id']}").status_code == 404


def test_validation(client):
    assert create(client, topic=" ").status_code == 400
    assert create(client, notes=" ").status_code == 400


def test_quiz_and_flashcard_review(client):
    pack_id = create(client).json()["id"]
    quiz = client.post(f"/api/packs/{pack_id}/quiz")
    assert quiz.status_code == 200 and len(quiz.json()["questions"]) == 5

    cards = client.get(f"/api/packs/{pack_id}/flashcards").json()["due"]
    assert cards
    key = cards[0]["review_key"]
    client.post(f"/api/packs/{pack_id}/flashcards/review", json={"card_key": key, "remembered": True})
    remaining = client.get(f"/api/packs/{pack_id}/flashcards").json()["due"]
    assert key not in [c["review_key"] for c in remaining]


def test_progress(client):
    pack_id = create(client).json()["id"]
    empty = client.get(f"/api/packs/{pack_id}/progress").json()
    assert empty["quiz_best"] is None and empty["cards_reviewed"] == 0
    assert client.post(f"/api/packs/{pack_id}/quiz/attempts", json={"score": 9, "total": 5}).status_code == 400
    client.post(f"/api/packs/{pack_id}/quiz/attempts", json={"score": 4, "total": 5})
    key = client.get(f"/api/packs/{pack_id}/flashcards").json()["due"][0]["review_key"]
    client.post(f"/api/packs/{pack_id}/flashcards/review", json={"card_key": key, "remembered": True})
    progress = client.get(f"/api/packs/{pack_id}/progress").json()
    assert progress["quiz_best"] == 0.8
    assert progress["cards_reviewed"] == 1 and progress["cards_due"] == progress["cards_total"] - 1


def test_status_and_export(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert client.get("/api/status").json() == {"ai_enabled": False}
    pack_id = create(client, use_ai="true").json()["id"]
    assert client.get(f"/api/packs/{pack_id}").json()["use_ai"] == 0
    export = client.get(f"/api/packs/{pack_id}/flashcards/export")
    assert export.headers["content-type"].startswith("text/csv")
    assert export.text.count("\n") >= 1


def test_ai_path_with_fake_generator(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    cards = [{"front": f"Q{i}", "back": f"A{i}"} for i in range(3)]
    monkeypatch.setattr(api.ai_generator, "study_guide", lambda t, n: "AI GUIDE")
    monkeypatch.setattr(api.ai_generator, "flashcards", lambda n: cards)
    pack = create(client, use_ai="true").json()
    assert pack["guide"] == "AI GUIDE" and pack["use_ai"] == 1
    due = client.get(f"/api/packs/{pack['id']}/flashcards").json()["due"]
    assert [c["front"] for c in due] == ["Q0", "Q1", "Q2"]


def test_quiz_blanks_meaningful_terms(client):
    notes = (
        "Rome was founded in 753 BC. The Republic began in 509 BC. "
        "Caesar crossed the Rubicon in 49 BC. Augustus became emperor in 27 BC. "
        "The empire split in 395 AD."
    )
    pack_id = create(client, notes=notes).json()["id"]
    questions = client.post(f"/api/packs/{pack_id}/quiz").json()["questions"]
    assert len(questions) == 5
    for q in questions:
        assert "_____" in q["question"] and q["answer"] in q["choices"]
        assert len(set(q["choices"])) == 4 and q["answer"].isdigit()


def test_edit_pack_regenerates_and_keeps_progress(client):
    pack_id = create(client).json()["id"]
    key = client.get(f"/api/packs/{pack_id}/flashcards").json()["due"][0]["review_key"]
    client.post(f"/api/packs/{pack_id}/flashcards/review", json={"card_key": key, "remembered": True})

    new_notes = NOTES + " Stomata open to let gases pass."
    response = client.put(f"/api/packs/{pack_id}", json={"topic": "Plants", "notes": new_notes})
    assert response.status_code == 200
    pack = response.json()
    assert pack["topic"] == "Plants" and "Stomata" in pack["guide"]
    assert pack["subject"] == "Natural sciences"  # blank subject keeps the old one

    due = client.get(f"/api/packs/{pack_id}/flashcards").json()["due"]
    assert key not in [c["review_key"] for c in due]  # unchanged card keeps its progress
    assert client.put(f"/api/packs/{pack_id}", json={"topic": " ", "notes": "x"}).status_code == 400
    assert client.put("/api/packs/999", json={"topic": "a", "notes": "b"}).status_code == 404


LONG_NOTES = " ".join(
    f"Topic number {i} explains concept {i} with detail about energy and plants." for i in range(1, 21)
) + " Photosynthesis converts light energy into chemical energy inside plants."


def test_summary_is_short_and_pdf_valid(client):
    pack_id = create(client, notes=LONG_NOTES, topic="Plants – “energy”").json()["id"]
    points = client.get(f"/api/packs/{pack_id}/summary").json()["points"]
    assert 3 <= len(points) <= 6
    assert sum(len(p) for p in points) <= 900
    pdf = client.get(f"/api/packs/{pack_id}/summary.pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert client.get("/api/packs/999/summary.pdf").status_code == 404


MATH_JUNK = (
    "Determine the convergence or divergence of the following series using the integral test. "
    "a) \ufffd\ufffd =\u2212 1 25 1 n b) \ufffd\ufffd =1 1 n n c) \ufffd\ufffd =1 )(ln 1 2 n nn d) \ufffd\ufffd = + 1 )1( 22 n n n e) "
    "\ufffd\ufffd =1 ln 2 n n n f) \ufffd\ufffd =1 3 1 n g) \ufffd\ufffd = + 1 1 1 2 n n h) \ufffd\ufffd = + 1 12 n n n i) "
)


def test_garbled_math_is_filtered_and_warned(client):
    notes = (
        "A power series is a series of the form sum of c n times x to the power n. "
        "The radius of convergence tells where the series converges absolutely. "
        "The ratio test compares consecutive terms of a series. "
        "The root test uses the nth root of the terms. "
        "The integral test relates a series to an improper integral. "
    ) + MATH_JUNK * 3
    pack = create(client, notes=notes).json()
    assert "\ufffd" not in pack["guide"]
    points = client.get(f"/api/packs/{pack['id']}/summary").json()["points"]
    assert points and all("\ufffd" not in p and len(p) < 200 for p in points)
    junk_only = create(client, notes=MATH_JUNK * 6, topic="Junk").json()
    assert "warning" in client.get(f"/api/packs/{junk_only['id']}").json()
    clean = create(client, notes=NOTES, topic="Clean").json()
    assert "warning" not in client.get(f"/api/packs/{clean['id']}").json()


SERIES_NOTES = (
    "That topic is infinite series. In other words, if we multiply a divergent series by a constant "
    "it will still be divergent. (b) =4 1 n n In this case we start with the harmonic series. "
    "6 11 1 1 4 1 4 1 3 1 2 1 1 1 -= ++-= = = = = n n n n n n n n In this case we are subtracting "
    "a finite number from a divergent series. Example 18 Determine the radius of convergence for the "
    "following power series. a) n n n n xn )3(4 )1( 1 +- = b) n n n xn )84(2 1 - = c) - = 1 )6( n n n n x "
    "Solution a) n n n n xn )3(4 )1( 1 +- = Okay, we know that this power series will converge."
)


def test_equation_fragments_removed_from_sentences(client):
    pack = create(client, notes=SERIES_NOTES, topic="Series").json()
    summary = " ".join(client.get(f"/api/packs/{pack['id']}/summary").json()["points"])
    for junk in ("n n n", "xn", ")3(4", "1 1 1", "-="):
        assert junk not in summary and junk not in pack["guide"]
    assert "harmonic series" in pack["guide"]


def test_guide_pdf(client):
    pack_id = create(client).json()["id"]
    response = client.get(f"/api/packs/{pack_id}/guide.pdf")
    assert response.status_code == 200 and response.content.startswith(b"%PDF")
    assert "study_guide.pdf" in response.headers["content-disposition"]
    assert client.get("/api/packs/999/guide.pdf").status_code == 404


def test_missed_quiz_questions_become_flashcards(client):
    pack_id = create(client).json()["id"]
    before = client.get(f"/api/packs/{pack_id}/flashcards").json()["total"]
    missed = [{"front": "Fill in the blank: Plants make _____ using sunlight.", "back": "Plants make food using sunlight."}]
    body = {"score": 4, "total": 5, "missed": missed}
    assert client.post(f"/api/packs/{pack_id}/quiz/attempts", json=body).status_code == 204
    client.post(f"/api/packs/{pack_id}/quiz/attempts", json=body)  # duplicates are ignored
    cards = client.get(f"/api/packs/{pack_id}/flashcards").json()
    assert cards["total"] == before + 1
    assert missed[0]["front"] in [c["front"] for c in cards["due"]]


def test_pdf_page_furniture_removed():
    from document_reader import _strip_page_furniture
    facts = ["Plants make food using sunlight.", "Roots absorb water from the soil.", "Leaves exchange gases through stomata.", "Chlorophyll gives plants their green colour."]
    pages = [f"{facts[n - 1]} A longer explanation follows here for page {n} of the plants notes.\nMade with Xodo PDF Reader and Editor\n{n}" for n in range(1, 5)]
    text = _strip_page_furniture(pages)
    assert "Xodo" not in text and "plants" in text
    assert not any(line.strip().isdigit() for line in text.splitlines())


STRUCTURED_NOTES = (
    "Photosynthesis is the process plants use to make food from sunlight. "
    "Chlorophyll is the green pigment that absorbs light energy. "
    "Water enters through the roots and travels to the leaves. "
    "Carbon dioxide enters through the stomata. Oxygen is released as a by-product. "
    "The light reactions happen in the thylakoids. "
    "The process was first described in 1779 by Jan Ingenhousz."
)


def test_guide_is_sectioned(client):
    guide = create(client, notes=STRUCTURED_NOTES, topic="Photosynthesis").json()["guide"]
    order = [guide.index(h) for h in ("OVERVIEW", "KEY TERMS", "KEY POINTS", "NUMBERS AND DATES", "TEST YOURSELF")]
    assert order == sorted(order)
    assert "- Chlorophyll: the green pigment that absorbs light energy." in guide
    assert "- The process was first described in 1779 by Jan Ingenhousz." in guide
    assert "1. What is Photosynthesis?" in guide
