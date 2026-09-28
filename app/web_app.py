import re
import hashlib
import tempfile
from datetime import datetime
from pathlib import Path

import streamlit as st

from document_reader import extract_document_text
from flashcard_generator import generate_flashcards
from quiz_generator import QUESTION_COUNT, generate_quiz_questions
from study_storage import (
    get_flashcard_reviews,
    get_study_pack,
    initialize_library,
    list_study_packs,
    record_flashcard_review,
    save_study_pack,
)
from study_guide import generate_study_guide


def create_quiz(notes):
    if st.button(f"Start a {QUESTION_COUNT}-question quiz"):
        questions = generate_quiz_questions(notes)
        if not questions:
            st.session_state["quiz_questions"] = None
            st.session_state["quiz_results"] = None
            st.warning(
                "I need at least five key points with different ending words "
                "to make a five-question quiz."
            )
        else:
            st.session_state["quiz_questions"] = questions
            st.session_state["quiz_results"] = None
            st.session_state["quiz_round"] = st.session_state.get("quiz_round", 0) + 1

    questions = st.session_state.get("quiz_questions")
    if not questions:
        return

    quiz_round = st.session_state["quiz_round"]
    answer_keys = []
    with st.form(f"quiz_form_{quiz_round}"):
        for number, question in enumerate(questions, start=1):
            st.markdown(
                f"**{number}. Complete this key point:** "
                f"{question['question']} _____"
            )
            answer_key = f"quiz_{quiz_round}_answer_{number}"
            answer_keys.append(answer_key)
            st.radio(
                "Choose one answer",
                question["choices"],
                index=None,
                key=answer_key,
                label_visibility="collapsed",
            )

        checked = st.form_submit_button("Check answers")

    if checked:
        selected_answers = [st.session_state.get(key) for key in answer_keys]
        if any(answer is None for answer in selected_answers):
            st.warning("Choose an answer for all five questions first.")
        else:
            st.session_state["quiz_results"] = [
                selected == question["answer"]
                for selected, question in zip(selected_answers, questions)
            ]

    results = st.session_state.get("quiz_results")
    if results is not None:
        score = sum(results)
        st.subheader(f"Your score: {score}/{QUESTION_COUNT}")
        for number, (question, correct) in enumerate(zip(questions, results), start=1):
            if correct:
                st.success(f"{number}. Correct!")
            else:
                st.info(
                    f"{number}. The correct answer is: {question['answer']}"
                )


def review_flashcards(notes):
    if st.button("Start flashcards"):
        cards = generate_flashcards(notes)
        if not cards:
            st.session_state["flashcard_deck"] = None
            st.warning("Add a few complete key points before making flashcards.")
        else:
            pack_id = st.session_state.get("active_pack_id")
            review_states = get_flashcard_reviews(pack_id) if pack_id else {}
            now = datetime.now().astimezone()
            due_cards = []
            for card in cards:
                card_key = hashlib.sha256(
                    f"{card['front']}\0{card['back']}".encode("utf-8")
                ).hexdigest()
                card["review_key"] = card_key
                state = review_states.get(card_key)
                if state is None or datetime.fromisoformat(state["due_at"]) <= now:
                    due_cards.append(card)
            st.session_state["flashcard_deck"] = due_cards
            st.session_state["flashcard_index"] = 0
            st.session_state["flashcard_revealed"] = False
            st.session_state["flashcards_remembered"] = 0
            st.session_state["flashcards_reviewed"] = 0
            st.session_state["flashcard_round"] = (
                st.session_state.get("flashcard_round", 0) + 1
            )

    deck = st.session_state.get("flashcard_deck")
    if deck is None:
        return
    if not deck:
        st.success("You’re all caught up! Remembered cards will return when they’re due.")
        return

    index = st.session_state["flashcard_index"]
    if index >= len(deck):
        st.success(
            "Review complete! You remembered "
            f"{st.session_state['flashcards_remembered']} of "
            f"{st.session_state['flashcards_reviewed']} cards."
        )
        return

    round_number = st.session_state["flashcard_round"]
    card = deck[index]
    st.markdown(f"**Card {index + 1}/{len(deck)}**")
    st.write(f"**Front:** {card['front']}")

    if not st.session_state["flashcard_revealed"]:
        if st.button("Reveal answer", key=f"reveal_{round_number}_{index}"):
            st.session_state["flashcard_revealed"] = True
    else:
        st.info(f"**Back:** {card['back']}")
        remembered, not_remembered = st.columns(2)
        if remembered.button("I remembered", key=f"remembered_{round_number}_{index}"):
            pack_id = st.session_state.get("active_pack_id")
            if pack_id:
                record_flashcard_review(pack_id, card["review_key"], True)
            st.session_state["flashcards_remembered"] += 1
            st.session_state["flashcards_reviewed"] += 1
            st.session_state["flashcard_index"] += 1
            st.session_state["flashcard_revealed"] = False
        if not_remembered.button(
            "I didn't remember", key=f"not_remembered_{round_number}_{index}"
        ):
            pack_id = st.session_state.get("active_pack_id")
            if pack_id:
                record_flashcard_review(pack_id, card["review_key"], False)
            st.session_state["flashcards_reviewed"] += 1
            st.session_state["flashcard_index"] += 1
            st.session_state["flashcard_revealed"] = False


SUBJECT_AREAS = [
    ("Mathematics", "🔢"),
    ("Natural sciences", "🧪"),
    ("Computer science and technology", "💻"),
    ("Engineering", "⚙️"),
    ("Health and medicine", "🩺"),
    ("History", "🏛️"),
    ("Geography and environment", "🌍"),
    ("Social sciences", "🧠"),
    ("Business and economics", "📈"),
    ("Law", "⚖️"),
    ("Languages", "🌐"),
    ("Literature", "📚"),
    ("Arts and music", "🎨"),
    ("Other / general", "✨"),
]


def choose_subject():
    selected_subject = st.session_state.get("selected_subject")
    subject_columns = st.columns(2)
    for index, (subject_area, icon) in enumerate(SUBJECT_AREAS):
        with subject_columns[index % 2]:
            label = f"{icon}  {subject_area}"
            if st.button(
                label,
                key=f"subject_choice_{index}",
                type="primary" if subject_area == selected_subject else "secondary",
                width="stretch",
            ):
                st.session_state["selected_subject"] = subject_area
                st.rerun()

    if selected_subject == "Other / general":
        return st.text_input("Type any subject or course name", key="custom_subject")
    return selected_subject


def show_study_materials():
    guide = st.session_state["study_guide"]
    subject = st.session_state.get("study_subject", "Other / general")
    topic = st.session_state["study_topic"]
    notes = st.session_state["study_notes"]

    st.success("Your study pack is ready")
    guide_tab, quiz_tab, flashcard_tab = st.tabs(
        ["📘 Study guide", "🧠 Quiz", "🗂️ Flashcards"]
    )

    with guide_tab:
        st.caption(f"{subject}  ·  {topic}")
        st.markdown(guide)
        safe_subject = re.sub(r"[^\w-]+", "_", subject.lower()).strip("_")
        safe_topic = re.sub(r"[^\w-]+", "_", topic.lower()).strip("_") or "study_guide"
        st.download_button(
            "⬇️ Download study guide",
            data=guide,
            file_name=f"{safe_subject}_{safe_topic}_study_guide.txt",
            mime="text/plain",
        )

    with quiz_tab:
        st.write("Test your understanding with five multiple-choice questions.")
        create_quiz(notes)

    with flashcard_tab:
        st.write("Missed cards return in 10 minutes. Remembered cards return tomorrow, then at longer intervals.")
        review_flashcards(notes)


st.set_page_config(
    page_title="AI Study Companion",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="collapsed",
)
initialize_library()
st.markdown(
    """
    <style>
    .stApp {
        background: radial-gradient(circle at 8% 4%, #e9e8ff 0, transparent 28%),
                    radial-gradient(circle at 92% 5%, #ffe8f1 0, transparent 24%),
                    #f7f8fc;
    }
    .block-container {max-width: 1120px; padding-top: 2rem; padding-bottom: 4rem;}
    [data-testid="stHeader"] {background: transparent;}
    .hero-card {
        padding: 2.2rem 2.4rem;
        border-radius: 26px;
        color: white;
        background: linear-gradient(115deg, #4338a8 0%, #6e5be8 55%, #a656b5 100%);
        box-shadow: 0 18px 42px rgba(69, 56, 168, 0.2);
        margin-bottom: 1.5rem;
    }
    .hero-card .eyebrow {font-size: .78rem; font-weight: 750; letter-spacing: .13em; opacity: .84;}
    .hero-card h1 {color: white; font-size: clamp(2rem, 4vw, 3rem); margin: .45rem 0 .55rem;}
    .hero-card p {color: #f1efff; font-size: 1.08rem; margin: 0; max-width: 760px;}
    .feature-card {
        background: rgba(255,255,255,.88);
        border: 1px solid #e8e7f3;
        border-radius: 18px;
        padding: 1rem 1.05rem;
        min-height: 118px;
        box-shadow: 0 8px 22px rgba(54, 49, 105, .06);
    }
    .feature-card .feature-icon {font-size: 1.55rem;}
    .feature-card strong {color: #312e65; font-size: 1.02rem;}
    .feature-card p {color: #68677d; font-size: .9rem; margin: .35rem 0 0;}
    div[data-testid="stForm"] {
        background: rgba(255,255,255,.9);
        border: 1px solid #e7e6f0;
        border-radius: 20px;
        padding: 1.35rem;
        box-shadow: 0 10px 28px rgba(54, 49, 105, .06);
    }
    div.stButton > button, div.stDownloadButton > button, div.stFormSubmitButton > button {
        border-radius: 13px;
        min-height: 2.9rem;
        font-weight: 650;
        transition: transform .15s ease, box-shadow .15s ease;
    }
    div.stButton > button:hover, div.stDownloadButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 7px 18px rgba(67, 56, 168, .13);
    }
    div[data-testid="stVerticalBlockBorderWrapper"] {
        border-radius: 18px;
        border-color: #e7e6f0;
        background: rgba(255,255,255,.83);
    }
    div[data-testid="stTabs"] button {font-weight: 650;}
    </style>
    <div class="hero-card">
      <div class="eyebrow">YOUR PERSONAL LEARNING SPACE</div>
      <h1>Study smarter, one topic at a time.</h1>
      <p>Bring your class notes. Get a clear study guide, then practice with a quiz and flashcards.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

feature_columns = st.columns(3)
feature_content = [
    ("📄", "Bring your notes", "Paste what you have or upload a Word/PDF file."),
    ("📘", "Make it clearer", "Turn key points into a focused study guide."),
    ("🧠", "Practice and remember", "Check your knowledge with quizzes and flashcards."),
]
for column, (icon, heading, description) in zip(feature_columns, feature_content):
    with column:
        st.markdown(
            f'<div class="feature-card"><span class="feature-icon">{icon}</span>'
            f'<br><strong>{heading}</strong><p>{description}</p></div>',
            unsafe_allow_html=True,
        )

st.divider()
st.header("1. Choose your subject")
st.caption("Pick a box. Use “Other / general” to type a subject not listed.")
subject = choose_subject()

st.header("2. Add your topic and notes")
with st.form("study_guide_form"):
    topic = st.text_input(
        "What topic are you studying?",
        placeholder="For example: photosynthesis, calculus, or world history",
    )
    notes = st.text_area(
        "Paste your notes",
        height=200,
        placeholder="Paste class notes here, or upload a file below.",
    )
    uploaded_file = st.file_uploader(
        "Or upload a Word (.docx) or text-based PDF (.pdf) file",
        type=["docx", "pdf"],
    )
    submitted = st.form_submit_button("✨ Create my study guide")

if submitted:
    if not subject:
        st.error("Choose a subject area first.")
    elif not topic.strip():
        st.error("Enter a topic first.")
    elif uploaded_file and notes.strip():
        st.error("Please paste notes or upload a file, not both.")
    else:
        try:
            if uploaded_file:
                suffix = Path(uploaded_file.name).suffix.lower()
                with tempfile.TemporaryDirectory() as temp_folder:
                    file_path = Path(temp_folder) / f"uploaded_notes{suffix}"
                    file_path.write_bytes(uploaded_file.getvalue())
                    source_notes = extract_document_text(str(file_path))
            else:
                source_notes = notes.strip()

            if not source_notes:
                st.error("Paste some notes or upload a document first.")
            else:
                st.session_state["study_subject"] = subject
                st.session_state["study_topic"] = topic.strip()
                st.session_state["study_notes"] = source_notes
                st.session_state["study_guide"] = generate_study_guide(
                    topic.strip(), source_notes
                )
                pack_id = save_study_pack(
                    subject, topic.strip(), source_notes,
                    st.session_state["study_guide"],
                )
                st.session_state["active_pack_id"] = pack_id
                st.session_state["quiz_questions"] = None
                st.session_state["quiz_results"] = None
                st.session_state["flashcard_deck"] = None
        except (FileNotFoundError, ValueError) as error:
            st.error(f"Could not read those notes: {error}")

if st.session_state.get("study_guide"):
    st.divider()
    st.header("3. Your study pack")
    show_study_materials()

st.divider()
st.header("📚 My Study Library")
st.caption("Your saved study packs stay on this computer and are not uploaded to GitHub.")
saved_packs = list_study_packs()
if not saved_packs:
    st.info("Your library is empty for now. Create a study pack above and it will appear here.")
else:
    for pack in saved_packs:
        with st.container(border=True):
            details, action = st.columns([4, 1])
            with details:
                st.markdown(f"**{pack['topic']}**  ·  {pack['subject']}")
                st.caption(f"Saved {pack['created_at'][:16].replace('T', ' ')}")
            with action:
                if st.button("Open", key=f"open_pack_{pack['id']}", width="stretch"):
                    saved = get_study_pack(pack["id"])
                    if saved:
                        st.session_state["study_subject"] = saved["subject"]
                        st.session_state["study_topic"] = saved["topic"]
                        st.session_state["study_notes"] = saved["notes"]
                        st.session_state["study_guide"] = saved["guide"]
                        st.session_state["active_pack_id"] = saved["id"]
                        st.session_state["quiz_questions"] = None
                        st.session_state["quiz_results"] = None
                        st.session_state["flashcard_deck"] = None
                        st.rerun()

st.caption(
    "Scanned PDFs made only of images need OCR, which is not included yet."
)
