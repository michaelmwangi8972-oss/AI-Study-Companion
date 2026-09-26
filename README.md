# AI Study Companion

A Python app that turns pasted notes or text from a Word/PDF document into a basic study guide.

## Setup (Windows PowerShell)

Create the project's virtual environment and install its packages:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run

```powershell
.\.venv\Scripts\python.exe app\main.py
```

Enter a topic. Then provide a `.docx` or text-based `.pdf` path, or press Enter to paste notes. Guides are saved under `guides/`; you can take a five-question multiple-choice quiz and review up to ten flashcards from the notes.

Scanned PDFs that contain only images need OCR, which is not included yet.
