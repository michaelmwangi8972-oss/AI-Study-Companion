"""HTTP API for the AI Study Companion. The frontend talks to this over JSON."""

import csv
import hashlib
import io
import tempfile
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import ai_generator
from document_reader import extract_document_text
from flashcard_generator import generate_flashcards
from quiz_generator import QUESTION_COUNT, generate_quiz_questions
from study_guide import generate_study_guide, readability
from summary import build_guide_pdf, build_pdf, summarize
from study_storage import (
    delete_study_pack,
    get_flashcard_reviews,
    get_generated,
    get_study_pack,
    initialize_library,
    list_quiz_attempts,
    list_study_packs,
    record_quiz_attempt,
    record_flashcard_review,
    save_generated,
    save_study_pack,
    update_study_pack,
)


@asynccontextmanager
async def lifespan(app):
    initialize_library()
    yield


app = FastAPI(title="AI Study Companion API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_methods=["*"],
    allow_headers=["*"],
)


class ReviewRequest(BaseModel):
    card_key: str
    remembered: bool


class PackEdit(BaseModel):
    subject: str = ""
    topic: str
    notes: str


class MissedCard(BaseModel):
    front: str
    back: str


class QuizAttempt(BaseModel):
    score: int
    total: int
    missed: list[MissedCard] = []


def _pack_or_404(pack_id):
    pack = get_study_pack(pack_id)
    if not pack:
        raise HTTPException(404, "Study pack not found.")
    return pack


def _with_warning(pack):
    if pack and readability(pack["notes"]) < 0.5:
        pack["warning"] = (
            "Much of these notes looks like equations or symbols that couldn't be read "
            "as text. The summary, quiz and flashcards use only the readable sentences. "
            "For maths, paste the key ideas as plain sentences for better results."
        )
    return pack


def _card_key(card):
    return hashlib.sha256(f"{card['front']}\0{card['back']}".encode("utf-8")).hexdigest()


@app.get("/api/status")
def status():
    return {"ai_enabled": ai_generator.is_enabled()}


def _base_cards_for(pack):
    """Flashcards for a pack. AI cards are generated once and cached so their
    review history stays attached to stable keys."""
    if pack["use_ai"] and ai_generator.is_enabled():
        cached = get_generated(pack["id"], "flashcards")
        if cached:
            return cached
        cards = ai_generator.flashcards(pack["notes"])
        if cards:
            save_generated(pack["id"], "flashcards", cards)
            return cards
    return generate_flashcards(pack["notes"])


def _cards_for(pack):
    """Generated cards plus any quiz questions the student got wrong."""
    cards = list(_base_cards_for(pack))
    seen = {card["front"] for card in cards}
    for card in get_generated(pack["id"], "missed") or []:
        if card["front"] not in seen:
            cards.append(card)
            seen.add(card["front"])
    return cards


@app.post("/api/packs", status_code=201)
async def create_pack(
    subject: str = Form(...),
    topic: str = Form(...),
    notes: str = Form(""),
    file: Optional[UploadFile] = File(None),
    use_ai: bool = Form(False),
):
    if not subject.strip():
        raise HTTPException(400, "Choose a subject area first.")
    if not topic.strip():
        raise HTTPException(400, "Enter a topic first.")
    has_file = file is not None and bool(file.filename)
    if has_file and notes.strip():
        raise HTTPException(400, "Please paste notes or upload a file, not both.")

    if has_file:
        suffix = Path(file.filename).suffix.lower()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / f"uploaded_notes{suffix}"
            path.write_bytes(await file.read())
            try:
                source_notes = extract_document_text(str(path))
            except (FileNotFoundError, ValueError) as error:
                raise HTTPException(400, f"Could not read those notes: {error}")
    else:
        source_notes = notes.strip()
    if not source_notes:
        raise HTTPException(400, "Paste some notes or upload a document first.")

    use_ai = use_ai and ai_generator.is_enabled()
    guide = (use_ai and ai_generator.study_guide(topic.strip(), source_notes)) or generate_study_guide(
        topic.strip(), source_notes
    )
    pack_id = save_study_pack(subject.strip(), topic.strip(), source_notes, guide, use_ai)
    return _with_warning(get_study_pack(pack_id))


@app.get("/api/packs")
def list_packs():
    return list_study_packs()


@app.get("/api/packs/{pack_id}")
def get_pack(pack_id: int):
    return _with_warning(_pack_or_404(pack_id))


@app.put("/api/packs/{pack_id}")
def edit_pack(pack_id: int, edit: PackEdit):
    pack = _pack_or_404(pack_id)
    subject = edit.subject.strip() or pack["subject"]
    topic, notes = edit.topic.strip(), edit.notes.strip()
    if not topic:
        raise HTTPException(400, "Enter a topic first.")
    if not notes:
        raise HTTPException(400, "Notes can't be empty.")
    use_ai = bool(pack["use_ai"]) and ai_generator.is_enabled()
    guide = (use_ai and ai_generator.study_guide(topic, notes)) or generate_study_guide(topic, notes)
    update_study_pack(pack_id, subject, topic, notes, guide)
    return _with_warning(get_study_pack(pack_id))


@app.delete("/api/packs/{pack_id}", status_code=204)
def remove_pack(pack_id: int):
    _pack_or_404(pack_id)
    delete_study_pack(pack_id)


@app.post("/api/packs/{pack_id}/quiz")
def make_quiz(pack_id: int):
    pack = _pack_or_404(pack_id)
    questions = pack["use_ai"] and ai_generator.quiz(pack["notes"])
    if not questions:
        questions = [
            {**q, "question": f"Fill in the blank: {q['question']}"}
            for q in generate_quiz_questions(pack["notes"])
        ]
    if not questions:
        raise HTTPException(
            422,
            "I need at least five complete sentences to make a five-question quiz.",
        )
    return {"count": QUESTION_COUNT, "questions": questions}


@app.post("/api/packs/{pack_id}/quiz/attempts", status_code=204)
def save_quiz_attempt(pack_id: int, attempt: QuizAttempt):
    _pack_or_404(pack_id)
    if attempt.total < 1 or not 0 <= attempt.score <= attempt.total:
        raise HTTPException(400, "Invalid quiz score.")
    record_quiz_attempt(pack_id, attempt.score, attempt.total)
    if attempt.missed:
        missed = get_generated(pack_id, "missed") or []
        known = {card["front"] for card in missed}
        for card in attempt.missed:
            front, back = card.front.strip(), card.back.strip()
            if front and back and front not in known:
                missed.append({"front": front, "back": back})
                known.add(front)
        save_generated(pack_id, "missed", missed[-30:])


@app.get("/api/packs/{pack_id}/progress")
def pack_progress(pack_id: int):
    pack = _pack_or_404(pack_id)
    attempts = list_quiz_attempts(pack_id)
    cards = _cards_for(pack)
    reviews = get_flashcard_reviews(pack_id)
    now = datetime.now().astimezone()
    keys = [_card_key(card) for card in cards]
    reviewed = [k for k in keys if k in reviews]
    due = [k for k in keys if k not in reviews or datetime.fromisoformat(reviews[k]["due_at"]) <= now]
    return {
        "quiz_attempts": attempts[:5],
        "quiz_best": max((a["score"] / a["total"] for a in attempts), default=None),
        "cards_total": len(keys),
        "cards_reviewed": len(reviewed),
        "cards_due": len(due),
    }


def _summary_for(pack):
    cached = get_generated(pack["id"], "summary2")
    if cached:
        return cached
    points = (
        pack["use_ai"] and ai_generator.is_enabled()
        and ai_generator.summary(pack["topic"], pack["notes"])
    ) or summarize(pack["notes"])
    if points:
        save_generated(pack["id"], "summary2", points)
    return points


@app.get("/api/packs/{pack_id}/guide.pdf")
def get_guide_pdf(pack_id: int):
    pack = _pack_or_404(pack_id)
    name = "".join(c if c.isalnum() else "_" for c in pack["topic"]).strip("_") or "study_guide"
    return Response(
        build_guide_pdf(pack["subject"], pack["topic"], pack["guide"]),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{name}_study_guide.pdf"'},
    )


@app.get("/api/packs/{pack_id}/summary")
def get_summary(pack_id: int):
    return {"points": _summary_for(_pack_or_404(pack_id))}


@app.get("/api/packs/{pack_id}/summary.pdf")
def get_summary_pdf(pack_id: int):
    pack = _pack_or_404(pack_id)
    points = _summary_for(pack)
    if not points:
        raise HTTPException(422, "There isn't enough text to summarise yet.")
    name = "".join(c if c.isalnum() else "_" for c in pack["topic"]).strip("_") or "summary"
    return Response(
        build_pdf(pack["subject"], pack["topic"], points),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{name}_summary.pdf"'},
    )


@app.get("/api/packs/{pack_id}/flashcards")
def due_flashcards(pack_id: int):
    cards = _cards_for(_pack_or_404(pack_id))
    if not cards:
        raise HTTPException(422, "Add a few complete key points before making flashcards.")
    reviews = get_flashcard_reviews(pack_id)
    now = datetime.now().astimezone()
    due = []
    for card in cards:
        key = _card_key(card)
        state = reviews.get(key)
        if state is None or datetime.fromisoformat(state["due_at"]) <= now:
            due.append({**card, "review_key": key})
    return {"total": len(cards), "due": due}


@app.get("/api/packs/{pack_id}/flashcards/export")
def export_flashcards(pack_id: int):
    pack = _pack_or_404(pack_id)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    for card in _cards_for(pack):
        writer.writerow([card["front"], card["back"]])
    name = "".join(c if c.isalnum() else "_" for c in pack["topic"]).strip("_") or "flashcards"
    return Response(
        buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{name}_flashcards.csv"'},
    )


@app.post("/api/packs/{pack_id}/flashcards/review", status_code=204)
def review_flashcard(pack_id: int, review: ReviewRequest):
    _pack_or_404(pack_id)
    record_flashcard_review(pack_id, review.card_key, review.remembered)


# Serve the frontend from the same server so one command runs everything.
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
