from app.services.llm_service import generate_structured_response
from app.schemas.cv_schema import CVExtraction


def validate_cv(state: dict) -> dict:

    raw_cv = state.get("raw_cv", "")

    if not raw_cv.strip():
        return {
            "is_valid": False,
            "errors": ["CV text cannot be empty."]
        }

    return {
        "is_valid": True,
        "errors": []
    }


def extract_cv_information(state: dict) -> dict:

    cv_text = state["raw_cv"]

    prompt = f"""
    You are an expert CV information extraction system.

    Extract the following information from the CV:

    - Full name
    - Email
    - Phone
    - Education
    - Work experience
    - Technical skills
    - Projects
    - Certifications
    - Generative AI experience

    Rules:
    1. Do not invent missing information.
    2. Use null for unavailable individual text fields.
    3. Use empty lists for unavailable collections.
    4. Only mark Generative AI experience as true
       when the CV provides supporting evidence.
    5. Include the evidence when Generative AI experience
       is identified.

    CV:

    {cv_text}
    """

    extracted_data = generate_structured_response(
        prompt,
        CVExtraction
    )

    return {
        "extraction_draft": extracted_data
    }