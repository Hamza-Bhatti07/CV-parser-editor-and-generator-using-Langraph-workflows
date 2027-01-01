from typing import TypedDict, Literal

from langgraph.types import interrupt

from app.schemas.cv_schema import (
    CVExtraction,
    CVGeneratedContent
)

from app.services.llm_service import generate_structured_response
from app.services.cv_document_generator import (
    generate_docx,
    generate_pdf
)

class CVApprovalState(TypedDict):
    cv_data: CVExtraction
    raw_cv: str | None
    generated_content: CVGeneratedContent

    approval_status: Literal[
        "pending",
        "approved",
        "rejected",
        "revision_requested"
    ]

    reviewer_feedback: str | None
    revision_count: int

    docx_path: str | None
    pdf_path: str | None
    errors: list[str]


def human_review(state: CVApprovalState):

    # The payload is shown to the person reviewing the CV.
    review_payload = {
        "message": "Review the generated CV content.",
        "candidate": state["cv_data"].model_dump(mode="json"),
        "generated_content": state["generated_content"].model_dump(
            mode="json"
        ),
        "revision_count": state["revision_count"],
        "available_actions": ["approve", "revise", "reject"]
    }

    # Pause here until a human responds.
    decision = interrupt(review_payload)

    action = decision.get("action") if isinstance(decision, dict) else None

    if action == "approve":
        return {
            "approval_status": "approved",
            "reviewer_feedback": None
        }

    if action == "reject":
        return {
            "approval_status": "rejected",
            "reviewer_feedback": decision.get("feedback")
        }

    if action == "revise":
        feedback = decision.get("feedback", "").strip()

        if not feedback:
            return {
                "approval_status": "rejected",
                "errors": ["Revision requested without feedback."]
            }

        if state["revision_count"] >= 3:
            return {
                "approval_status": "rejected",
                "errors": [
                    "Maximum number of revision rounds reached."
                ]
            }

        return {
            "approval_status": "revision_requested",
            "reviewer_feedback": feedback,
            "revision_count": state["revision_count"] + 1
        }

    return {
        "approval_status": "rejected",
        "errors": ["Invalid approval decision."]
    }


def route_after_review(state: CVApprovalState):

    if state["approval_status"] == "approved":
        return "generate_documents"

    if state["approval_status"] == "revision_requested":
        return "revise_content"

    return "end"
    
def revise_content(state: CVApprovalState):

    prompt = f"""
    Revise the following generated CV content using the reviewer's feedback.

    ORIGINAL GENERATED CONTENT:
    {state["generated_content"].model_dump_json(indent=2)}

    CANDIDATE INFORMATION:
    {state["cv_data"].model_dump_json(indent=2)}

    ORIGINAL SOURCE CV (authoritative fact-check source):
    {state.get("raw_cv") or "Not supplied; use structured candidate information only."}

    REVIEWER FEEDBACK:
    {state["reviewer_feedback"]}

    IMPORTANT RULES:
    1. Do not invent skills, experience, projects, or achievements.
    2. Only use information supported by the candidate information.
    3. Preserve all contact links, education details, skill groups,
       experience/project entries and bullets, certifications, honors,
       coursework, activities, languages, and additional sections.
    4. Keep every source item and its meaning; do not omit a section or
       alter a fact to satisfy stylistic feedback.
    5. Apply the reviewer's requested changes where factually supported.
    6. Preserve existing factual details.
    7. Return the complete revised CV content.
    """

    revised_content = generate_structured_response(
        prompt,
        CVGeneratedContent
    )

    return {
        "generated_content": revised_content,
        "approval_status": "pending",
        "reviewer_feedback": None
    }


def generate_final_documents(state: CVApprovalState):

    if state["approval_status"] != "approved":
        raise ValueError("CV must be approved before document generation.")

    docx_path = generate_docx(
        state["cv_data"],
        state["generated_content"]
    )

    pdf_path = generate_pdf(
        state["cv_data"],
        state["generated_content"]
    )

    return {
        "docx_path": docx_path,
        "pdf_path": pdf_path
    }    