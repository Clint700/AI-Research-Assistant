import streamlit as st
from engine import PaperStore, answer_question, generate_lit_review
from prompts import SYSTEM_QA, USER_QA_TEMPLATE, SYSTEM_LIT_REVIEW, USER_LIT_REVIEW_TEMPLATE

st.set_page_config(page_title="AI Research Assistant", page_icon="📚", layout="wide")

# ---- styling ----
st.markdown("""
<style>
:root { --bg:#0f172a; --card:#111827; --ink:#e2e8f0; --muted:#94a3b8; --accent:#14b8a6; }
html, body, [data-testid="stAppViewContainer"] { background: var(--bg); color: var(--ink); }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.0rem; }
.card { background: var(--card); border:1px solid rgba(20,184,166,.25); border-radius:14px; padding:14px 16px; }
small.muted { color: var(--muted); }
textarea, input { background: #0f172a !important; }
</style>
""", unsafe_allow_html=True)

st.title("📚 AI Research Assistant for Literature Review")
st.caption("Upload papers → ask questions → auto-draft a literature review.")

# state
if "store" not in st.session_state:
    st.session_state["store"] = PaperStore()
if "last_answer" not in st.session_state:
    st.session_state["last_answer"] = ""

col_left, col_right = st.columns([1.1, 1])

# ---------- LEFT: upload + QA ----------
with col_left:
    st.subheader("1. Upload PDFs")
    uploaded = st.file_uploader("Upload 1 or more research PDFs", type=["pdf"], accept_multiple_files=True)
    if uploaded:
        for f in uploaded:
            st.session_state["store"].add_pdf(f, f.name)
        st.success(f"Loaded {len(uploaded)} PDF(s). You can now ask questions.")

    st.subheader("2. Ask about the papers")
    question = st.text_area("Research question / query", height=120, placeholder="e.g. What methods are commonly used for fake news detection?")

    if st.button("Answer from papers", type="primary"):
        if not question.strip():
            st.error("Please type a question.")
        else:
            with st.spinner("Reading your papers…"):
                ans = answer_question(st.session_state["store"], question, SYSTEM_QA, USER_QA_TEMPLATE)
            st.session_state["last_answer"] = ans

    if st.session_state["last_answer"]:
        st.markdown("#### Answer")
        st.markdown(f"<div class='card'>{st.session_state['last_answer']}</div>", unsafe_allow_html=True)

# ---------- RIGHT: lit review ----------
with col_right:
    st.subheader("3. Generate literature review draft")
    st.write("This will synthesise across all uploaded papers.")
    if st.button("Generate draft"):
        with st.spinner("Synthesising papers…"):
            draft = generate_lit_review(st.session_state["store"], SYSTEM_LIT_REVIEW, USER_LIT_REVIEW_TEMPLATE)
        st.markdown("#### Draft")
        st.markdown(f"<div class='card' style='max-height:420px; overflow-y:auto'>{draft}</div>", unsafe_allow_html=True)

    st.markdown("#### Tips")
    st.markdown(
        "<small class='muted'>• Upload 3–10 papers for better synthesis.<br>"
        "• Ask focused questions (methods, datasets, limitations).<br>"
        "• You can copy the draft straight into your report and refine.</small>",
        unsafe_allow_html=True,
    )