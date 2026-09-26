def generate_study_guide(topic, notes):
    sentences = notes.split(".")
    key_points = []

    for sentence in sentences:
        clean_sentence = sentence.strip()
        if clean_sentence:
            key_points.append(f"- {clean_sentence}.")

    guide = f"STUDY GUIDE: {topic}\n\nKey points:\n"
    guide += "\n".join(key_points)
    return guide