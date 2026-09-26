import re


def generate_study_guide(topic, notes):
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
            key_points.append(f"- {clean_sentence}")

    guide = f"STUDY GUIDE: {topic}\n\nKey points:\n"
    guide += "\n".join(key_points)
    return guide
