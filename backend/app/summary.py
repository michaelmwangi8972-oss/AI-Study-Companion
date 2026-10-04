"""Short summaries of notes, and a simple one-page-style PDF of them."""

import re
from collections import Counter

from fpdf import FPDF

from quiz_generator import STOP_WORDS
from study_guide import readable_points

MAX_POINTS = 6
MAX_CHARS = 700


def summarize(notes):
    """Pick the few most informative sentences, kept in their original order."""
    points = readable_points(notes)
    if len(points) <= 3:
        return points

    words = lambda s: [w.casefold() for w in re.findall(r"[\w'-]+", s)]
    frequency = Counter(w for p in points for w in words(p) if w not in STOP_WORDS)

    def score(point):
        terms = [w for w in words(point) if w not in STOP_WORDS]
        return sum(frequency[w] for w in terms) / (len(terms) ** 0.6 + 1) if terms else 0

    wanted = min(MAX_POINTS, max(3, len(points) // 4))
    ranked = sorted(range(len(points)), key=lambda i: score(points[i]), reverse=True)
    chosen, size = [], 0
    for index in ranked:
        if len(chosen) == wanted or size + len(points[index]) > MAX_CHARS and chosen:
            continue
        chosen.append(index)
        size += len(points[index])
    return [points[i] for i in sorted(chosen)]


def _latin1(text):
    """The built-in PDF fonts only cover Latin-1; swap common symbols first."""
    swaps = {"‘": "'", "’": "'", "“": '"', "”": '"',
             "–": "-", "—": "-", "•": "-", "…": "..."}
    for old, new in swaps.items():
        text = text.replace(old, new)
    return text.encode("latin-1", "replace").decode("latin-1")


def build_pdf(subject, topic, points):
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 20)
    pdf.multi_cell(0, 10, _latin1(topic), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(110, 110, 130)
    pdf.cell(0, 8, _latin1(f"{subject}  -  Summary"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(4)
    pdf.set_font("Helvetica", "", 12)
    for point in points:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(0, 7, _latin1(f"-  {point}"), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)
    return bytes(pdf.output())


def build_guide_pdf(subject, topic, guide):
    """Render the study guide text as a PDF with headings and bullets."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 20)
    pdf.multi_cell(0, 10, _latin1(topic), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(110, 110, 130)
    pdf.cell(0, 8, _latin1(f"{subject}  -  Study guide"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(3)

    lines = [line.strip() for line in guide.splitlines()]
    if lines and lines[0].upper().startswith("STUDY GUIDE"):
        lines = lines[1:]  # the title is already printed above
    for line in lines:
        if not line:
            continue
        pdf.set_x(pdf.l_margin)
        bullet = re.match(r"^[-*\u2022]\s+(.*)", line)
        is_heading = not bullet and (
            line.endswith(":") or (line == line.upper() and any(c.isalpha() for c in line))
        )
        if is_heading:
            pdf.ln(3)
            pdf.set_font("Helvetica", "B", 13)
            pdf.multi_cell(0, 8, _latin1(line.rstrip(":")), new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", "", 12)
        elif bullet:
            pdf.set_font("Helvetica", "", 12)
            pdf.set_x(pdf.l_margin + 4)
            pdf.multi_cell(0, 6.5, _latin1("-  " + bullet.group(1)), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1.5)
        else:
            pdf.set_font("Helvetica", "", 12)
            pdf.multi_cell(0, 6.5, _latin1(line), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1.5)
    return bytes(pdf.output())
