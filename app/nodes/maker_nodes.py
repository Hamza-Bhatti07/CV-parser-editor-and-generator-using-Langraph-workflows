from typing import TypedDict

from app.schemas.cv_schema import (
    CVExtraction,
    CVGeneratedContent
)

from app.services.llm_service import (
    generate_structured_response
)


class CVMakerState(TypedDict):
    cv_data: CVExtraction
    generated_content: CVGeneratedContent | None
    is_valid: bool
    errors: list[str]


def validate_candidate_data(
    state: CVMakerState
) -> dict:
    """
    Check whether sufficient candidate information exists.
    """

    cv_data = state["cv_data"]

    errors = []

    if not cv_data.full_name:
        errors.append("Candidate name is missing.")

    has_content = any([
        cv_data.education,
        cv_data.work_experience,
        cv_data.projects,
        cv_data.technical_skills,
    ])

    if not has_content:
        errors.append(
            "Insufficient information to generate a CV."
        )

    return {
        "is_valid": len(errors) == 0,
        "errors": errors
    }


def generate_cv_content(
    state: CVMakerState
) -> dict:
    """
    Generate professional CV wording using Gemini.
    """

    cv_data = state["cv_data"]

    prompt = f"""
    You are a professional CV writer.

    Create improved CV content using the supplied
    candidate information.

    CANDIDATE INFORMATION:

    {cv_data.model_dump_json(indent=2)}

    Generate:

    1. A concise professional summary.
    2. Improved work experience bullet points.
    3. Improved project descriptions.

    STRICT RULES:

    - Only use information supplied in the candidate data.
    - Do not invent employers, job titles, dates,
      responsibilities, technologies, or achievements.
    - Do not invent numbers, percentages, or metrics.
    - Preserve the original meaning.
    - Do not claim expertise that is not established.
    - Do not turn an unconfirmed skill into a claimed skill.
    - If there is insufficient information for a section,
      return an empty list or null as appropriate.
    - Keep the writing professional and concise.
    - Do not add fictional work experience.
    - Keep the number of work experience entries and
      project entries aligned with the supplied data.
    """

    generated_content = generate_structured_response(
        prompt,
        CVGeneratedContent
    )

    return {
        "generated_content": generated_content
    }