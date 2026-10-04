import re
from pathlib import Path

from docx import Document
from pypdf import PdfReader

from study_guide import clean_math_debris


def extract_document_text(file_path):
    path = Path(file_path.strip().strip('"').strip("'"))
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")

    suffix = path.suffix.lower()
    if suffix not in {".docx", ".pdf"}:
        raise ValueError("Please choose a .docx or .pdf file.")

    try:
        if suffix == ".docx":
            document = Document(path)
            text_parts = [paragraph.text for paragraph in document.paragraphs]

            for table in document.tables:
                for row in table.rows:
                    text_parts.append(" ".join(cell.text for cell in row.cells))

            text = "\n".join(text_parts)
        else:
            reader = PdfReader(str(path))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as error:
        raise ValueError(f"Could not read the document: {error}") from error

    text = re.sub("[\ue000-\uf8ff\ufffd]", " ", text)  # unreadable symbol glyphs
    text = re.sub(r"[ ]{2,}", " ", text).strip()
    if not text:
        raise ValueError(
            "No selectable text was found. Scanned PDFs need OCR, which isn't included yet."
        )

    cleaned = clean_math_debris(text).strip()
    if not cleaned:
        raise ValueError(
            "This document is mostly equations or symbols, which can't be read as text. "
            "Paste the key ideas as plain sentences instead."
        )

    return cleaned
