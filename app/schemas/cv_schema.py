from typing import TypedDict, Literal
import re
import unicodedata

from pydantic import BaseModel, Field, field_validator


_CERTIFICATION_URL = re.compile(
    r"(?i)(?:https?://|www\.)[^\s<>()]+|"
    r"\b[a-z0-9.-]+\.[a-z]{2,}/[^\s<>()]+"
)


def _certification_key(value: str) -> str:
    without_url = _CERTIFICATION_URL.sub("", value)
    without_url = re.sub(
        r"(?i)\b(?:certification\s+)?verification(?:\s+link)?\s*:?",
        "",
        without_url,
    )
    without_url = re.sub(r"[\(\[\{]\s*[\)\]\}]", "", without_url)
    normalized = unicodedata.normalize("NFKC", without_url)
    normalized = re.sub(r"[\u2010-\u2015]", "-", normalized)
    normalized = re.sub(r"\s+", " ", normalized)
    return normalized.strip(" \t\r\n.,;:|-").casefold()


def normalize_certifications(values: list[str]) -> list[str]:
    unique: list[str] = []
    positions: dict[str, int] = {}
    for value in values:
        cleaned = re.sub(r"\s+", " ", value).strip()
        if not cleaned:
            continue
        key = _certification_key(cleaned) or cleaned.casefold()
        position = positions.get(key)
        if position is None:
            positions[key] = len(unique)
            unique.append(cleaned)
        elif len(cleaned) > len(unique[position]):
            unique[position] = cleaned
    return unique


class Education(BaseModel):
    degree: str | None = None
    institution: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    location: str | None = None
    details: list[str] = Field(default_factory=list)


class CVLink(BaseModel):
    label: str
    url: str


class SkillCategory(BaseModel):
    category: str
    skills: list[str] = Field(default_factory=list)


class CVSection(BaseModel):
    title: str
    entries: list[str] = Field(default_factory=list)


class WorkExperience(BaseModel):
    job_title: str | None = None
    company: str | None = None
    description: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    location: str | None = None
    highlights: list[str] = Field(default_factory=list)


class Project(BaseModel):
    name: str | None = None
    description: str | None = None
    technologies: list[str] = Field(default_factory=list)
    start_date: str | None = None
    end_date: str | None = None
    location: str | None = None
    highlights: list[str] = Field(default_factory=list)


class CVExtraction(BaseModel):
    extraction_version: int = 1
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    contact_links: list[CVLink] = Field(default_factory=list)
    professional_summary: str | None = None

    education: list[Education] = Field(default_factory=list)
    work_experience: list[WorkExperience] = Field(default_factory=list)

    technical_skills: list[str] = Field(default_factory=list)
    skill_categories: list[SkillCategory] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    honors: list[str] = Field(default_factory=list)
    relevant_coursework: list[str] = Field(default_factory=list)
    activities: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    additional_sections: list[CVSection] = Field(default_factory=list)

    has_generative_ai_experience: bool = False
    generative_ai_evidence: str | None = None

    @field_validator("certifications")
    @classmethod
    def deduplicate_certifications(cls, values: list[str]) -> list[str]:
        return normalize_certifications(values)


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