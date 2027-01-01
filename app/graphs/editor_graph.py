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


builder.add_edge(
    "analyze_cv",
    "generate_suggestions"
)


builder.add_edge(
    "generate_suggestions",
    END
)


# Compile graph
cv_editor_graph = builder.compile()