from typing import TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph

from knowledgehub.agents.claim_assistant import run_claim_assistant
from knowledgehub.config.settings import get_settings
from knowledgehub.rag.chain import answer_question


class ChatRouterState(TypedDict):
    question: str
    session_id: str | None
    role: str
    method: str
    route: str
    answer: str
    citations: list[dict]


ROUTER_PROMPT = (
    "Classify the user's motor-claims question into exactly one word: 'rag', 'tools', or 'both'.\n"
    "- 'tools': asking about a specific Claim ID (CLM-...), Policy Number (POLICY-...), policy expiry/coverage on a date, or repair cost/estimate.\n"
    "- 'rag': asking general questions about policy rules, deductibles, exclusions, SOPs, or historical claims.\n"
    "- 'both': asking for both specific claim/policy/cost data AND general policy/SOP rules.\n"
    "Reply with ONLY one word: rag, tools, or both."
)


def router_node(state: ChatRouterState, llm=None) -> dict:
    if llm is None:
        cfg = get_settings()
        llm = ChatGoogleGenerativeAI(model=cfg.gemini_model, google_api_key=cfg.gemini_api_key, temperature=0)
    reply = llm.invoke([SystemMessage(content=ROUTER_PROMPT), HumanMessage(content=state["question"])])
    text = (getattr(reply, "text", None) or str(reply.content)).strip().lower()
    if "both" in text:
        route = "both"
    elif "tools" in text:
        route = "tools"
    else:
        route = "rag"
    return {"route": route}


def tools_agent_node(state: ChatRouterState, llm=None) -> dict:
    res = run_claim_assistant(state["question"], max_steps=5, llm=llm)
    return {"answer": res.get("answer", "")}


def rag_agent_node(state: ChatRouterState) -> dict:
    res = answer_question(
        question=state["question"],
        session_id=state.get("session_id"),
        method=state.get("method", "hybrid"),
        role=state.get("role", "claims_officer"),
    )
    rag_ans = res.get("answer", "")
    prev_ans = state.get("answer", "")
    combined = f"{prev_ans}\n\n---\n\n{rag_ans}" if prev_ans else rag_ans
    return {"answer": combined, "citations": res.get("citations", [])}


def build_chat_router_graph(llm=None):
    builder = StateGraph(ChatRouterState)
    builder.add_node("router", lambda s: router_node(s, llm=llm))
    builder.add_node("tools_agent", lambda s: tools_agent_node(s, llm=llm))
    builder.add_node("rag_agent", rag_agent_node)

    builder.add_edge(START, "router")
    builder.add_conditional_edges(
        "router",
        lambda s: "rag_agent" if s["route"] == "rag" else "tools_agent",
    )
    builder.add_conditional_edges(
        "tools_agent",
        lambda s: "rag_agent" if s["route"] == "both" else END,
    )
    builder.add_edge("rag_agent", END)
    return builder.compile()


def run_chat_router(
    question: str,
    session_id: str | None = None,
    role: str = "claims_officer",
    method: str = "hybrid",
    llm=None,
) -> dict:
    graph = build_chat_router_graph(llm=llm)
    result = graph.invoke({
        "question": question,
        "session_id": session_id,
        "role": role,
        "method": method,
        "route": "",
        "answer": "",
        "citations": [],
    })
    return {
        "route": result["route"],
        "answer": result["answer"],
        "citations": result["citations"],
    }
