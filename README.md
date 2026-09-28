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
.\.venv\Scripts\python.exe app\main.py
```

Enter a topic. Then provide a `.docx` or text-based `.pdf` path, or press Enter to paste notes. Guides are saved under `guides/`; you can take a five-question multiple-choice quiz and review up to ten flashcards from the notes.

## Browser app

Start the local browser interface:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app\web_app.py
```

The browser app lets students choose a subject, enter a topic, and paste or upload their own notes. It creates a downloadable study guide, a five-question quiz, and flashcards. Study packs are saved in a local library on the same computer, using SQLite. The `data/` folder is excluded from Git so personal notes are not pushed to GitHub. Future work may add video explanations based on the student's notes.

Scanned PDFs that contain only images need OCR, which is not included yet.
