from typing import TypedDict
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