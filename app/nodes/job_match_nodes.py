from typing import TypedDict

from app.schemas.cv_schema import (
    CVExtraction,
    JobRequirements,
    JobMatchAssessment,
    JobMatchReport
)

from app.services.llm_service import (
    generate_structured_response
)


class JobMatchState(TypedDict):
    raw_cv: str
    cv_data: CVExtraction
    job_description: str

    requirements: JobRequirements | None
    assessment: JobMatchAssessment | None
    report: JobMatchReport | None


def analyze_job_description(
    state: JobMatchState
) -> dict:

    job_description = state["job_description"]

    prompt = f"""
    You are a job description analysis system.

    Analyze the following job description.

    Extract:

    1. Job title.
    2. Required technical and professional skills.
    3. Preferred or nice-to-have skills.
    4. Main job responsibilities.
    5. Required qualifications.

    Rules:

    - Distinguish mandatory requirements from preferences.
    - Do not invent requirements.
    - Preserve the meaning of the job description.
    - Avoid duplicating skills.
    - If a requirement is ambiguous, represent it
      conservatively.
    - Do not treat an unmentioned qualification as required.

    JOB DESCRIPTION:

    {job_description}
    """

    requirements = generate_structured_response(
        prompt,
        JobRequirements
    )

    return {
        "requirements": requirements
    }

def match_cv_to_job(
    state: JobMatchState
) -> dict:

    cv_data = state["cv_data"]

    requirements = state["requirements"]

    prompt = f"""
    You are a CV-to-job matching system.

    Compare the candidate's CV against the job requirements.

    CANDIDATE CV:

    {state["raw_cv"]}

    STRUCTURED CV:

    {cv_data.model_dump_json(indent=2)}

    JOB REQUIREMENTS:

    {requirements.model_dump_json(indent=2)}

    Your tasks:

    1. Identify required skills explicitly supported
       by the CV.

    2. Identify required skills that are not found
       in the CV.

    3. Identify preferred skills explicitly supported
       by the CV.

    4. Identify preferred skills not found in the CV.

    5. Identify relevant experience and projects.

    6. Identify gaps between the CV and job requirements.

    7. Recommend improvements to the CV.

    STRICT RULES:

    - Every matched skill must include evidence
      from the original CV.
    - Do not assume a skill based on a job title.
    - Do not treat related skills as identical
      unless the CV provides sufficient evidence.
    - Do not invent experience, qualifications,
      achievements, or technologies.
    - A missing skill means it was not found in
      the supplied CV. It does not prove the candidate
      does not possess that skill.
    - Recommendations must be honest and actionable.
    - Do not recommend adding a skill unless the
      candidate can truthfully confirm it.
    - When returning a matched skill, use the exact skill name
      from the corresponding job requirements list.  
    - Do not return duplicate skills.
    - Do not match a skill without supporting CV evidence.
    """

    assessment = generate_structured_response(
        prompt,
        JobMatchAssessment
    )

    return {
        "assessment": assessment
    }

def calculate_job_match_score(
    state: JobMatchState
) -> dict:

    requirements = state["requirements"]
    assessment = state["assessment"]

    required_total = len(requirements.required_skills)
    preferred_total = len(requirements.preferred_skills)

    required_matched = len({
    item.skill.casefold()
    for item in assessment.matched_required_skills
    })

    preferred_matched = len(
        assessment.matched_preferred_skills
    )

    # Calculate required skill coverage
    if required_total > 0:

        required_coverage = (
            required_matched / required_total
        ) * 100

    else:
        required_coverage = 0

    # Calculate preferred skill coverage
    if preferred_total > 0:

        preferred_coverage = (
            preferred_matched / preferred_total
        ) * 100

    else:
        preferred_coverage = 0

    # Required skills carry more weight than preferred skills
    if required_total > 0:

        compatibility_score = (
            required_coverage * 0.80
            + preferred_coverage * 0.20
        )

    elif preferred_total > 0:

        compatibility_score = preferred_coverage

    else:

        compatibility_score = 0

    report = JobMatchReport(
        job_title=requirements.job_title,

        compatibility_score=round(
            compatibility_score
        ),

        required_skill_coverage=round(
            required_coverage,
            2
        ),

        preferred_skill_coverage=round(
            preferred_coverage,
            2
        ),

        assessment=assessment
    )

    return {
        "report": report
    }

