
import sqlite3
import uuid

from contextlib import contextmanager
from pathlib import Path
from typing import Any

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.types import Command

from app.services.document_service import extract_text_from_file
from app.graphs.parser_graph import cv_parser_graph
from app.graphs.editor_graph import cv_editor_graph
from app.graphs.job_match_graph import job_match_graph
from app.graphs.maker_graph import cv_maker_graph
from app.graphs.approval_graph import build_approval_graph

from app.schemas.cv_schema import (
    CVExtraction,
    CVGeneratedContent,
)


# ============================================================
# 1. DATABASE CHECKPOINTER
# ============================================================

@contextmanager
def sqlite_checkpointer():
    """
    Create and manage a SQLite checkpointer for LangGraph.

    The checkpointer saves workflow state so that interrupted
    workflows can resume later using their thread ID.
    """

    # Ensure the database directory exists.
    Path("data").mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(
        "data/cv_workflows.sqlite",
        check_same_thread=False,
    )

    # Explicitly allow application models that may need
    # to be reconstructed from saved checkpoints.
    serializer = JsonPlusSerializer(
        allowed_msgpack_modules=[
            CVExtraction,
            CVGeneratedContent,
        ]
    )

    try:
        checkpointer = SqliteSaver(
            conn,
            serde=serializer,
        )

        # Initialize the checkpoint database tables.
        checkpointer.setup()

        yield checkpointer

    finally:
        conn.close()


# ============================================================
# 2. CV PARSER WORKFLOW
# ============================================================

def parse_cv(file_path: str):
    """
    Extract text from a CV file and run the parser graph.

    Supported formats depend on document_service.py,
    currently PDF, DOCX, and TXT.
    """

    raw_cv = extract_text_from_file(file_path)

    initial_state = {
        "raw_cv": raw_cv,
        "extraction_draft": None,
        "is_valid": False,
        "errors": [],
    }

    return cv_parser_graph.invoke(initial_state)


# ============================================================
# 3. CV EDITOR WORKFLOW
# ============================================================

def edit_cv(
    cv_data: CVExtraction,
    raw_cv: str | None = None,
):
    """
    Analyze a structured CV and generate improvement suggestions.
    """

    if not raw_cv or not raw_cv.strip():
        raw_cv = cv_data.model_dump_json(indent=2)

    initial_state = {
        "raw_cv": raw_cv,
        "cv_data": cv_data,
        "analysis": None,
        "suggestions": [],
    }

    return cv_editor_graph.invoke(initial_state)


# ============================================================
# 4. JOB DESCRIPTION MATCHING WORKFLOW
# ============================================================


def match_cv_to_job(
    cv_data: CVExtraction,
    job_description: str,
    raw_cv: str | None = None,
):
    """
    Compare a structured CV against a job description.

    Uses the original CV text when available. If it is not
    provided, falls back to a JSON representation of cv_data.
    """

    if not job_description.strip():
        raise ValueError("Job description cannot be empty.")

    if not raw_cv or not raw_cv.strip():
        raw_cv = cv_data.model_dump_json(indent=2)

    initial_state = {
        "raw_cv": raw_cv,
        "cv_data": cv_data,
        "job_description": job_description,
        "requirements": None,
        "assessment": None,
        "report": None,
    }

    return job_match_graph.invoke(initial_state)

# ============================================================
# 5. CV MAKER WORKFLOW
# ============================================================

def make_cv(cv_data: CVExtraction):
    """
    Generate professional CV content from structured candidate data.

    This function generates content only. It does not create
    final DOCX or PDF files.
    """

    initial_state = {
        "cv_data": cv_data,
        "generated_content": None,
        "is_valid": False,
        "errors": [],
    }

    return cv_maker_graph.invoke(initial_state)


# ============================================================
# 6. CV MAKER + HUMAN APPROVAL WORKFLOW
# ============================================================

def make_and_approve_cv(cv_data: CVExtraction):
    """
    Generate CV content, request human approval, handle revisions,
    and generate final DOCX and PDF documents after approval.

    The workflow supports:
        1. Approve
        2. Request revision
        3. Reject
    """

    # --------------------------------------------------------
    # Step 1: Generate CV content.
    # --------------------------------------------------------

    print("\nGenerating CV content...")

    maker_result = make_cv(cv_data)

    if not maker_result["is_valid"]:
        raise ValueError(
            f"Invalid candidate data: {maker_result['errors']}"
        )

    generated_content = maker_result["generated_content"]

    if generated_content is None:
        raise ValueError("CV content generation failed.")

    # --------------------------------------------------------
    # Step 2: Create a unique workflow thread ID.
    # --------------------------------------------------------

    config = {
        "configurable": {
            "thread_id": str(uuid.uuid4()),
        }
    }

    # --------------------------------------------------------
    # Step 3: Initialize the approval workflow.
    # --------------------------------------------------------

    initial_state = {
        "cv_data": cv_data,
        "generated_content": generated_content,
        "approval_status": "pending",
        "reviewer_feedback": None,
        "revision_count": 0,
        "docx_path": None,
        "pdf_path": None,
        "errors": [],
    }

    # Keep the checkpointer open while the workflow is
    # paused, reviewed, and resumed.
    with sqlite_checkpointer() as checkpointer:

        graph = build_approval_graph(checkpointer)

        result = graph.invoke(
            initial_state,
            config=config,
        )

        # ----------------------------------------------------
        # Step 4: Handle human review and workflow resumption.
        # ----------------------------------------------------

        while result.get("__interrupt__"):

            review = result["__interrupt__"][0].value

            print("\n========== CV REVIEW ==========")

            print("\nCandidate:")
            print(review["candidate"]["full_name"])

            print("\nGenerated CV content:")
            print(review["generated_content"])

            print("\nAvailable actions:")
            print("1. Approve")
            print("2. Request revision")
            print("3. Reject")

            choice = input("\nChoose an option(1-3): ").strip().lower()

            # ------------------------------------------------
            # Approve
            # ------------------------------------------------

            if choice in ("1", "approve"):
                decision = {
                    "action": "approve",
                }

            # ------------------------------------------------
            # Request revision
            # ------------------------------------------------

            elif choice in ("2", "revise"):

                feedback = input(
                    "\nWhat should be revised? "
                ).strip()

                if not feedback:
                    print(
                        "\nRevision feedback cannot be empty. "
                        "Please try again."
                    )
                    continue

                decision = {
                    "action": "revise",
                    "feedback": feedback,
                }

            # ------------------------------------------------
            # Reject
            # ------------------------------------------------

            elif choice in ("3", "reject"):

                feedback = input(
                    "\nReason for rejection: "
                ).strip()

                decision = {
                    "action": "reject",
                    "feedback": feedback,
                }

            # ------------------------------------------------
            # Invalid selection
            # ------------------------------------------------

            else:
                print("\nInvalid selection. Please try again.")
                continue

            # ------------------------------------------------
            # Step 5: Resume the interrupted graph.
            # ------------------------------------------------

            result = graph.invoke(
                Command(resume=decision),
                config=config,
            )

    # --------------------------------------------------------
    # Step 6: Return the completed workflow result.
    # --------------------------------------------------------

    return result

# ============================================================
# 7. STREAMLIT CV APPROVAL WORKFLOW
# ============================================================

def start_cv_approval(cv_data: CVExtraction):
    """
    Start CV generation and the human approval workflow.

    Returns the unique thread ID and the initial graph result.
    The thread ID is used to resume the workflow later.
    """

    # Generate initial CV content.
    maker_result = make_cv(cv_data)

    if not maker_result["is_valid"]:
        raise ValueError(
            f"Invalid candidate data: {maker_result['errors']}"
        )

    generated_content = maker_result["generated_content"]

    if generated_content is None:
        raise ValueError("CV content generation failed.")

    # Create a persistent workflow identifier.
    thread_id = str(uuid.uuid4())

    config = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    initial_state = {
        "cv_data": cv_data,
        "generated_content": generated_content,
        "approval_status": "pending",
        "reviewer_feedback": None,
        "revision_count": 0,
        "docx_path": None,
        "pdf_path": None,
        "errors": [],
    }

    # Run until the graph pauses for human review.
    with sqlite_checkpointer() as checkpointer:

        graph = build_approval_graph(checkpointer)

        result = graph.invoke(
            initial_state,
            config=config,
        )

    return {
        "thread_id": thread_id,
        "result": result,
    }


def resume_cv_approval(thread_id: str, decision: dict):
    """
    Resume an interrupted CV approval workflow.

    Supported decisions:
        {"action": "approve"}
        {"action": "revise", "feedback": "..."}
        {"action": "reject", "feedback": "..."}
    """

    if not thread_id:
        raise ValueError("Workflow thread ID is required.")

    action = decision.get("action")

    if action not in ("approve", "revise", "reject"):
        raise ValueError("Invalid approval decision.")

    if action == "revise" and not decision.get("feedback", "").strip():
        raise ValueError("Revision feedback cannot be empty.")

    config = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    # Reopen the same checkpoint database and resume
    # the workflow from its saved interruption.
    with sqlite_checkpointer() as checkpointer:

        graph = build_approval_graph(checkpointer)

        result = graph.invoke(
            Command(resume=decision),
            config=config,
        )

    return result