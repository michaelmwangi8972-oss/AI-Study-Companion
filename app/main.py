from datetime import datetime
from pathlib import Path
import re

from document_reader import extract_document_text
from flashcard_generator import run_flashcards
from quiz_generator import run_quiz
from study_guide import generate_study_guide


def save_study_guide(topic, guide):
    safe_topic = re.sub(r"[^\w-]+", "_", topic.strip().lower()).strip("_")
    if not safe_topic:
        safe_topic = "notes"

    guides_folder = Path("guides")
    guides_folder.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_path = guides_folder / f"{safe_topic}_{timestamp}.txt"
    file_path.write_text(guide, encoding="utf-8")
    return file_path


def collect_pasted_notes():
    print("Paste your notes below. Press Enter on an empty line when you're done:")
    note_lines = []

    while True:
        line = input()
        if not line.strip():
            break
        note_lines.append(line)

    return " ".join(note_lines).strip()


def main():
    topic = input("What topic are these notes about? ").strip()
    source_path = input(
        "Path to a .docx or .pdf file (or press Enter to paste notes): "
    ).strip()

    if source_path:
        try:
            notes = extract_document_text(source_path)
        except (FileNotFoundError, ValueError) as error:
            print(f"Could not read that document: {error}")
            return
    else:
        notes = collect_pasted_notes()

    if not topic:
        print("Please enter a topic.")
        return

    if not notes:
        print("No notes were found. Check the document or enter some notes.")
        return

    study_guide = generate_study_guide(topic, notes)
    print()
    print(study_guide)

    saved_path = save_study_guide(topic, study_guide)
    print(f"\nSaved to: {saved_path}")

    take_quiz = input("\nWould you like a five-question multiple-choice quiz? (y/n): ").strip().lower()
    if take_quiz == "y":
        run_quiz(notes)

    take_flashcards = input("\nWould you like to review flashcards? (y/n): ").strip().lower()
    if take_flashcards == "y":
        run_flashcards(notes)


if __name__ == "__main__":
    main()
