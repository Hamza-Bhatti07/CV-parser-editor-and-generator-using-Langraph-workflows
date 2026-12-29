from typing import TypedDict

from app.schemas.cv_schema import CVState

from langgraph.graph import StateGraph, START, END

from app.nodes.parser_nodes import (
    validate_cv,
    extract_cv_information
)


# Initialize graph builder
builder = StateGraph(CVState)


# Register nodes
builder.add_node(
    "validate_cv",
    validate_cv
)

builder.add_node(
    "extract_cv_information",
    extract_cv_information
)


# Define starting edge
builder.add_edge(
    START,
    "validate_cv"
)


# Conditional routing
def route_after_validation(state: CVState):

    if state["is_valid"]:
        return "extract_cv_information"

    return END


builder.add_conditional_edges(
    "validate_cv",
    route_after_validation
)


# Define ending edge
builder.add_edge(
    "extract_cv_information",
    END
)


# Compile graph
cv_parser_graph = builder.compile()