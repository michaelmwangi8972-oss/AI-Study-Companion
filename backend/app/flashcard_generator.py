import re

from quiz_generator import blank_sentence
from study_guide import readable_points


DEFINITION_PATTERN = re.compile(r"^(.+?)\s+(is|are|means|refers to)\s+(.+)$", re.IGNORECASE)
DEFINITION_OPENERS = ("a ", "an ", "the ")
PRONOUN_SUBJECTS = {"he", "it", "she", "they", "this", "that", "these", "those"}


def definition_of(point):
    """(term, verb, definition) if the sentence defines something, else None."""
    match = DEFINITION_PATTERN.match(point)
    if not match:
        return None
    term, verb, definition = match.groups()
    term = term.strip(" ,:;-")
    definition = definition.strip()
    final_term_word = term.split()[-1].casefold() if term else ""
    verb = verb.casefold()
    is_definition = verb in {"means", "refers to"} or definition.casefold().startswith(DEFINITION_OPENERS)
    if is_definition and len(term.split()) <= 5 and final_term_word not in PRONOUN_SUBJECTS:
        return term, verb, definition
    return None


def generate_flashcards(notes, limit=10):
    flashcards = []

    for point in readable_points(notes):
        definition = definition_of(point)
        if definition:
            term, verb, text = definition
            if verb == "are":
                front = f"What are {term}?"
            elif verb in {"means", "refers to"}:
                front = f"What does {term} mean?"
            else:
                front = f"What is {term}?"
            flashcards.append({"front": front, "back": text})
        else:
            blanked = blank_sentence(point)
            if not blanked:
                continue
            text, answer = blanked
            flashcards.append({"front": f"Fill in the blank: {text}", "back": answer})

        if len(flashcards) == limit:
            break

    return flashcards


def run_flashcards(notes):
    flashcards = generate_flashcards(notes)
    if not flashcards:
        print("There isn't enough complete text to make flashcards yet.")
        return

    print(f"\nFLASHCARDS ({len(flashcards)} cards)")
    recalled = 0
    reviewed = 0

    for number, card in enumerate(flashcards, start=1):
        print(f"\nCard {number}/{len(flashcards)}\nFront: {card['front']}")
        response = input("Press Enter to reveal the answer, or type q to stop: ").strip().lower()
        if response == "q":
            break

        print(f"Back: {card['back']}")
        remembered = input("Did you recall it? (y/n): ").strip().lower()
        reviewed += 1
        if remembered == "y":
            recalled += 1

    print(f"You recalled {recalled} of {reviewed} cards.")
