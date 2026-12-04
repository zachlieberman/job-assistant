from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import JobSearch
from app.schemas import JobSearchCreate, JobSearchResponse
from app.searches import list_searches, start_new_search

router = APIRouter(prefix="/searches", tags=["searches"])


def _response(search: JobSearch) -> JobSearchResponse:
    return JobSearchResponse(
        id=search.id,
        name=search.name,
        started_on=search.started_on,
        closed_on=search.closed_on,
        open=search.closed_on is None,
    )


@router.get("", response_model=list[JobSearchResponse])
async def get_searches(db: AsyncSession = Depends(get_db)):
    return [_response(search) for search in await list_searches(db)]


@router.post("", response_model=JobSearchResponse, status_code=201)
async def post_search(payload: JobSearchCreate, db: AsyncSession = Depends(get_db)):
    search = await start_new_search(db, payload.name)
    await db.commit()
    await db.refresh(search)
    return _response(search)
