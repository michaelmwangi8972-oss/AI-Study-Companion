import random
import re

from study_guide import extract_key_points


QUESTION_COUNT = 5
COMMON_END_WORDS = {
    "a", "an", "and", "are", "as", "at", "by", "for", "from", "in",
    "is", "it", "of", "on", "or", "the", "this", "to", "was", "were", "with",
}


def generate_quiz_questions(notes):
    key_points = extract_key_points(notes)
    questions = []
    used_answers = set()

    for point in key_points:
        words = point.rstrip(".!?").split()
        if len(words) < 4:
            continue

        answer = words[-1].strip(".,;:!?()[]{}\"'")
        normalized_answer = answer.casefold()
        if (
            len(answer) < 2
            or normalized_answer in COMMON_END_WORDS
            or normalized_answer in used_answers
        ):
            continue

        question_text = " ".join(words[:-1])
        questions.append({"question": question_text, "answer": answer})
        used_answers.add(normalized_answer)

        if len(questions) == QUESTION_COUNT:
            break

    if len(questions) < QUESTION_COUNT:
        return []

    word_pool = []
    seen_words = set()
    for point in key_points:
        for word in re.findall(r"\b[\w'-]+\b", point):
            normalized_word = word.casefold()
            if (
                len(word) >= 3
                and normalized_word not in COMMON_END_WORDS
                and normalized_word not in seen_words
            ):
                word_pool.append(word)
                seen_words.add(normalized_word)

    for question in questions:
        answer = question["answer"]
        distractors = [word for word in word_pool if word.casefold() != answer.casefold()]
        for fallback in ("study", "notes", "topic", "ideas", "evidence", "learning"):
            if len(distractors) >= 3:
                break
            if fallback.casefold() != answer.casefold() and fallback not in distractors:
                distractors.append(fallback)

        choices = random.sample(distractors, 3)
        choices.append(answer)
        random.shuffle(choices)
        question["choices"] = choices

    return questions


def run_quiz(notes):
    questions = generate_quiz_questions(notes)
    if not questions:
        print("Add at least five key points with different ending words to make a five-question quiz.")
        return

    print(f"\nQUICK QUIZ ({QUESTION_COUNT} questions)")
    score = 0

    for number, question in enumerate(questions, start=1):
        print(f"\n{number}. Complete this key point: {question['question']} _____")
        for index, choice in enumerate(question["choices"]):
            print(f"  {chr(ord('A') + index)}. {choice}")

        response = input("Choose A, B, C, or D: ").strip().upper()
        correct_index = question["choices"].index(question["answer"])
        correct_letter = chr(ord("A") + correct_index)

        if response == correct_letter:
            print("Correct!")
            score += 1
        else:
            print(f"Not quite. The correct answer is {correct_letter}. {question['answer']}")

    print(f"\nFinal score: {score}/{QUESTION_COUNT}")
