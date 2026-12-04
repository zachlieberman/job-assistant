from pathlib import Path

from dotenv import load_dotenv

from app.services.llm import complete_json

load_dotenv()

PROMPTS_DIR = Path(__file__).parent.parent.parent / "prompts"

PROMPTS: dict[str, str] = {
    name: (PROMPTS_DIR / name).read_text()
    for name in ["resume_tailor.txt", "cover_letter.txt", "interview_prep.txt"]
}


async def tailor_resume(resume_text: str, job_description: str) -> dict:
    user = f"JOB DESCRIPTION:\n{job_description}\n\nRESUME:\n{resume_text}"
    return await complete_json(PROMPTS["resume_tailor.txt"], user, max_tokens=4000)


async def generate_cover_letter(
    resume_text: str,
    job_description: str,
    company_name: str,
    tone: str,
) -> dict:
    system = PROMPTS["cover_letter.txt"].replace("{tone}", tone)
    user = (
        f"COMPANY: {company_name}\n\n"
        f"JOB DESCRIPTION:\n{job_description}\n\n"
        f"RESUME:\n{resume_text}"
    )
    return await complete_json(system, user, max_tokens=2000)


async def generate_interview_prep(
    job_description: str,
    resume_text: str,
    question_types: list[str],
) -> dict:
    types_str = ", ".join(question_types)
    user = (
        f"REQUESTED QUESTION TYPES: {types_str}\n\n"
        f"JOB DESCRIPTION:\n{job_description}\n\n"
        f"CANDIDATE RESUME:\n{resume_text}"
    )
    return await complete_json(PROMPTS["interview_prep.txt"], user, max_tokens=1500)
