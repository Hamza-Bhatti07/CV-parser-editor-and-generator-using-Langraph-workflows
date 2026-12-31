from typing import TypedDict, Literal
from pydantic import BaseModel, Field


class Education(BaseModel):
    degree: str | None = None
    institution: str | None = None
    start_date: str | None = None
    end_date: str | None = None


class WorkExperience(BaseModel):
    job_title: str | None = None
    company: str | None = None
    description: str | None = None
    start_date: str | None = None
    end_date: str | None = None


class Project(BaseModel):
    name: str | None = None
    description: str | None = None
    technologies: list[str] = Field(default_factory=list)


class CVExtraction(BaseModel):
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None

    education: list[Education] = Field(default_factory=list)
    work_experience: list[WorkExperience] = Field(default_factory=list)

    technical_skills: list[str] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)

    has_generative_ai_experience: bool = False
    generative_ai_evidence: str | None = None


class CVState(TypedDict):
    raw_cv: str
    extraction_draft: CVExtraction | None
    is_valid: bool
    errors: list[str]
    

class CVIssue(BaseModel):
    section: str
    issue: str
    severity: Literal["low", "medium", "high"]


class CVAnalysis(BaseModel):
    overall_score: int = Field(ge=0, le=100)
    strengths: list[str] = Field(default_factory=list)
    issues: list[CVIssue] = Field(default_factory=list)


class CVSuggestion(BaseModel):
    section: str

    original_text: str | None = None

    suggested_text: str

    reason: str

    supporting_evidence: str | None = None

    requires_confirmation: bool = False


class CVEditReport(BaseModel):
    analysis: CVAnalysis
    suggestions: list[CVSuggestion] = Field(default_factory=list)
    
class CVSuggestions(BaseModel):
    suggestions: list[CVSuggestion] = Field(default_factory=list)    

class JobRequirements(BaseModel):
    job_title: str | None = None

    required_skills: list[str] = Field(
        default_factory=list
    )

    preferred_skills: list[str] = Field(
        default_factory=list
    )

    responsibilities: list[str] = Field(
        default_factory=list
    )

    qualifications: list[str] = Field(
        default_factory=list
    )


class SkillEvidence(BaseModel):
    skill: str

    evidence: str


class ExperienceEvidence(BaseModel):
    requirement: str

    evidence: str


class JobMatchAssessment(BaseModel):
    matched_required_skills: list[SkillEvidence] = Field(
        default_factory=list
    )

    missing_required_skills: list[str] = Field(
        default_factory=list
    )

    matched_preferred_skills: list[SkillEvidence] = Field(
        default_factory=list
    )

    missing_preferred_skills: list[str] = Field(
        default_factory=list
    )

    relevant_experience: list[ExperienceEvidence] = Field(
        default_factory=list
    )

    gaps: list[str] = Field(
        default_factory=list
    )

    recommendations: list[str] = Field(
        default_factory=list
    )


class JobMatchReport(BaseModel):
    job_title: str | None = None

    compatibility_score: int = Field(
        ge=0,
        le=100
    )

    required_skill_coverage: float = Field(
        ge=0,
        le=100
    )

    preferred_skill_coverage: float = Field(
        ge=0,
        le=100
    )

    assessment: JobMatchAssessment
    
class GeneratedExperience(BaseModel):
    job_title: str | None = None
    company: str | None = None
    bullets: list[str] = Field(default_factory=list)


class GeneratedProject(BaseModel):
    name: str | None = None
    bullets: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)


class CVGeneratedContent(BaseModel):
    professional_summary: str | None = None

    work_experience: list[GeneratedExperience] = Field(
        default_factory=list
    )

    projects: list[GeneratedProject] = Field(
        default_factory=list
    )