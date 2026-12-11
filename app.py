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
        padding: 0.32rem 0.8rem;
        border-radius: 999px;
        font-size: 0.88rem;
        font-weight: 600;
        background-color: #E6EFE9;
        color: #1B4332 !important;
        border: 1px solid #C2D6C9;
        margin-right: 0.45rem;
        margin-bottom: 0.25rem;
    }
    .kh-badge-success {
        background-color: #D8F3DC;
        color: #1B4332 !important;
        border: 1px solid #52B788;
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

    [data-testid="stChatMessage"] {
        background-color: #FFFFFF !important;
        border: 1px solid var(--border-sand) !important;
        border-left: 4px solid var(--green-sage) !important;
        border-radius: 12px !important;
        padding: 0.75rem 1rem !important;
        margin-bottom: 0.6rem !important;
        box-shadow: 0 2px 6px rgba(27, 67, 50, 0.05) !important;
    }
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
        background-color: #E8F0EB !important;
        border-left: 4px solid var(--green-deep) !important;
    }
    [data-testid="stForm"] {
        background-color: var(--bg-ivory) !important;
        border: 1px solid var(--border-sand) !important;
        border-radius: 12px !important;
        padding: 0.65rem 0.85rem !important;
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
    role_options = {"User (Claims Officer)": "claims_officer", "Admin (Claims Reviewer)": "claims_reviewer"}
    role_label = st.selectbox("User Role", options=list(role_options.keys()), index=0)
    role = role_options[role_label]
    is_admin = role == "claims_reviewer"
    session_id = st.selectbox(
        "Session ID",
        options=["demo-session-1", "demo-session-2", "claims-session-1", "claims-session-2"],
        index=0,
    )

    if st.button("Clear Session", use_container_width=True):
        data, err = api_call("DELETE", base_url, f"/sessions/{session_id}")
        if err:
            st.error(err)
        else:
            st.success("Session cleared")
            if "chat_history" in st.session_state:
                st.session_state["chat_history"].pop(session_id, None)

    if is_admin:
        st.divider()
        if st.button("Run Ingestion", use_container_width=True):
            with st.spinner("Ingesting documents..."):
                data, err = api_call("POST", base_url, "/ingestion/run")
            if err:
                st.error(err)
            else:
                st.success("Ingestion complete")
                if isinstance(data, dict):
                    st.caption(f"Indexed: {data.get('documents_indexed', data.get('chunks_indexed', 'Done'))}")


st.markdown(
    """
    <div class="kh-hero">
        <h1>🌿 Northstar Assurance — KnowledgeHub</h1>
        <p>Motor Claims Resolution Assistant • Grounded RAG & Human-in-the-Loop Review</p>
    </div>
    """,
    unsafe_allow_html=True,
)

tab_qa, tab_workflow, tab_audit = st.tabs(
    [
        "💬 Knowledge Q&A",
        "⚖️ Assessment & Review",
        "📜 Case Audit",
    ]
)

with tab_qa:
    hdr_col1, hdr_col2 = st.columns([3, 1])
    with hdr_col1:
        st.subheader("Grounded Knowledge Q&A")
    with hdr_col2:
        qa_method = st.selectbox("Retrieval Method", ["hybrid", "dense", "bm25"], key="qa_method")

    if "chat_history" not in st.session_state:
        st.session_state["chat_history"] = {}
    session_chats = st.session_state["chat_history"].setdefault(session_id, [])

    with st.container(border=True):
        chat_box = st.container(height=340, border=False)
        with chat_box:
            if not session_chats:
                st.markdown(
                    """
                    <div style="text-align:center; padding:3.5rem 1rem; color:#4A5D52;">
                        <div style="font-size:1.6rem; margin-bottom:0.4rem;">🌿</div>
                        <div style="font-weight:700; color:#1B4332; font-size:1.05rem;">How can KnowledgeHub help today?</div>
                        <div style="font-size:0.88rem; margin-top:0.3rem;">Try asking about <strong>POL-001</strong>, a claim like <strong>CLM-1004</strong>, or a <strong>front bumper repair cost</strong>.</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            for chat in session_chats:
                with st.chat_message("user"):
                    st.markdown(chat["question"])
                with st.chat_message("assistant"):
                    st.markdown(chat["answer"])
                    if chat["citations"]:
                        with st.expander(f"Citations ({len(chat['citations'])})", expanded=False):
                            for idx, c in enumerate(chat["citations"], 1):
                                st.markdown(f"**{idx}.** `{c}`" if isinstance(c, str) else f"**{idx}.** {c}")

        qa_question = st.chat_input("Ask KnowledgeHub about policies, SOPs, CLM-1004, or repair costs...")

    if qa_question and qa_question.strip():
        q_text = qa_question.strip()
        payload = {
            "question": q_text,
            "session_id": session_id,
            "role": role,
            "method": qa_method,
        }
        with st.spinner("Routing & generating response..."):
            data, err = api_call("POST", base_url, "/chat", json_body=payload)
        if err:
            st.error(err)
        else:
            answer_text = data.get("answer") or str(data)
            citations = data.get("citations") or []
            session_chats.append({"question": q_text, "answer": answer_text, "citations": citations})
            st.rerun()

with tab_workflow:
    st.subheader("Claim Assessment & Human-in-the-Loop Review")

    if is_admin:
        w_col1, w_col2 = st.columns(2)
    else:
        w_col1 = st.container()
        w_col2 = None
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
        already_submitted = (
            isinstance(st.session_state.get("last_review_submission"), dict)
            and st.session_state["last_review_submission"].get("claim_id") == claim_id.strip()
        )
        with b2:
            if st.button("Submit for Review", use_container_width=True, disabled=already_submitted):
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
                    if isinstance(data, dict):
                        data.setdefault("claim_id", claim_id.strip())
                    st.session_state["last_review_submission"] = data
                    st.rerun()
        if already_submitted:
            st.info(f"Already submitted for review (Review ID: {st.session_state['last_review_submission'].get('review_id', 'N/A')}).")

        if "last_assessment" in st.session_state:
            res = st.session_state["last_assessment"]
            if isinstance(res, dict):
                cov = res.get("coverage", {})
                est = res.get("estimate", {})
                st.markdown(
                    f"""
                    <div class="kh-card">
                        <strong>Preliminary Assessment — {res.get('claim_id', claim_id)}</strong><br><br>
                        <span class="kh-badge">Coverage: {cov.get('coverage_result', res.get('coverage_result', 'N/A'))}</span>
                        <span class="kh-badge">Estimate: ₹{est.get('total', res.get('estimated_total', 'N/A'))}</span>
                        <span class="kh-badge">Status: {res.get('status', res.get('next_step', 'Pending Review'))}</span>
                        <p style="margin-top:0.7rem; margin-bottom:0;">{res.get('summary', res.get('explanation', cov.get('explanation', '')))}</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        if "last_review_submission" in st.session_state:
            sub = st.session_state["last_review_submission"]
            if isinstance(sub, dict):
                rev_id = sub.get("review_id", "N/A")
                rev_status = sub.get("status", "pending")
                badge_cls = "kh-badge-success" if "approved" in str(rev_status).lower() else "kh-badge-warn"
                st.markdown(
                    f"""
                    <div class="kh-card">
                        <strong>Submitted for Human Review</strong><br><br>
                        <span class="kh-badge">Review ID: {rev_id}</span>
                        <span class="kh-badge {badge_cls}">Status: {rev_status}</span>
                        <p style="margin-top:0.7rem; margin-bottom:0;">Copy <strong>{rev_id}</strong> into the Reviewer Decision panel on the right.</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                msgs = sub.get("messages", [])
                if msgs:
                    with st.expander(f"Multi-Agent Message State ({len(msgs)})", expanded=True):
                        for m in msgs:
                            st.markdown(f"**{m.get('name', 'agent')}:** {m.get('content', '')}")

    if is_admin and w_col2 is not None:
        with w_col2:
            st.markdown("#### 2. Reviewer Decision (Admin Only)")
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
                        if "last_review_submission" in st.session_state and isinstance(st.session_state["last_review_submission"], dict):
                            st.session_state["last_review_submission"]["status"] = data.get("status", decision) if isinstance(data, dict) else decision
                            if isinstance(data, dict) and data.get("messages"):
                                st.session_state["last_review_submission"]["messages"] = data["messages"]
                        if isinstance(data, dict):
                            st.markdown(
                                f"""
                                <div class="kh-card">
                                    <span class="kh-badge">Review ID: {data.get('review_id', review_id)}</span>
                                    <span class="kh-badge">Decision: {data.get('decision', decision)}</span>
                                    <span class="kh-badge">Reviewer: {data.get('reviewer_id', reviewer_id)}</span>
                                </div>
                                """,
                                unsafe_allow_html=True,
                            )
                        st.rerun()

with tab_audit:
    st.subheader("Case Audit Trail")

    case_id = st.text_input("Case / Claim ID", value="CLM-1004", key="audit_case_id")
    if st.button("Fetch Audit Trail", key="btn_audit") and case_id.strip():
        with st.spinner("Loading case audit..."):
            data, err = api_call("GET", base_url, f"/cases/{case_id.strip()}/audit")
        if err:
            st.error(err)
        else:
            events = data.get("events", data) if isinstance(data, dict) else data
            if not events:
                st.info("No audit events found for this case yet.")
            elif isinstance(events, list):
                latest_status = events[-1].get("new_status", "awaiting_human_review")
                if latest_status == "awaiting_human_review":
                    step_idx = 2
                    final_label = "3. Decision Recorded"
                else:
                    step_idx = 3
                    final_label = f"3. {latest_status.replace('_', ' ').title()}"

                def _node_style(n: int) -> str:
                    if n < step_idx:
                        return "background:#D8F3DC; color:#1B4332; border:2px solid #52B788;"
                    if n == step_idx:
                        if n == 2:
                            return "background:#F4D35E; color:#1E2923; border:2px solid #B08968; font-weight:700;"
                        return "background:#1B4332; color:#FAF6F0; border:2px solid #1B4332; font-weight:700;"
                    return "background:#F2ECE1; color:#6B705C; border:1px dashed #C9BFA9;"

                st.markdown(
                    f"""
                    <div style="display:flex; align-items:center; gap:0.6rem; flex-wrap:wrap; margin:0.75rem 0 1.1rem 0;">
                        <div style="padding:0.6rem 1rem; border-radius:10px; {_node_style(1)}">1. Submitted</div>
                        <span style="font-weight:700; color:#1B4332;">→</span>
                        <div style="padding:0.6rem 1rem; border-radius:10px; {_node_style(2)}">2. Awaiting Human Review (Wait Node)</div>
                        <span style="font-weight:700; color:#1B4332;">→</span>
                        <div style="padding:0.6rem 1rem; border-radius:10px; {_node_style(3)}">{final_label}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                st.caption(f"Showing {len(events)} audit events (latest first)")
                for idx, ev in enumerate(reversed(events), 1):
                    dec = ev.get("decision", "event")
                    actor = ev.get("actor_id", "system")
                    rev_id = ev.get("review_id", "")
                    old_s = ev.get("old_status")
                    new_s = ev.get("new_status", "")
                    transition = f"{old_s} → {new_s}" if old_s else new_s
                    ts = ev.get("timestamp", "")[:19].replace("T", " ")
                    reason_text = ev.get("reason") or "No reason provided"
                    dec_cls = "kh-badge-success" if dec == "approve" else "kh-badge"
                    st.markdown(
                        f"""
                        <div class="kh-card">
                            <span class="kh-badge">#{idx}</span>
                            <span class="kh-badge {dec_cls}">{dec.upper()}</span>
                            <span class="kh-badge">By: {actor}</span>
                            <span class="kh-badge">{rev_id}</span>
                            <span class="kh-badge">{ts}</span>
                            <p style="margin-top:0.65rem; margin-bottom:0.25rem;"><strong>Status:</strong> {transition}</p>
                            <p style="margin-top:0; margin-bottom:0;"><strong>Details:</strong> {reason_text}</p>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
