from pydantic import BaseModel, EmailStr, HttpUrl, field_validator
from typing import Optional, List, Literal
from datetime import date, datetime

ApplicationStatus = Literal[
    "applied",
    "recruiter_screen",
    "interview",
    "final_interview",
    "offer",
    "accepted",
    "declined",
    "rejected",
]
CoverLetterTone = Literal["professional", "conversational", "enthusiastic"]
MAX_TEXT_LENGTH = 50_000


def _blank_to_none(value):
    """Treat a cleared form field ("") as unset rather than an invalid email/URL."""
    if isinstance(value, str) and value.strip() == "":
        return None
    return value


def _url_to_str(value):
    """Store validated HttpUrl values as plain strings (matches the DB column type)."""
    return str(value) if value is not None else value


# Portfolio bio
class PortfolioBioUpdate(BaseModel):
    name: Optional[str] = None
    title: Optional[str] = None
    location: Optional[str] = None
    bio: Optional[str] = None
    email: Optional[EmailStr] = None
    github_url: Optional[HttpUrl] = None
    linkedin_url: Optional[HttpUrl] = None

    @field_validator("email", "github_url", "linkedin_url", mode="before")
    @classmethod
    def _blank_to_none_validator(cls, v):
        return _blank_to_none(v)

    @field_validator("github_url", "linkedin_url")
    @classmethod
    def _stringify_url(cls, v):
        return _url_to_str(v)


class PortfolioBioResponse(BaseModel):
    id: int
    name: str
    title: str
    location: Optional[str]
    bio: str
    email: Optional[str]
    github_url: Optional[str]
    linkedin_url: Optional[str]
    updated_at: datetime

    model_config = {"from_attributes": True}


# Portfolio projects
class PortfolioProjectCreate(BaseModel):
    name: str
    description: str
    tags: List[str] = []
    link: Optional[HttpUrl] = None
    sort_order: int = 0

    @field_validator("link", mode="before")
    @classmethod
    def _blank_link_to_none(cls, v):
        return _blank_to_none(v)

    @field_validator("link")
    @classmethod
    def _stringify_link(cls, v):
        return _url_to_str(v)


class PortfolioProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[List[str]] = None
    link: Optional[HttpUrl] = None
    sort_order: Optional[int] = None

    @field_validator("link", mode="before")
    @classmethod
    def _blank_link_to_none(cls, v):
        return _blank_to_none(v)

    @field_validator("link")
    @classmethod
    def _stringify_link(cls, v):
        return _url_to_str(v)


class PortfolioProjectResponse(BaseModel):
    id: int
    name: str
    description: str
    tags: List[str]
    link: Optional[str]
    sort_order: int

    model_config = {"from_attributes": True}


# Portfolio experience
class PortfolioExperienceCreate(BaseModel):
    role: str
    company: str
    period: str
    bullets: List[str] = []
    sort_order: int = 0


class PortfolioExperienceUpdate(BaseModel):
    role: Optional[str] = None
    company: Optional[str] = None
    period: Optional[str] = None
    bullets: Optional[List[str]] = None
    sort_order: Optional[int] = None


class PortfolioExperienceResponse(BaseModel):
    id: int
    role: str
    company: str
    period: str
    bullets: List[str]
    sort_order: int

    model_config = {"from_attributes": True}


# Profile
class ProfileUpdate(BaseModel):
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None


class ProfileResponse(BaseModel):
    id: int
    linkedin_url: Optional[str]
    github_url: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# Resume (stored in profile)
class ResumeCreate(BaseModel):
    name: str
    content: str

    @field_validator("content")
    @classmethod
    def check_max_length(cls, v: str) -> str:
        if len(v) > MAX_TEXT_LENGTH:
            raise ValueError(f"Input too long (max {MAX_TEXT_LENGTH} characters)")
        return v


class ResumeUpdate(BaseModel):
    name: Optional[str] = None
    content: Optional[str] = None


class ResumeResponse(BaseModel):
    id: int
    name: str
    content: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# Resume tailoring
class ResumeTailorRequest(BaseModel):
    resume_text: str
    job_description: str

    @field_validator("resume_text", "job_description")
    @classmethod
    def check_max_length(cls, v: str) -> str:
        if len(v) > MAX_TEXT_LENGTH:
            raise ValueError(f"Input too long (max {MAX_TEXT_LENGTH} characters)")
        return v


class ResumeChange(BaseModel):
    original: str
    updated: str
    reason: str


class GapFlag(BaseModel):
    requirement: str
    recommendation: str


class ResumeTailorResponse(BaseModel):
    tailored_resume: str
    changes: List[ResumeChange]
    keyword_matches: List[str]
    missing_keywords: List[str]
    positioning: str = ""
    gaps: List[GapFlag] = []
    red_flags: List[str] = []
    open_questions: List[str] = []


# Cover Letter
class CoverLetterRequest(BaseModel):
    resume_text: str
    job_description: str
    company_name: str
    tone: CoverLetterTone = "professional"

    @field_validator("resume_text", "job_description")
    @classmethod
    def check_max_length(cls, v: str) -> str:
        if len(v) > MAX_TEXT_LENGTH:
            raise ValueError(f"Input too long (max {MAX_TEXT_LENGTH} characters)")
        return v


class CoverLetterResponse(BaseModel):
    cover_letter: str
    gaps: List[GapFlag] = []
    red_flags: List[str] = []
    open_questions: List[str] = []


# Applications
class ApplicationCreate(BaseModel):
    company: str
    role: str
    job_url: Optional[str] = None
    job_description: str
    status: ApplicationStatus = "applied"
    notes: Optional[str] = None
    location: Optional[str] = None
    salary_range: Optional[str] = None

    @field_validator("job_description")
    @classmethod
    def check_max_length(cls, v: str) -> str:
        if len(v) > MAX_TEXT_LENGTH:
            raise ValueError(f"Input too long (max {MAX_TEXT_LENGTH} characters)")
        return v


class ApplicationUpdate(BaseModel):
    status: Optional[ApplicationStatus] = None
    notes: Optional[str] = None
    tailored_resume: Optional[str] = None
    cover_letter: Optional[str] = None
    job_url: Optional[str] = None
    resume_id: Optional[int] = None
    location: Optional[str] = None
    salary_range: Optional[str] = None


class ApplicationResponse(BaseModel):
    id: int
    company: str
    role: str
    status: str
    date_applied: date
    job_url: Optional[str]
    job_description: str
    resume_id: Optional[int]
    tailored_resume: Optional[str]
    cover_letter: Optional[str]
    notes: Optional[str]
    location: Optional[str]
    salary_range: Optional[str]
    search_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class JobSearchCreate(BaseModel):
    name: Optional[str] = None


class JobSearchResponse(BaseModel):
    id: int
    name: str
    started_on: date
    closed_on: Optional[date] = None
    open: bool


# Interview
class InterviewPrepRequest(BaseModel):
    job_description: str
    resume_text: str
    question_types: List[str]


class InterviewQuestion(BaseModel):
    question: str
    type: str
    tip: str


class InterviewPrepResponse(BaseModel):
    questions: List[InterviewQuestion]
