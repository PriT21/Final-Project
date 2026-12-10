import requests
import streamlit as st

st.set_page_config(
    page_title="KnowledgeHub | Northstar Assurance",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = """
<style>
    :root {
        --bg-cream: #FAF6F0;
        --bg-ivory: #F2ECE1;
        --green-deep: #1B4332;
        --green-sage: #2D6A4F;
        --ink: #1E2923;
        --muted: #4A5D52;
        --border-sand: #D5CBB8;
        --gold-yellow: #F4D35E;
    }

    .stApp, [data-testid="stAppViewContainer"] {
        background-color: var(--bg-cream) !important;
        color: var(--ink) !important;
    }

    [data-testid="stHeader"] {
        background-color: var(--bg-cream) !important;
        border-bottom: 1px solid var(--border-sand);
    }

    [data-testid="stSidebar"] {
        background-color: var(--bg-ivory) !important;
        border-right: 1px solid var(--border-sand);
    }

    [data-testid="stCaptionContainer"] p {
        color: var(--muted) !important;
    }

    .stTextInput input,
    .stTextArea textarea,
    .stSelectbox div[data-baseweb="select"] > div,
    .stMultiSelect div[data-baseweb="select"] > div {
        background-color: #FFFFFF !important;
        color: var(--ink) !important;
        border: 1px solid var(--border-sand) !important;
        border-radius: 8px !important;
    }

    .kh-hero {
        background: linear-gradient(135deg, #163829 0%, #1B4332 55%, #2D6A4F 100%);
        padding: 1.5rem 2rem;
        border-radius: 16px;
        margin-bottom: 1.25rem;
        border: 1px solid #122E22;
        box-shadow: 0 8px 22px rgba(27, 67, 50, 0.16);
    }
    .kh-hero h1 {
        margin: 0;
        font-size: 1.95rem;
        font-weight: 800 !important;
        letter-spacing: -0.02em;
        color: var(--gold-yellow) !important;
    }
    .kh-hero p {
        margin: 0.4rem 0 0 0;
        font-size: 0.95rem;
        color: #FAF6F0 !important;
    }

    .kh-card {
        background-color: #FFFFFF;
        border: 1px solid var(--border-sand);
        border-left: 4px solid var(--green-deep);
        border-radius: 12px;
        padding: 1.1rem 1.25rem;
        margin-bottom: 0.9rem;
        box-shadow: 0 2px 8px rgba(30, 41, 35, 0.05);
        color: var(--ink) !important;
    }

    .kh-badge {
        display: inline-block;
        padding: 0.22rem 0.65rem;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 600;
        background-color: #E6EFE9;
        color: #1B4332 !important;
        border: 1px solid #C2D6C9;
        margin-right: 0.4rem;
    }
    .kh-badge-warn {
        background-color: #FBF1E4;
        color: #8A531E !important;
        border: 1px solid #E5C8A6;
    }

    .stButton > button {
        background-color: var(--green-deep) !important;
        color: #FAF6F0 !important;
        border: none !important;
        border-radius: 8px !important;
        font-weight: 600 !important;
        padding: 0.5rem 1.15rem !important;
    }
    .stButton > button:hover {
        background-color: var(--green-sage) !important;
        color: #FAF6F0 !important;
    }
    .stButton > button * {
        color: #FAF6F0 !important;
    }

    div[data-baseweb="tab-list"] {
        gap: 0.45rem;
        border-bottom: 2px solid var(--border-sand);
        padding-bottom: 0.15rem;
    }
    button[data-baseweb="tab"] {
        background-color: #F2ECE1 !important;
        color: #1B4332 !important;
        font-weight: 600 !important;
        border-radius: 8px 8px 0 0 !important;
        padding: 0.5rem 1rem !important;
        border: 1px solid var(--border-sand) !important;
        border-bottom: none !important;
    }
    button[data-baseweb="tab"] * {
        color: #1B4332 !important;
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        background-color: var(--green-deep) !important;
        color: #FAF6F0 !important;
        border-color: var(--green-deep) !important;
    }
    button[data-baseweb="tab"][aria-selected="true"] * {
        color: #FAF6F0 !important;
    }
</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def api_call(method: str, base_url: str, path: str, json_body: dict | None = None, params: dict | None = None):
    url = f"{base_url.rstrip('/')}{path}"
    try:
        resp = requests.request(method, url, json=json_body, params=params, timeout=60)
        if resp.ok:
            return resp.json(), None
        return None, f"HTTP {resp.status_code}: {resp.text}"
    except requests.RequestException as exc:
        return None, f"Connection error: {exc}"


with st.sidebar:
    st.markdown("### 🌿 Controls")
    base_url = st.text_input("API URL", value="http://127.0.0.1:8000")

    health_data, _ = api_call("GET", base_url, "/health")
    if health_data and health_data.get("status") == "ok":
        st.markdown('<span class="kh-badge">● API Online</span>', unsafe_allow_html=True)
    else:
        st.markdown('<span class="kh-badge kh-badge-warn">● API Offline</span>', unsafe_allow_html=True)

    st.divider()
    role = st.selectbox("User Role", options=["claims_officer", "claims_reviewer"], index=0)
    department = st.text_input("Department Filter", value="")
    session_id = st.text_input("Session ID", value="demo-session-1")

    col_s1, col_s2 = st.columns(2)
    with col_s1:
        if st.button("View Session", use_container_width=True):
            data, err = api_call("GET", base_url, f"/sessions/{session_id}")
            if err:
                st.error(err)
            else:
                st.session_state["session_preview"] = data
    with col_s2:
        if st.button("Clear Session", use_container_width=True):
            data, err = api_call("DELETE", base_url, f"/sessions/{session_id}")
            if err:
                st.error(err)
            else:
                st.success("Session cleared")
                st.session_state.pop("session_preview", None)

    if "session_preview" in st.session_state:
        with st.expander("Session History", expanded=False):
            st.json(st.session_state["session_preview"])

    st.divider()
    if st.button("Run Ingestion", use_container_width=True):
        with st.spinner("Ingesting documents..."):
            data, err = api_call("POST", base_url, "/ingestion/run")
        if err:
            st.error(err)
        else:
            st.success("Ingestion complete")
            st.json(data)


st.markdown(
    """
    <div class="kh-hero">
        <h1>🌿 Northstar Assurance — KnowledgeHub</h1>
        <p>Motor Claims Resolution Assistant • Grounded RAG & Human-in-the-Loop Review</p>
    </div>
    """,
    unsafe_allow_html=True,
)

tab_qa, tab_search, tab_assist, tab_workflow, tab_audit = st.tabs(
    [
        "💬 Knowledge Q&A",
        "🔍 Document Search",
        "🤖 Claims Assistant",
        "⚖️ Assessment & Review",
        "📜 Case Audit",
    ]
)

with tab_qa:
    st.subheader("Grounded Knowledge Q&A")

    q_col1, q_col2 = st.columns([3, 1])
    with q_col1:
        qa_question = st.text_area(
            "Ask a policy, SOP, or claims question",
            placeholder="e.g., What is the deductible for own-damage accidents under POL-001?",
            height=110,
        )
    with q_col2:
        qa_method = st.selectbox("Retrieval Method", ["hybrid", "rerank", "dense", "bm25"], key="qa_method")
        qa_top_k = st.slider("Top K", min_value=1, max_value=10, value=5, key="qa_top_k")
        qa_sources = st.multiselect(
            "Source Types",
            options=["policy", "sop", "historical_claim"],
            default=[],
            key="qa_sources",
        )

    if st.button("Ask KnowledgeHub", key="btn_qa") and qa_question.strip():
        payload = {
            "question": qa_question.strip(),
            "source_types": qa_sources or None,
            "top_k": qa_top_k,
            "session_id": session_id.strip() or None,
            "method": qa_method,
            "role": role,
            "department": department.strip() or None,
        }
        with st.spinner("Retrieving and synthesizing grounded answer..."):
            data, err = api_call("POST", base_url, "/knowledge/query", json_body=payload)
        if err:
            st.error(err)
        else:
            answer_text = data.get("answer") or data.get("response") or str(data)
            st.markdown(f'<div class="kh-card"><strong>Answer</strong><br><br>{answer_text}</div>', unsafe_allow_html=True)
            citations = data.get("citations") or data.get("sources") or []
            if citations:
                with st.expander(f"Citations ({len(citations)})", expanded=True):
                    for idx, c in enumerate(citations, 1):
                        st.markdown(f"**{idx}.** `{c}`" if isinstance(c, str) else f"**{idx}.** {c}")

with tab_search:
    st.subheader("Document Chunk Search")

    s_col1, s_col2 = st.columns([3, 1])
    with s_col1:
        search_query = st.text_input(
            "Search query",
            placeholder="e.g., third party liability exclusions",
        )
    with s_col2:
        search_method = st.selectbox("Method", ["hybrid", "rerank", "dense", "bm25"], key="search_method")
        search_top_k = st.slider("Top K", min_value=1, max_value=15, value=5, key="search_top_k")
        search_sources = st.multiselect(
            "Source Types",
            options=["policy", "sop", "historical_claim"],
            default=[],
            key="search_sources",
        )

    if st.button("Search Chunks", key="btn_search") and search_query.strip():
        payload = {
            "question": search_query.strip(),
            "source_types": search_sources or None,
            "top_k": search_top_k,
            "method": search_method,
            "role": role,
            "department": department.strip() or None,
        }
        with st.spinner("Searching knowledge base..."):
            data, err = api_call("POST", base_url, "/knowledge/search", json_body=payload)
        if err:
            st.error(err)
        else:
            results = data.get("results", [])
            st.write(f"Found **{len(results)}** chunks using `{data.get('method', search_method)}`.")
            for item in results:
                st.markdown(
                    f"""
                    <div class="kh-card">
                        <span class="kh-badge">{item.get('document_id', 'doc')}</span>
                        <span class="kh-badge">{item.get('source_type', 'source')}</span>
                        <span class="kh-badge">Page {item.get('page', 1)}</span>
                        <span class="kh-badge">{item.get('chunk_id', '')}</span>
                        <p style="margin-top:0.65rem; margin-bottom:0;">{item.get('text', '')}</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

with tab_assist:
    st.subheader("Claims Tool-Calling Assistant")

    assist_q = st.text_area(
        "Ask the Claims Assistant",
        placeholder="e.g., Check claim CLM-1004 details, policy coverage, and repair estimate.",
        height=100,
    )
    max_steps = st.slider("Max Tool Steps", min_value=1, max_value=10, value=5)

    if st.button("Run Claims Assistant", key="btn_assist") and assist_q.strip():
        with st.spinner("Running tool-calling assistant..."):
            data, err = api_call(
                "POST",
                base_url,
                "/claims/assist",
                json_body={"question": assist_q.strip(), "max_steps": max_steps},
            )
        if err:
            st.error(err)
        else:
            answer_text = data.get("answer") or str(data)
            st.markdown(f'<div class="kh-card">{answer_text}</div>', unsafe_allow_html=True)

with tab_workflow:
    st.subheader("Claim Assessment & Human-in-the-Loop Review")

    w_col1, w_col2 = st.columns(2)
    with w_col1:
        st.markdown("#### 1. Preliminary Assessment & Submit")
        claim_id = st.text_input("Claim ID", value="CLM-1004")

        b1, b2 = st.columns(2)
        with b1:
            if st.button("Run Preliminary Assessment", use_container_width=True):
                with st.spinner("Running preliminary assessment..."):
                    data, err = api_call(
                        "POST",
                        base_url,
                        f"/claims/{claim_id.strip()}/preliminary-assessment",
                        params={"role": role},
                    )
                if err:
                    st.error(err)
                else:
                    st.session_state["last_assessment"] = data
        with b2:
            if st.button("Submit for Review", use_container_width=True):
                with st.spinner("Submitting claim for human review..."):
                    data, err = api_call(
                        "POST",
                        base_url,
                        f"/claims/{claim_id.strip()}/submit-for-review",
                        params={"role": role},
                    )
                if err:
                    st.error(err)
                else:
                    st.session_state["last_review_submission"] = data

        if "last_assessment" in st.session_state:
            with st.expander("Preliminary Assessment Output", expanded=True):
                st.json(st.session_state["last_assessment"])
        if "last_review_submission" in st.session_state:
            with st.expander("Submit-for-Review Output", expanded=True):
                st.json(st.session_state["last_review_submission"])

    with w_col2:
        st.markdown("#### 2. Reviewer Decision")
        review_id = st.text_input("Review ID", value="")
        decision = st.selectbox("Decision", options=["approve", "override", "request_more_information"])
        reviewer_id = st.text_input("Reviewer ID", value="REV-001")
        reason = st.text_area("Decision Reason", placeholder="Optional rationale for the audit log...", height=85)

        if st.button("Submit Review Decision", use_container_width=True):
            if not review_id.strip():
                st.warning("Please enter a Review ID.")
            else:
                with st.spinner("Recording reviewer decision..."):
                    data, err = api_call(
                        "POST",
                        base_url,
                        f"/reviews/{review_id.strip()}/decision",
                        json_body={
                            "decision": decision,
                            "reviewer_id": reviewer_id.strip(),
                            "reason": reason.strip(),
                        },
                    )
                if err:
                    st.error(err)
                else:
                    st.success("Decision recorded")
                    st.json(data)

with tab_audit:
    st.subheader("Case Audit Trail")

    case_id = st.text_input("Case / Claim ID", value="CLM-1004", key="audit_case_id")
    if st.button("Fetch Audit Trail", key="btn_audit") and case_id.strip():
        with st.spinner("Loading case audit..."):
            data, err = api_call("GET", base_url, f"/cases/{case_id.strip()}/audit")
        if err:
            st.error(err)
        else:
            answer_text = data.get("answer") or str(data)
            st.markdown(f'<div class="kh-card">{answer_text}</div>', unsafe_allow_html=True)
