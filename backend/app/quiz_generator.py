import random
import re

from study_guide import extract_key_points


QUESTION_COUNT = 5
BLANK = "_____"
STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "but", "by", "can",
    "could", "did", "do", "does", "for", "from", "had", "has", "have", "he", "her",
    "his", "how", "if", "in", "into", "is", "it", "its", "may", "might", "must",
    "not", "of", "on", "or", "our", "she", "should", "so", "than", "that", "the",
    "their", "them", "then", "there", "these", "they", "this", "those", "to", "was",
    "we", "were", "what", "when", "where", "which", "while", "who", "will", "with",
    "would", "you", "your", "also", "such", "each", "other", "more", "most", "some",
}
WORD_PATTERN = re.compile(r"[\w][\w'.,%-]*[\w%]|\w")
FALLBACK_WORDS = ("study", "notes", "topic", "ideas", "evidence", "learning")


def _tokens(sentence):
    return [(m.group().strip(".,;:!?"), m.start(), m.end()) for m in WORD_PATTERN.finditer(sentence)]


def _score(word, position):
    """How good a blank this word makes: numbers, names and long terms win."""
    lower = word.casefold()
    if lower in STOP_WORDS or len(word) < 3 and not any(c.isdigit() for c in word):
        return 0
    if any(c.isdigit() for c in word):
        return 3
    if position > 0 and word[0].isupper():
        return 2.5
    return 1 + min(len(word), 14) / 20


def blank_sentence(point, used=()):
    """Return (sentence with one term replaced by a blank, hidden term) or None."""
    sentence = point.strip()
    tokens = _tokens(sentence.rstrip(".!?"))
    if len(tokens) < 5:
        return None
    best = None
    for position, (word, start, end) in enumerate(tokens):
        if word.casefold() in used:
            continue
        score = _score(word, position)
        if score and (best is None or score > best[0]):
            best = (score, word, start, end)
    if best is None:
        return None
    _, word, start, end = best
    return sentence[:start] + BLANK + sentence[start + len(word):], word


def _kind(word):
    return "number" if any(c.isdigit() for c in word) else "word"


def _distractors(answer, pool):
    same = [w for w in pool if _kind(w) == _kind(answer) and w.casefold() != answer.casefold()]
    picks = random.sample(same, min(3, len(same)))
    if len(picks) < 3 and answer.isdigit():
        value = int(answer)
        for delta in (1, -1, 10, -10, 2, 5, 100):
            candidate = str(value + delta)
            if value + delta >= 0 and candidate not in picks and len(picks) < 3:
                picks.append(candidate)
    for fallback in FALLBACK_WORDS:
        if len(picks) >= 3:
            break
        if fallback != answer.casefold() and fallback not in picks:
            picks.append(fallback)
    return picks


def generate_quiz_questions(notes):
    key_points = extract_key_points(notes)
    questions, used = [], set()
    for point in key_points:
        blanked = blank_sentence(point, used)
        if blanked:
            text, answer = blanked
            questions.append({"question": text, "answer": answer})
            used.add(answer.casefold())
        if len(questions) == QUESTION_COUNT:
            break
    if len(questions) < QUESTION_COUNT:
        return []

    pool, seen = [], set()
    for point in key_points:
        for word, _, _ in _tokens(point):
            lower = word.casefold()
            if lower not in STOP_WORDS and lower not in seen and len(word) >= 2:
                pool.append(word)
                seen.add(lower)

    for question in questions:
        choices = _distractors(question["answer"], pool) + [question["answer"]]
        random.shuffle(choices)
        question["choices"] = choices
    random.shuffle(questions)
    return questions


def run_quiz(notes):
    questions = generate_quiz_questions(notes)
    if not questions:
        print("Add at least five complete sentences to make a five-question quiz.")
        return

    print(f"\nQUICK QUIZ ({QUESTION_COUNT} questions)")
    score = 0

    for number, question in enumerate(questions, start=1):
        print(f"\n{number}. Fill in the blank: {question['question']}")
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
