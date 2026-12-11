"""
EduMind AI - Streamlit Application
------------------------------------
Single-upload AI study companion powering Summarize Notes, Explain Concept,
Improve Answer, Generate Quiz, and Ask My Notes (RAG) from one PDF/TXT upload.
"""

import streamlit as st

from services.ai_service import AIServiceError, generate_ai_response
from services.quiz_service import QuizServiceError, generate_quiz
from services.rag_service import MAX_UPLOADED_TEXT_CHARS, RAGServiceError, StudySession

MAX_INPUT_LENGTH = 6000
MIN_INPUT_LENGTH = 10

MODULES = {
    "summarize": {
        "index": "01",
        "icon": "📝",
        "title": "Summarize Notes",
        "desc": "Turn long notes or your uploaded PDF into a clean, structured summary.",
    },
    "explain": {
        "index": "02",
        "icon": "💡",
        "title": "Explain Concept",
        "desc": "Get a plain-language walkthrough grounded in your study material.",
    },
    "improve": {
        "index": "03",
        "icon": "✍️",
        "title": "Improve Answer",
        "desc": "Sharpen a written answer using your uploaded notes as reference.",
    },
    "quiz": {
        "index": "04",
        "icon": "❓",
        "title": "Generate Quiz",
        "desc": "Turn your study notes or uploaded PDF into an interactive quiz.",
    },
    "rag": {
        "index": "05",
        "icon": "📚",
        "title": "Ask My Notes",
        "desc": "Ask page-cited questions grounded in your uploaded PDF or TXT.",
    },
}


def init_state():
    """Initialize isolated per-user session state."""
    if "study_session" not in st.session_state:
        st.session_state.study_session = StudySession()
    if "active_mode" not in st.session_state:
        st.session_state.active_mode = None
    if "manual_mode" not in st.session_state:
        st.session_state.manual_mode = False
    if "ai_outputs" not in st.session_state:
        st.session_state.ai_outputs = {}
    if "quiz_data" not in st.session_state:
        st.session_state.quiz_data = None
    if "quiz_submitted" not in st.session_state:
        st.session_state.quiz_submitted = False
    if "quiz_selections" not in st.session_state:
        st.session_state.quiz_selections = {}
    if "rag_result" not in st.session_state:
        st.session_state.rag_result = None


def inject_styles():
    """Apply clean EduMind AI styling matching the dashboard palette."""
    st.markdown(
        """
        <style>
          .stApp {
            background-color: #EEF0F6;
            background-image: radial-gradient(circle at 1px 1px, rgba(27,35,64,0.06) 1px, transparent 0);
            background-size: 22px 22px;
          }
          .block-container {
            max-width: 980px;
            padding-top: 4.5rem;
            padding-bottom: 3rem;
          }
          header[data-testid="stHeader"] {
            background: rgba(238, 240, 246, 0.85);
            backdrop-filter: blur(6px);
          }
          .sm-topbar {
            display: flex;
            align-items: center;
            gap: 12px;
            padding-bottom: 0.5rem;
            border-bottom: 1px solid #D9DDEA;
            margin-bottom: 1.25rem;
          }
          .sm-mark {
            width: 40px;
            height: 40px;
            border-radius: 10px;
            background: #1B2340;
            color: #FCEBC7;
            font-family: ui-monospace, monospace;
            font-weight: 700;
            font-size: 14px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
          }
          .sm-brand-name {
            font-family: Georgia, serif;
            font-weight: 700;
            font-size: 20px;
            color: #1B2340;
            line-height: 1.1;
          }
          .sm-brand-name em {
            font-style: normal;
            color: #C97F1C;
          }
          .sm-tagline {
            font-family: ui-monospace, monospace;
            font-size: 12px;
            color: #8A93B3;
          }
          .sm-eyebrow {
            font-family: ui-monospace, monospace;
            font-size: 12px;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #C97F1C;
            margin: 0 0 6px;
          }
          .sm-hero-title {
            font-family: Georgia, serif;
            font-weight: 700;
            font-size: clamp(30px, 4.5vw, 44px);
            color: #1B2340;
            line-height: 1.1;
            margin: 0 0 10px;
          }
          .sm-hl {
            background: linear-gradient(180deg, transparent 58%, rgba(232,163,61,0.5) 58%);
            padding: 0 4px;
            border-radius: 3px;
          }
          .sm-subtitle {
            color: #545E80;
            font-size: 16px;
            margin: 0 0 20px;
          }
          .sm-doc-banner {
            background: #EEF8F1;
            border: 1px solid #C6E6D1;
            color: #1E5E3A;
            border-radius: 10px;
            padding: 12px 16px;
            font-size: 14px;
            font-weight: 500;
            margin: 8px 0 14px;
          }
          .sm-source-pill {
            display: inline-block;
            font-family: ui-monospace, monospace;
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            padding: 3px 8px;
            border-radius: 6px;
            background: #EEF8F1;
            color: #1E5E3A;
            margin-right: 8px;
          }
          .sm-card-meta {
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-family: ui-monospace, monospace;
            font-size: 12px;
            color: #8A93B3;
            margin-bottom: 6px;
          }
          .sm-card-title {
            font-family: Georgia, serif;
            font-size: 18px;
            font-weight: 700;
            color: #1B2340;
            margin: 4px 0;
          }
          .sm-card-desc {
            font-size: 13.5px;
            color: #545E80;
            min-height: 40px;
            margin-bottom: 10px;
          }
          .sm-ready-badge {
            display: inline-block;
            padding: 3px 9px;
            border-radius: 999px;
            background: #EEF8F1;
            color: #1E5E3A;
            font-family: ui-monospace, monospace;
            font-size: 11px;
            margin-bottom: 10px;
          }
          .sm-feedback-ok {
            background: #E8F5EC;
            color: #2E8B57;
            padding: 10px 12px;
            border-radius: 8px;
            font-size: 14px;
            margin-bottom: 12px;
          }
          .sm-feedback-bad {
            background: #FBE7E4;
            color: #B8433A;
            padding: 10px 12px;
            border-radius: 8px;
            font-size: 14px;
            margin-bottom: 12px;
          }
        </style>
        """,
        unsafe_allow_html=True,
    )


def go_home():
    st.session_state.active_mode = None
    st.session_state.manual_mode = False


def open_module(mode):
    st.session_state.active_mode = mode
    st.session_state.manual_mode = False


def render_topbar(show_home_btn):
    col_brand, col_nav = st.columns([5, 1])
    with col_brand:
        st.markdown(
            """
            <div class="sm-topbar">
              <div class="sm-mark">EM</div>
              <div>
                <div class="sm-brand-name">EduMind <em>AI</em></div>
                <div class="sm-tagline">Your AI-powered study companion</div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col_nav:
        if show_home_btn:
            st.button("← Home", key="top_home_btn", use_container_width=True, on_click=go_home)


def handle_upload(session, uploaded_file):
    if uploaded_file is None:
        st.error("Please choose a PDF or TXT study file first.")
        return
    with st.spinner("Reading and indexing your study material..."):
        try:
            doc = session.process_bytes(uploaded_file.name, uploaded_file.getvalue())
            st.success(f"{doc['filename']} is ready ({doc['pages']} pages, {doc['chunks']} sections indexed).")
            st.rerun()
        except (RAGServiceError, AIServiceError) as exc:
            st.error(str(exc))
        except Exception:
            st.error("The study material could not be processed. Please try again.")


def render_upload_card(session, key_prefix="home"):
    doc = session.get_status()
    with st.container(border=True):
        st.markdown('<p class="sm-eyebrow">Single Upload • Use Everywhere</p>', unsafe_allow_html=True)
        st.markdown(
            "**Upload your study PDF or TXT once** — Summarize, Explain, Improve, Quiz, and Ask My Notes all work directly from it."
        )
        col_file, col_btn = st.columns([4, 1], vertical_alignment="bottom")
        with col_file:
            uploaded = st.file_uploader(
                "Study file (PDF or TXT, max 10 MB)",
                type=["pdf", "txt"],
                key=f"{key_prefix}_uploader",
                label_visibility="collapsed",
            )
        with col_btn:
            if st.button("Upload & Unlock", key=f"{key_prefix}_upload_btn", type="primary", use_container_width=True):
                handle_upload(session, uploaded)

        if doc:
            page_word = "page" if doc["pages"] == 1 else "pages"
            sec_word = "section" if doc["chunks"] == 1 else "sections"
            c_info, c_clear = st.columns([5, 1], vertical_alignment="center")
            with c_info:
                st.markdown(
                    f'<div class="sm-doc-banner">● Active notes: <strong>{doc["filename"]}</strong> '
                    f'• {doc["pages"]} {page_word} • {doc["chunks"]} {sec_word} ready across all tools</div>',
                    unsafe_allow_html=True,
                )
            with c_clear:
                if st.button("Clear File", key=f"{key_prefix}_clear_btn", use_container_width=True):
                    session.clear()
                    st.session_state.rag_result = None
                    st.rerun()


def render_home(session):
    st.markdown('<p class="sm-eyebrow">Five tools. One desk.</p>', unsafe_allow_html=True)
    st.markdown('<h1 class="sm-hero-title">Study smarter <span class="sm-hl">with AI</span></h1>', unsafe_allow_html=True)
    st.markdown(
        '<p class="sm-subtitle">Upload one study PDF or TXT once to power every tool below, or open any module to paste notes manually.</p>',
        unsafe_allow_html=True,
    )

    render_upload_card(session, key_prefix="home")

    has_doc = session.get_status() is not None
    row1 = st.columns(3, gap="medium")
    for col, key in zip(row1, ["summarize", "explain", "improve"]):
        mod = MODULES[key]
        with col:
            with st.container(border=True):
                badge = '<span class="sm-ready-badge">Ready from uploaded file</span>' if has_doc else ""
                st.markdown(
                    f'<div class="sm-card-meta"><span>{mod["icon"]}</span><span>{mod["index"]}</span></div>'
                    f'<div class="sm-card-title">{mod["title"]}</div>'
                    f'<div class="sm-card-desc">{mod["desc"]}</div>{badge}',
                    unsafe_allow_html=True,
                )
                st.button(f"Open {mod['title']}", key=f"card_{key}", use_container_width=True, on_click=open_module, args=(key,))

    row2 = st.columns(2, gap="medium")
    for col, key in zip(row2, ["quiz", "rag"]):
        mod = MODULES[key]
        with col:
            with st.container(border=True):
                badge = '<span class="sm-ready-badge">Ready from uploaded file</span>' if has_doc else ""
                st.markdown(
                    f'<div class="sm-card-meta"><span>{mod["icon"]}</span><span>{mod["index"]}</span></div>'
                    f'<div class="sm-card-title">{mod["title"]}</div>'
                    f'<div class="sm-card-desc">{mod["desc"]}</div>{badge}',
                    unsafe_allow_html=True,
                )
                st.button(f"Open {mod['title']}", key=f"card_{key}", use_container_width=True, on_click=open_module, args=(key,))


def render_source_toggle(doc):
    c_banner, c_toggle = st.columns([4, 2], vertical_alignment="center")
    with c_toggle:
        manual = st.toggle("Use manual text instead", key="manual_mode")
    with c_banner:
        if manual:
            st.info(f"Manual Text Mode — uploaded file paused ({doc['filename']})")
        else:
            page_word = "page" if doc["pages"] == 1 else "pages"
            st.markdown(
                f'<div><span class="sm-source-pill">Using Uploaded File</span> '
                f'<strong>{doc["filename"]}</strong> ({doc["pages"]} {page_word})</div>',
                unsafe_allow_html=True,
            )
    return not manual


def render_standard_module(session, mode):
    doc = session.get_document()
    use_uploaded = render_source_toggle(doc) if doc else False

    if mode == "summarize":
        label = "Optional focus instructions" if use_uploaded else "Your study notes"
        placeholder = (
            "Optional: leave blank to summarize the whole uploaded file, or specify topics to focus on..."
            if use_uploaded
            else "Paste your study notes here..."
        )
        btn_label = "Summarize File" if use_uploaded else "Generate Summary"
    elif mode == "explain":
        label = "Concept from your file (optional)" if use_uploaded else "Concept or topic"
        placeholder = (
            "Enter a concept from your uploaded file (or leave blank to explain the main concepts)..."
            if use_uploaded
            else "Enter a concept you want explained..."
        )
        btn_label = "Explain from File" if use_uploaded else "Explain Concept"
    else:
        label = "Your written answer (verified against your uploaded file)" if use_uploaded else "Your written answer"
        placeholder = (
            "Write or paste your answer (at least 10 characters) to improve using your uploaded notes..."
            if use_uploaded
            else "Paste your written answer here (at least 10 characters)..."
        )
        btn_label = "Improve with File" if use_uploaded else "Improve Answer"

    content = st.text_area(label, height=180, max_chars=MAX_INPUT_LENGTH, placeholder=placeholder, key=f"input_{mode}").strip()

    if st.button(btn_label, type="primary", key=f"run_{mode}"):
        if not use_uploaded and len(content) < MIN_INPUT_LENGTH:
            st.error("Please provide at least 10 characters of content.")
        elif use_uploaded and mode == "improve" and len(content) < MIN_INPUT_LENGTH:
            st.error("Please enter your written answer (at least 10 characters) to improve.")
        else:
            reference_context = None
            if use_uploaded:
                if mode == "improve" or (mode == "explain" and content):
                    reference_context = session.get_relevant_context(content, top_k=4) or doc["full_text"][:MAX_UPLOADED_TEXT_CHARS]
                else:
                    reference_context = doc["full_text"][:MAX_UPLOADED_TEXT_CHARS]
            with st.spinner("Generating AI response..."):
                try:
                    st.session_state.ai_outputs[mode] = generate_ai_response(mode, content, reference_context=reference_context)
                except AIServiceError as exc:
                    st.error(str(exc))
                except Exception:
                    st.error("Something went wrong on our end. Please try again.")

    if mode in st.session_state.ai_outputs:
        with st.container(border=True):
            st.subheader("AI Response")
            st.markdown(st.session_state.ai_outputs[mode])


def render_quiz_module(session):
    doc = session.get_document()
    use_uploaded = render_source_toggle(doc) if doc else False

    label = "Optional topic focus" if use_uploaded else "Study notes"
    placeholder = (
        "Optional: leave blank to generate questions from the entire uploaded file, or enter a topic..."
        if use_uploaded
        else "Paste your study notes here to generate a quiz..."
    )
    notes = st.text_area(label, height=160, max_chars=MAX_INPUT_LENGTH, placeholder=placeholder, key="quiz_notes").strip()

    c1, c2 = st.columns(2)
    with c1:
        num_questions = st.selectbox("Questions", [5, 10, 15], index=0, key="quiz_count")
    with c2:
        difficulty = st.selectbox("Difficulty", ["easy", "medium", "hard"], index=1, format_func=str.title, key="quiz_diff")

    btn_label = "Generate Quiz from File" if use_uploaded else "Generate Quiz"
    if st.button(btn_label, type="primary", key="quiz_generate_btn"):
        if not use_uploaded and len(notes) < MIN_INPUT_LENGTH:
            st.error("Please provide at least 10 characters of study material.")
        else:
            source_text = doc["full_text"][:MAX_UPLOADED_TEXT_CHARS] if use_uploaded else notes
            focus = notes if use_uploaded else ""
            with st.spinner("Creating your quiz..."):
                try:
                    st.session_state.quiz_data = generate_quiz(source_text, num_questions, difficulty, focus=focus)
                    st.session_state.quiz_submitted = False
                    st.session_state.quiz_selections = {}
                except (QuizServiceError, AIServiceError) as exc:
                    st.error(str(exc))
                except Exception:
                    st.error("Something went wrong while creating the quiz. Please try again.")

    if st.session_state.quiz_data:
        questions = st.session_state.quiz_data["questions"]
        with st.container(border=True):
            st.subheader("Your Quiz")
            for idx, q in enumerate(questions):
                choice = st.radio(
                    f"{idx + 1}. {q['question']}",
                    options=list(range(len(q["options"]))),
                    format_func=lambda opt_idx, opts=q["options"]: opts[opt_idx],
                    index=None,
                    key=f"quiz_q_{idx}",
                    disabled=st.session_state.quiz_submitted,
                )
                st.session_state.quiz_selections[idx] = choice
                if st.session_state.quiz_submitted:
                    is_ok = choice == q["correct_answer"]
                    correct_text = q["options"][q["correct_answer"]]
                    if is_ok:
                        st.markdown(
                            f'<div class="sm-feedback-ok"><strong>Correct.</strong> {correct_text}. {q["explanation"]}</div>',
                            unsafe_allow_html=True,
                        )
                    else:
                        st.markdown(
                            f'<div class="sm-feedback-bad"><strong>Incorrect.</strong> Correct answer: {correct_text}. {q["explanation"]}</div>',
                            unsafe_allow_html=True,
                        )

            if not st.session_state.quiz_submitted:
                if st.button("Submit Quiz", type="primary", key="submit_quiz_btn"):
                    st.session_state.quiz_submitted = True
                    st.rerun()
            else:
                score = sum(
                    1 for idx, q in enumerate(questions) if st.session_state.quiz_selections.get(idx) == q["correct_answer"]
                )
                st.success(f"Your score: {score} / {len(questions)}")


def render_rag_module(session):
    render_upload_card(session, key_prefix="rag")
    question = st.text_area(
        "Your question",
        height=110,
        max_chars=1500,
        placeholder="Ask anything based on your uploaded notes...",
        key="rag_question_input",
    ).strip()

    if st.button("Ask Question", type="primary", key="rag_ask_btn"):
        if not question:
            st.error("Please enter a question.")
        else:
            with st.spinner("Searching your notes and generating answer..."):
                try:
                    st.session_state.rag_result = session.ask(question)
                except (RAGServiceError, AIServiceError) as exc:
                    st.error(str(exc))
                except Exception:
                    st.error("Something went wrong while answering your question. Please try again.")

    if st.session_state.rag_result:
        res = st.session_state.rag_result
        with st.container(border=True):
            st.subheader("Answer from your notes")
            st.markdown(res["answer"])
            sources_text = "; ".join(f"{s['filename']}, page {s['page']}" for s in res["sources"])
            st.caption(f"Sources: {sources_text}")


def main():
    st.set_page_config(page_title="EduMind AI", page_icon="📚", layout="wide")
    init_state()
    inject_styles()

    session = st.session_state.study_session
    active_mode = st.session_state.active_mode
    render_topbar(show_home_btn=active_mode is not None)

    if active_mode is None:
        render_home(session)
        return

    mod = MODULES[active_mode]
    with st.container(border=True):
        st.button("← Back", key="ws_back_btn", on_click=go_home)
        st.markdown(f"### {mod['icon']} {mod['title']}")
        st.caption(mod["desc"])

        if active_mode in ("summarize", "explain", "improve"):
            render_standard_module(session, active_mode)
        elif active_mode == "quiz":
            render_quiz_module(session)
        elif active_mode == "rag":
            render_rag_module(session)


if __name__ == "__main__":
    main()
