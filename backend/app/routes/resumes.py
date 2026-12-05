from fastapi import APIRouter, HTTPException, Depends, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from app.database import get_db
from app.models import Resume
from app.schemas import ResumeCreate, ResumeUpdate, ResumeResponse
from app.services.resume_text import extract_resume_text

router = APIRouter(prefix="/resumes", tags=["resumes"])


@router.get("", response_model=List[ResumeResponse])
async def list_resumes(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Resume).order_by(Resume.created_at.desc()))
    return result.scalars().all()


@router.post("", response_model=ResumeResponse, status_code=201)
async def create_resume(payload: ResumeCreate, db: AsyncSession = Depends(get_db)):
    resume = Resume(**payload.model_dump())
    db.add(resume)
    await db.commit()
    await db.refresh(resume)
    return resume


@router.post("/extract")
async def extract_resume(file: UploadFile = File(...)):
    data = await file.read()
    try:
        text = extract_resume_text(file.filename or "", data)
    except ValueError as exc:
        status = 413 if "too large" in str(exc).lower() and "8 MB" in str(exc) else 400
        raise HTTPException(status_code=status, detail=str(exc)) from exc
    return {"text": text}


@router.get("/{resume_id}", response_model=ResumeResponse)
async def get_resume(resume_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Resume).where(Resume.id == resume_id))
    resume = result.scalar_one_or_none()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    return resume


@router.put("/{resume_id}", response_model=ResumeResponse)
async def update_resume(resume_id: int, payload: ResumeUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Resume).where(Resume.id == resume_id))
    resume = result.scalar_one_or_none()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(resume, field, value)
    await db.commit()
    await db.refresh(resume)
    return resume


@router.delete("/{resume_id}", status_code=204)
async def delete_resume(resume_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Resume).where(Resume.id == resume_id))
    resume = result.scalar_one_or_none()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    await db.delete(resume)
    await db.commit()
