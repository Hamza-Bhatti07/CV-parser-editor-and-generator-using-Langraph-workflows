from langgraph.graph import StateGraph, START, END

from app.nodes.job_match_nodes import (
    JobMatchState,
    analyze_job_description,
    match_cv_to_job,
    calculate_job_match_score
)


def validate_job_inputs(
    state: JobMatchState
) -> dict:

    if not state["raw_cv"].strip():
        raise ValueError("CV text cannot be empty.")

    if not state["job_description"].strip():
        raise ValueError("Job description cannot be empty.")

    return {}


builder = StateGraph(JobMatchState)


# Register nodes
builder.add_node(
    "validate_job_inputs",
    validate_job_inputs
)

builder.add_node(
    "analyze_job_description",
    analyze_job_description
)

builder.add_node(
    "match_cv_to_job",
    match_cv_to_job
)

builder.add_node(
    "calculate_job_match_score",
    calculate_job_match_score
)


# Define workflow
builder.add_edge(
    START,
    "validate_job_inputs"
)

builder.add_edge(
    "validate_job_inputs",
    "analyze_job_description"
)

builder.add_edge(
    "analyze_job_description",
    "match_cv_to_job"
)

builder.add_edge(
    "match_cv_to_job",
    "calculate_job_match_score"
)

builder.add_edge(
    "calculate_job_match_score",
    END
)


# Compile graph
job_match_graph = builder.compile()