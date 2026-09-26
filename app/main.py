from study_guide import generate_study_guide


def main():
    topic = input("What topic are these notes about? ").strip()

    print("Paste your notes below. Press Enter on an empty line when you're done:")
    note_lines = []

    while True:
        line = input()
        if not line.strip():
            break
        note_lines.append(line)

    notes = " ".join(note_lines).strip()

    if not topic:
        print("Please enter a topic.")
        return

    if not notes:
        print("Please enter some notes.")
        return

    study_guide = generate_study_guide(topic, notes)
    print()
    print(study_guide)


if __name__ == "__main__":
    main()