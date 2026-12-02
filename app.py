import os
import re
import time
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from pypdf import PdfReader
import streamlit as st

load_dotenv()

st.set_page_config(page_title="Chat with Your PDF", page_icon="📄")
st.title("📄 Chat with Your PDF")

MODELS_TO_TRY = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]
ENV_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()


def format_chat_as_markdown(messages: list[dict]) -> str:
    lines = ["# Chat with Your PDF Export\n"]
    for msg in messages:
        role = "You" if msg["role"] == "user" else "Assistant"
        lines.append(f"## {role}\n\n{msg['content']}\n")
    return "\n".join(lines)


with st.sidebar:
    st.header("Setup")
    if ENV_API_KEY:
        api_key = ENV_API_KEY
        st.success("Using `GEMINI_API_KEY` from `.env`")
    else:
        api_key = st.text_input("Enter your Gemini API Key", type="password")

    uploaded_files = st.file_uploader(
        "Upload PDF(s)", type=["pdf"], accept_multiple_files=True
    )
    max_pages_to_send = st.slider(
        "Max relevant pages per question",
        min_value=3,
        max_value=20,
        value=8,
        help="Limits prompt size on larger PDFs for faster responses.",
    )

    if "messages" not in st.session_state:
        st.session_state.messages = []

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Clear Chat", use_container_width=True):
            st.session_state.messages = []
            st.session_state.pop("last_matched_pages", None)
            st.rerun()
    with col2:
        st.download_button(
            label="Download",
            data=format_chat_as_markdown(st.session_state.messages),
            file_name="pdf_chat_history.md",
            mime="text/markdown",
            disabled=len(st.session_state.messages) == 0,
            use_container_width=True,
        )


@st.cache_data
def extract_all_pdf_pages(files) -> list[tuple[str, int, str]]:
    """Returns list of (filename, page_number, text)."""
    all_pages = []
    for file in files:
        reader = PdfReader(file)
        for page_num, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            all_pages.append((file.name, page_num, text))
    return all_pages


def select_relevant_pages(
    pages: list[tuple[str, int, str]], question: str, limit: int
) -> list[tuple[str, int, str]]:
    non_empty = [(fn, p, t) for fn, p, t in pages if t]
    if not non_empty:
        return []

    if len(non_empty) <= limit:
        return non_empty

    keywords = set(re.findall(r"\b[a-zA-Z0-9]{3,}\b", question.lower()))
    if not keywords:
        return non_empty[:limit]

    scored = []
    for fn, page_num, text in non_empty:
        lower_text = text.lower()
        score = sum(lower_text.count(word) for word in keywords)
        scored.append((score, fn, page_num, text))

    scored.sort(key=lambda item: (-item[0], item[1], item[2]))
    return [(fn, p, t) for _, fn, p, t in scored[:limit]]


def ask_gemini_with_fallback(
    client: genai.Client, prompt: str, system_rules: str
) -> str:
    last_error = None

    for model_name in MODELS_TO_TRY:
        for attempt in range(2):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_rules,
                        temperature=0.2,
                    ),
                )
                return response.text or "Model returned an empty response."
            except errors.APIError as e:
                last_error = e
                if e.code == 503 and attempt == 0:
                    time.sleep(1)
                    continue
                break
            except Exception as e:
                return f"⚠️ Unexpected Error: {e}"

    return (
        "⚠️ The Gemini service is temporarily busy (503). Please wait a few "
        f"seconds and try again. (Details: {last_error})"
    )


for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if uploaded_files and api_key:
    all_pages = extract_all_pdf_pages(uploaded_files)
    total_chars = sum(len(t) for _, _, t in all_pages)
    file_names = ", ".join(f"`{f.name}`" for f in uploaded_files)
    st.caption(
        f"Loaded {file_names} — {len(all_pages)} total pages, {total_chars:,} characters"
    )

    if total_chars == 0:
        st.warning(
            "No selectable text was found in the uploaded PDF(s). They may be scanned or image-based."
        )

    if "last_matched_pages" in st.session_state and st.session_state.last_matched_pages:
        with st.expander("View pages sent to Gemini on last question"):
            for fn, p, t in st.session_state.last_matched_pages:
                st.markdown(f"**{fn} — Page {p}** ({len(t):,} chars)")
                st.text(t[:500] + ("..." if len(t) > 500 else ""))

    if user_question := st.chat_input("Ask a question about your PDF(s)..."):
        st.session_state.messages.append({"role": "user", "content": user_question})
        with st.chat_message("user"):
            st.markdown(user_question)

        selected_pages = select_relevant_pages(
            all_pages, user_question, max_pages_to_send
        )
        st.session_state.last_matched_pages = selected_pages

        excerpts = "\n\n".join(
            f"--- FILE: {fn} | PAGE {p} ---\n{t}"
            for fn, p, t in selected_pages
        )

        system_rules = (
            "You are a precise document assistant. Answer using ONLY the "
            "provided PDF excerpts. Cite exact file name and page number like "
            "(Page 2) or (notes.pdf, Page 2). If the answer is not in the "
            "provided text, reply: "
            "'I cannot find that information in the uploaded PDF.'"
        )

        full_prompt = (
            f"PDF EXCERPTS:\n{excerpts}\n\nUSER QUESTION: {user_question}"
        )

        client = genai.Client(api_key=api_key.strip())

        with st.chat_message("assistant"):
            with st.spinner("Searching documents..."):
                answer = ask_gemini_with_fallback(client, full_prompt, system_rules)
            st.markdown(answer)

        st.session_state.messages.append({"role": "assistant", "content": answer})
        st.rerun()

else:
    st.info(
        "👈 Provide a Gemini API key and upload one or more PDFs in the sidebar to begin."
    )