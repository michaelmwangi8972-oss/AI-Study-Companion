import re
import tempfile
from pathlib import Path

import streamlit as st

from document_reader import extract_document_text
from study_guide import generate_study_guide


st.set_page_config(page_title="AI Study Companion", page_icon="📚")
st.title("AI Study Companion")
st.write("Turn your notes into a study guide.")

with st.form("study_guide_form"):
    topic = st.text_input("What topic are you studying?")
    notes = st.text_area("Paste your notes", height=220)
    uploaded_file = st.file_uploader(
        "Or upload a Word (.docx) or text-based PDF (.pdf) file",
        type=["docx", "pdf"],
    )
    submitted = st.form_submit_button("Create study guide")

if submitted:
    if not topic.strip():
        st.error("Enter a topic first.")
    elif uploaded_file and notes.strip():
        st.error("Please paste notes or upload a file, not both.")
    else:
        try:
            if uploaded_file:
                suffix = Path(uploaded_file.name).suffix.lower()
                with tempfile.TemporaryDirectory() as temp_folder:
                    file_path = Path(temp_folder) / f"uploaded_notes{suffix}"
                    file_path.write_bytes(uploaded_file.getvalue())
                    source_notes = extract_document_text(str(file_path))
            else:
                source_notes = notes.strip()

            if not source_notes:
                st.error("Paste some notes or upload a document first.")
            else:
                guide = generate_study_guide(topic.strip(), source_notes)
                st.subheader("Your study guide")
                st.text(guide)

                safe_topic = re.sub(r"[^\w-]+", "_", topic.strip().lower()).strip("_")
                if not safe_topic:
                    safe_topic = "study_guide"
                st.download_button(
                    "Download study guide",
                    data=guide,
                    file_name=f"{safe_topic}_study_guide.txt",
                    mime="text/plain",
                )
        except (FileNotFoundError, ValueError) as error:
            st.error(f"Could not read those notes: {error}")
