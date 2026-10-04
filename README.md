# AI Study Companion

A Python app that turns pasted notes or text from a Word/PDF document into a basic study guide.

The project includes a local browser interface as well as the original command-line version.

## Setup (Windows PowerShell)

Create the project's virtual environment and install its packages:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run

```powershell
.\.venv\Scripts\python.exe backendpp\main.py
```

Enter a topic. Then provide a `.docx` or text-based `.pdf` path, or press Enter to paste notes. Guides are saved under `guides/`; you can take a five-question multiple-choice quiz and review up to ten flashcards from the notes.

## Browser app

The project is split into a backend and a frontend:

- `backend/` - FastAPI JSON API (`backend/app/api.py`), study logic, and the local SQLite library.
- `frontend/` - static HTML/CSS/JS, no build step. It only talks to the API.

Start the app (API and frontend on one server), then open http://127.0.0.1:8000:

```powershell
.\.venv\Scripts\python.exe -m uvicorn api:app --app-dir backendpp --port 8000
```

The API docs are at `/docs`. The frontend can also be served separately (e.g. `python -m http.server 5500 --directory frontend`); it then calls the API at port 8000.

Run the tests with `.\.venv\Scripts\python.exe -m pytest backend	ests`.

Students choose a subject, enter a topic, and paste or upload notes to get a downloadable study guide, a five-question quiz, and spaced-repetition flashcards. Packs can be reopened or deleted from the library. They are stored in SQLite under `data/`, which is excluded from Git so personal notes are not pushed to GitHub. Future work may add video explanations based on the student's notes.

Scanned PDFs that contain only images need OCR, which is not included yet.

## Optional AI mode

By default the app uses simple rule-based generators. To have Claude write the study guide, quiz and flashcards instead, set an API key before starting the backend:

```powershell
$env:ANTHROPIC_API_KEY = "your-key"
.\.venv\Scripts\python.exe -m uvicorn api:app --app-dir backend\app --port 8000
```

The header badge shows "AI enabled" when a key is found. If an AI call fails, the app quietly falls back to the basic generators. Notes are sent to Anthropic only when you tick the AI option for a pack.

Other features: library search, delete, progress stats per pack, keyboard shortcuts for flashcards (Space to flip, 1 = missed, 2 = remembered), flashcard CSV export for Anki, and dark mode that follows your system setting.
