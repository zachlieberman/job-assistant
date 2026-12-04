from sqlalchemy import Column, Integer, String, Text, Date, DateTime, ForeignKey, JSON, func
from app.database import Base



class Profile(Base):
    __tablename__ = "profiles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    linkedin_url = Column(String, nullable=True)
    github_url = Column(String, nullable=True)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class Resume(Base):
    __tablename__ = "resumes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class JobSearch(Base):
    __tablename__ = "job_searches"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    started_on = Column(Date, nullable=False)
    closed_on = Column(Date, nullable=True)


class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    company = Column(String, nullable=False)
    role = Column(String, nullable=False)
    status = Column(String, default="applied")
    date_applied = Column(Date, default=func.current_date())
    job_url = Column(String, nullable=True)
    job_description = Column(Text, nullable=False)
    resume_id = Column(Integer, ForeignKey("resumes.id"), nullable=True)
    tailored_resume = Column(Text, nullable=True)
    cover_letter = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    location = Column(String, nullable=True)
    salary_range = Column(String, nullable=True)
    search_id = Column(Integer, ForeignKey("job_searches.id"), nullable=True)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class PortfolioBio(Base):
    __tablename__ = "portfolio_bio"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False, default="")
    title = Column(String, nullable=False, default="")
    location = Column(String, nullable=True)
    bio = Column(Text, nullable=False, default="")
    email = Column(String, nullable=True)
    github_url = Column(String, nullable=True)
    linkedin_url = Column(String, nullable=True)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class PortfolioProject(Base):
    __tablename__ = "portfolio_projects"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    tags = Column(JSON, nullable=False, default=list)
    link = Column(String, nullable=True)
    sort_order = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class PortfolioExperience(Base):
    __tablename__ = "portfolio_experience"

    id = Column(Integer, primary_key=True, autoincrement=True)
    role = Column(String, nullable=False)
    company = Column(String, nullable=False)
    period = Column(String, nullable=False)
    bullets = Column(JSON, nullable=False, default=list)
    sort_order = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class StatusEvent(Base):
    __tablename__ = "status_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    application_id = Column(Integer, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False)
    from_status = Column(String, nullable=True)  # None for the initial "applied" creation event
    to_status = Column(String, nullable=False)
    changed_at = Column(DateTime, default=func.now())


class ClickEvent(Base):
    """One click on a tracked public-site link (resume, email, LinkedIn, GitHub)."""

    __tablename__ = "click_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    target = Column(String, nullable=False, index=True)
    page = Column(String, nullable=False)
    created_at = Column(DateTime, default=func.now(), nullable=False, index=True)
