from study_guide import generate_study_guide


def main():
    notes = input("Paste your notes: ").strip()

    if not notes:
        print("Please enter some notes.")
        return

    study_guide = generate_study_guide(notes)
    print()
    print(study_guide)


if __name__ == "__main__":
    main()