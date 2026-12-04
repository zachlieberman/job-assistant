from datetime import date

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, JobSearch

CURRENT_SEARCH_NAME = "Current search"


def normalize_search_name(name: str | None) -> str:
    cleaned = (name or "").strip()
    return cleaned or CURRENT_SEARCH_NAME


def search_sort_key(search: JobSearch) -> tuple:
    if search.closed_on is None:
        return (0, 0, -(search.id or 0))
    return (1, -search.closed_on.toordinal(), -(search.id or 0))


async def select_open_search(db: AsyncSession) -> JobSearch | None:
    result = await db.execute(
        select(JobSearch).where(JobSearch.closed_on.is_(None)).order_by(JobSearch.id)
    )
    return result.scalars().first()


async def list_searches(db: AsyncSession) -> list[JobSearch]:
    result = await db.execute(select(JobSearch))
    return sorted(result.scalars().all(), key=search_sort_key)


async def start_new_search(
    db: AsyncSession, name: str | None, *, on: date | None = None
) -> JobSearch:
    today = on or date.today()
    result = await db.execute(select(JobSearch).where(JobSearch.closed_on.is_(None)))
    for search in result.scalars().all():
        search.closed_on = today
    created = JobSearch(
        name=normalize_search_name(name),
        started_on=today,
        closed_on=None,
    )
    db.add(created)
    await db.flush()
    return created


async def ensure_open_search(db: AsyncSession) -> JobSearch:
    current = await select_open_search(db)
    if current is not None:
        return current
    return await start_new_search(db, None)


async def backfill_search_ids(db: AsyncSession) -> int:
    result = await db.execute(select(Application).where(Application.search_id.is_(None)))
    apps = list(result.scalars().all())
    if not apps:
        return 0
    current = await select_open_search(db)
    if current is None:
        dates = [app.date_applied for app in apps if app.date_applied is not None]
        earliest = min(dates) if dates else None
        name = f"Search started {earliest.isoformat()}" if earliest is not None else None
        current = await start_new_search(db, name, on=earliest)
    for app in apps:
        app.search_id = current.id
    return len(apps)


async def _ensure_search_id_column(db: AsyncSession) -> None:
    conn = await db.connection()
    dialect = conn.dialect.name
    if dialect == "postgresql":
        await db.execute(
            text(
                "ALTER TABLE applications ADD COLUMN IF NOT EXISTS "
                "search_id INTEGER REFERENCES job_searches(id)"
            )
        )
        return
    if dialect != "sqlite":
        return
    rows = (await db.execute(text("PRAGMA table_info(applications)"))).all()
    if any(row[1] == "search_id" for row in rows):
        return
    await db.execute(
        text("ALTER TABLE applications ADD COLUMN search_id INTEGER REFERENCES job_searches(id)")
    )


async def ensure_job_searches(db: AsyncSession) -> int:
    await _ensure_search_id_column(db)
    assigned = await backfill_search_ids(db)
    await db.commit()
    return assigned
