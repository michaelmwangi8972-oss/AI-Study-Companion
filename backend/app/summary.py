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


BRAND = (79, 70, 229)
MUTED = (110, 110, 130)


def _latin1(text):
    """The built-in PDF fonts only cover Latin-1; swap common symbols first."""
    swaps = {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
             "\u2013": "-", "\u2014": "-", "\u2022": "-", "\u2026": "..."}
    for old, new in swaps.items():
        text = text.replace(old, new)
    return text.encode("latin-1", "replace").decode("latin-1")


def _plain(text):
    """Latin-1 text with characters that fpdf's markdown mode would act on removed."""
    return _latin1(text).replace("**", "").replace("__", "_ _").replace("--", "- -")


class _Pdf(FPDF):
    def footer(self):
        self.set_y(-14)
        self.set_font("Helvetica", "", 9)
        self.set_text_color(*MUTED)
        self.cell(0, 8, f"Page {self.page_no()} of {{nb}}", align="C")


def _new_pdf(title, subtitle):
    pdf = _Pdf()
    pdf.alias_nb_pages()
    pdf.set_margins(20, 18, 20)
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 22)
    pdf.set_text_color(31, 29, 58)
    pdf.multi_cell(0, 10, _plain(title), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(*MUTED)
    pdf.cell(0, 7, _plain(subtitle), new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*BRAND)
    pdf.set_line_width(0.8)
    pdf.line(pdf.l_margin, pdf.get_y() + 2, pdf.w - pdf.r_margin, pdf.get_y() + 2)
    pdf.ln(8)
    pdf.set_text_color(0, 0, 0)
    return pdf


def _heading(pdf, text):
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(*BRAND)
    pdf.cell(0, 8, _plain(text), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Helvetica", "", 11.5)


def _item(pdf, marker, text, markdown=False):
    pdf.set_font("Helvetica", "", 11.5)
    start_x = pdf.l_margin + 3
    pdf.set_x(start_x)
    pdf.cell(7, 6.5, marker)
    pdf.multi_cell(pdf.w - pdf.r_margin - pdf.get_x(), 6.5, text, markdown=markdown,
                   new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1.5)


def build_pdf(subject, topic, points):
    pdf = _new_pdf(topic, f"{subject}  |  Summary")
    _heading(pdf, "KEY IDEAS")
    for number, point in enumerate(points, start=1):
        _item(pdf, f"{number}.", _plain(point))
    return bytes(pdf.output())


def build_guide_pdf(subject, topic, guide):
    """Render the study guide text as a PDF with headings, bullets and bold terms."""
    pdf = _new_pdf(topic, f"{subject}  |  Study guide")
    section = ""
    lines = [line.strip() for line in guide.splitlines()]
    if lines and lines[0].upper().startswith("STUDY GUIDE"):
        lines = lines[1:]  # the title is already printed above
    for line in lines:
        if not line:
            continue
        bullet = re.match(r"^[-*\u2022]\s+(.*)", line)
        numbered = re.match(r"^(\d+)[.)]\s+(.*)", line)
        is_heading = not bullet and not numbered and (
            line.endswith(":") or (line == line.upper() and any(c.isalpha() for c in line))
        )
        if is_heading:
            section = line.rstrip(":").upper()
            _heading(pdf, line.rstrip(":"))
        elif bullet:
            text = _plain(bullet.group(1))
            term = re.match(r"^([^:]{2,60}):\s+(.*)$", text) if section == "KEY TERMS" else None
            if term:
                _item(pdf, "-", f"**{term.group(1)}:** {term.group(2)}", markdown=True)
            else:
                _item(pdf, "-", text)
        elif numbered:
            _item(pdf, f"{numbered.group(1)}.", _plain(numbered.group(2)))
        else:
            pdf.set_font("Helvetica", "", 11.5)
            pdf.multi_cell(0, 6.5, _plain(line), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1.5)
    return bytes(pdf.output())
