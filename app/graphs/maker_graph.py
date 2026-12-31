from langgraph.graph import StateGraph, START, END

from app.nodes.maker_nodes import (
    CVMakerState,
    validate_candidate_data,
    generate_cv_content
)


builder = StateGraph(CVMakerState)


# Register nodes
builder.add_node(
    "validate_candidate_data",
    validate_candidate_data
)

builder.add_node(
    "generate_cv_content",
    generate_cv_content
)


# Starting edge
builder.add_edge(
    START,
    "validate_candidate_data"
)


# Conditional routing
def route_after_validation(state: CVMakerState):

    if state["is_valid"]:
        return "generate_cv_content"

    return END


builder.add_conditional_edges(
    "validate_candidate_data",
    route_after_validation
)


builder.add_edge(
    "generate_cv_content",
    END
)


# Compile graph
cv_maker_graph = builder.compile()