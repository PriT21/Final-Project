from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from knowledgehub.workflows.nodes import make_workflow_nodes
from knowledgehub.workflows.state import ClaimWorkflowState

SHARED_CHECKPOINTER = InMemorySaver()


def build_claim_graph(checkpointer=None, search_fn=None, llm=None):
    nodes = make_workflow_nodes(search_fn=search_fn, llm=llm)
    builder = StateGraph(ClaimWorkflowState)

    for name, fn in nodes.items():
        builder.add_node(name, fn)

    builder.add_edge(START, "load_claim")
    builder.add_edge("check_policy", "retrieve_evidence")
    builder.add_edge("retrieve_evidence", "calculate_estimate")
    builder.add_edge("calculate_estimate", "prepare_assessment")
    builder.add_edge("prepare_assessment", "route_assessment")
    builder.add_edge("policy_specialist", "evidence_specialist")
    builder.add_edge("evidence_specialist", "coordinator")
    builder.add_edge("coordinator", "human_review")
    builder.add_edge("human_review", END)

    return builder.compile(checkpointer=checkpointer or SHARED_CHECKPOINTER)
