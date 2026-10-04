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


def readable_points(notes):
    """Key points that look like real sentences. Falls back to every point."""
    points = extract_key_points(notes)
    return [p for p in points if is_prose(p)] or points


def readability(notes):
    """Share (0-1) of the notes' sentences that read as normal text."""
    points = extract_key_points(notes)
    return sum(is_prose(p) for p in points) / len(points) if points else 1.0


def generate_study_guide(topic, notes):
    key_points = readable_points(notes)
    guide = f"STUDY GUIDE: {topic}\n\nKey points:\n"
    guide += "\n".join(f"- {point}" for point in key_points)
    return guide
