from langgraph.graph import StateGraph, START, END

from app.nodes.approval_nodes import (
    CVApprovalState,
    human_review,
    revise_content,
    generate_final_documents,
    route_after_review
)


builder = StateGraph(CVApprovalState)

builder.add_node("human_review", human_review)
builder.add_node("revise_content", revise_content)
builder.add_node("generate_documents", generate_final_documents)

builder.add_edge(START, "human_review")

builder.add_conditional_edges(
    "human_review",
    route_after_review,
    {
        "generate_documents": "generate_documents",
        "revise_content": "revise_content",
        "end": END
    }
)

builder.add_edge("revise_content", "human_review")
builder.add_edge("generate_documents", END)

def build_approval_graph(checkpointer=None):
    return builder.compile(checkpointer=checkpointer)