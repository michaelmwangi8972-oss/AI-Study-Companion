import re


def extract_key_points(notes):
    protected_dot = "\uE000"
    abbreviations = re.compile(r"\b(?:e\.g|i\.e|mr|mrs|ms|dr|prof|etc)\.", re.IGNORECASE)
    notes = abbreviations.sub(
        lambda match: match.group().replace(".", protected_dot), notes
    )
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", notes)
    key_points = []

    for sentence in sentences:
        clean_sentence = sentence.replace(protected_dot, ".").strip()
        if clean_sentence:
            if clean_sentence[-1] not in ".!?":
                clean_sentence += "."
            key_points.append(clean_sentence)

    return key_points


GARBLED = re.compile("[\ue000-\uf8ff\ufffd]")


def is_prose(sentence):
    """False for equation debris, garbled symbols and runaway blobs of text."""
    if len(sentence) > 400 or GARBLED.search(sentence):
        return False
    non_space = [c for c in sentence if not c.isspace()]
    if not non_space or sum(c.isalpha() for c in non_space) / len(non_space) < 0.75:
        return False
    return len(re.findall(r"[^\W\d_]{3,}", sentence)) >= 3


MATH_RUN = 3  # this many symbol-like words in a row count as equation debris
SHORT_WORDS = {
    "a", "i", "am", "an", "as", "at", "be", "by", "do", "go", "he", "if", "in", "is",
    "it", "me", "my", "no", "of", "ok", "on", "or", "so", "to", "up", "us", "we",
    "bc", "ad", "ce", "bce",
}
LIST_MARKER = re.compile(r"(?<!\S)\(?[A-Za-z0-9]\)(?!\S)")  # "a)", "(b)", "2)"
WORD_TOKEN = re.compile(r"[A-Za-z][A-Za-z'\u2019-]*[A-Za-z]")


def _is_word(token):
    core = token.strip(".,;:!?\"'\u201c\u201d")
    bare = core.lstrip("(").rstrip(")")
    if len(bare) >= 3:
        core = bare
    if core.casefold() in SHORT_WORDS:
        return True
    return len(core) >= 3 and WORD_TOKEN.fullmatch(core) is not None


def clean_math_debris(text):
    """Remove runs of equation fragments (stray letters, digits, symbols) that
    PDFs turn into junk, keeping the surrounding sentences intact."""
    cleaned_lines = []
    for line in GARBLED.sub(" ", text).splitlines():
        line = LIST_MARKER.sub(" ", line)
        tokens = line.split()
        kept, run = [], []
        for token in tokens:
            if _is_word(token):
                if len(run) < MATH_RUN:
                    kept.extend(run)
                run = []
                kept.append(token)
            else:
                run.append(token)
        if len(run) < MATH_RUN:
            kept.extend(run)
        cleaned_lines.append(" ".join(kept))
    return "\n".join(cleaned_lines)


def readable_points(notes):
    """Key points that look like real sentences. Falls back to every point."""
    points = extract_key_points(clean_math_debris(notes))
    return [p for p in points if is_prose(p)] or points


def readability(notes):
    """Share (0-1) of the notes that survives removing equation debris."""
    original = len("".join(notes.split()))
    kept = len("".join(clean_math_debris(notes).split()))
    return min(1.0, kept / original) if original else 1.0


def generate_study_guide(topic, notes):
    """A sectioned plain-text guide: overview, key terms, key points, numbers, self-test."""
    from flashcard_generator import definition_of, generate_flashcards
    from summary import summarize

    points = readable_points(notes)
    sections = []

    if len(points) > 3:
        sections.append(("OVERVIEW", [" ".join(summarize(notes)[:2])], "text"))

    terms, term_points = [], set()
    for point in points:
        definition = definition_of(point)
        if definition and len(terms) < 8:
            term, _, text = definition
            terms.append(f"{term[:1].upper() + term[1:]}: {text.rstrip('.')}.")
            term_points.add(point)
    if terms:
        sections.append(("KEY TERMS", terms, "bullets"))

    remaining = [p for p in points if p not in term_points]
    figures = [p for p in remaining if re.search(r"\d", p)][:8] if len(remaining) > 4 else []
    others = [p for p in remaining if p not in figures]
    if others:
        sections.append(("KEY POINTS", others, "bullets"))
    if figures:
        sections.append(("NUMBERS AND DATES", figures, "bullets"))

    questions = [card["front"] for card in generate_flashcards(notes)][:3]
    if questions:
        sections.append(("TEST YOURSELF", questions, "numbered"))

    lines = [f"STUDY GUIDE: {topic}"]
    for heading, items, style in sections:
        lines += ["", heading]
        for number, item in enumerate(items, start=1):
            lines.append(item if style == "text" else f"{number}. {item}" if style == "numbered" else f"- {item}")
    return "\n".join(lines)
