from langgraph.graph import StateGraph, START, END

from app.nodes.editor_nodes import (
    CVEditorState,
    analyze_cv,
    generate_suggestions
)


builder = StateGraph(CVEditorState)


# Register nodes
builder.add_node(
    "analyze_cv",
    analyze_cv
)

builder.add_node(
    "generate_suggestions",
    generate_suggestions
)


# Starting point
builder.add_edge(
    START,
    "analyze_cv"
)


# Generate suggestions independently of whether the analysis found issues.
def route_after_analysis(state: CVEditorState):

    return "generate_suggestions"


builder.add_conditional_edges(
    "analyze_cv",
    route_after_analysis
)


builder.add_edge(
    "generate_suggestions",
    END
)


# Compile graph
cv_editor_graph = builder.compile()