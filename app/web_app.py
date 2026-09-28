import re
import tempfile
from pathlib import Path

import streamlit as st

from document_reader import extract_document_text
from flashcard_generator import generate_flashcards
from quiz_generator import QUESTION_COUNT, generate_quiz_questions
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
            st.session_state["flashcard_deck"] = cards
            st.session_state["flashcard_index"] = 0
            st.session_state["flashcard_revealed"] = False
            st.session_state["flashcards_remembered"] = 0
            st.session_state["flashcards_reviewed"] = 0
            st.session_state["flashcard_round"] = (
                st.session_state.get("flashcard_round", 0) + 1
            )

    deck = st.session_state.get("flashcard_deck")
    if not deck:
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
            st.session_state["flashcards_remembered"] += 1
            st.session_state["flashcards_reviewed"] += 1
            st.session_state["flashcard_index"] += 1
            st.session_state["flashcard_revealed"] = False
        if not_remembered.button(
            "I didn't remember", key=f"not_remembered_{round_number}_{index}"
        ):
            st.session_state["flashcards_reviewed"] += 1
            st.session_state["flashcard_index"] += 1
            st.session_state["flashcard_revealed"] = False


st.set_page_config(page_title="AI Study Companion", page_icon="📚")
st.title("AI Study Companion")
st.write("Turn your notes into a study guide and quiz yourself.")

with st.form("study_guide_form"):
    topic = st.text_input("What topic are you studying?")
    notes = st.text_area("Paste your notes", height=220)
    uploaded_file = st.file_uploader(
        "Or upload a Word (.docx) or text-based PDF (.pdf) file",
        type=["docx", "pdf"],
    )
    submitted = st.form_submit_button("Create study guide")

if submitted:
    if not topic.strip():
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
                st.session_state["study_topic"] = topic.strip()
                st.session_state["study_notes"] = source_notes
                st.session_state["study_guide"] = generate_study_guide(
                    topic.strip(), source_notes
                )
                st.session_state["quiz_questions"] = None
                st.session_state["quiz_results"] = None
        except (FileNotFoundError, ValueError) as error:
            st.error(f"Could not read those notes: {error}")

if st.session_state.get("study_guide"):
    guide = st.session_state["study_guide"]
    topic = st.session_state["study_topic"]
    notes = st.session_state["study_notes"]

    st.subheader("Your study guide")
    st.text(guide)

    safe_topic = re.sub(r"[^\w-]+", "_", topic.lower()).strip("_") or "study_guide"
    st.download_button(
        "Download study guide",
        data=guide,
        file_name=f"{safe_topic}_study_guide.txt",
        mime="text/plain",
    )

    st.divider()
    st.subheader("Practice quiz")
    create_quiz(notes)

    st.divider()
    st.subheader("Flashcards")
    review_flashcards(notes)
