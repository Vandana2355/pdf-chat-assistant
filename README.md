# 📄 Chat with Your PDF (Gemini + Streamlit)

An interactive document Q&A web application built with Python, Streamlit, `pypdf`, and the Google GenAI SDK. Users can upload one or more PDF files, ask natural-language questions, and receive grounded answers with exact file and page citations.

## ✨ Key Features
- Multi-PDF Support & Grounded Citations: Extracts text page-by-page and instructs Gemini to answer strictly from the uploaded documents with exact file and page references.
- Smart Keyword Page Selection: Scores and selects the most relevant pages for each question to reduce token usage and improve response speed.
- Matched-Page Inspector: Displays a collapsible preview of the exact pages sent to the model for transparency.
- Resilient Error Handling: Automatically retries and falls back across Gemini models if temporary `503` server spikes occur.
- Chat History Management: Includes one-click chat reset and Markdown (`.md`) conversation export.

## 🛠️ Tech Stack
- Frontend / UI: Streamlit
- LLM SDK: Google GenAI (`google-genai`)
- PDF Parsing: `pypdf`
- Environment Management: `python-dotenv`

## 📸 Demo Screenshots

![Upload & Chat Interface](assets/output1.PNG)

![Grounded Answer with Citations](assets/output2.PNG)

![Matched-Page Inspector](assets/output3.PNG)

![Chat History & Export](assets/output4.PNG)