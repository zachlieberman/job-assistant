from datetime import date

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.models import Application, JobSearch
from app.searches import ensure_job_searches

pytestmark = pytest.mark.asyncio

CSV_HEADER = "Company,Role,Stage,Date,Job Posting Link,Notes,Location,Salary Range\n"


async def _create(client, **overrides) -> dict:
    payload = {
        "company": "Acme",
        "role": "Engineer",
        "job_description": "Build things",
        **overrides,
    }
    resp = await client.post("/applications", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _links(client, search_id: int | None = None) -> dict[tuple[str, str], int]:
    url = "/applications/sankey-data"
    if search_id is not None:
        url = f"{url}?search_id={search_id}"
    body = (await client.get(url)).json()
    names = [node["name"] for node in body["nodes"]]
    return {
        (names[link["source"]], names[link["target"]]): link["value"] for link in body["links"]
    }


async def test_accepted_and_declined_are_valid_and_unknown_is_rejected(client):
    accepted = await _create(client, status="accepted")
    assert accepted["status"] == "accepted"

    declined = await client.put(f"/applications/{accepted['id']}", json={"status": "declined"})
    assert declined.status_code == 200
    assert declined.json()["status"] == "declined"

    created = await _create(client, status="declined")
    moved = await client.put(f"/applications/{created['id']}", json={"status": "accepted"})
    assert moved.status_code == 200
    assert moved.json()["status"] == "accepted"

    unknown = await client.post(
        "/applications",
        json={"company": "Acme", "role": "Engineer", "job_description": "d", "status": "unknown"},
    )
    assert unknown.status_code == 422
    still = await client.put(f"/applications/{created['id']}", json={"status": "nope"})
    assert still.status_code == 422
    assert (await client.get(f"/applications/{created['id']}")).json()["status"] == "accepted"


async def test_offer_flows_to_active_until_accepted_or_declined(client):
    waiting = await _create(client, company="Waiting", status="offer")
    taken = await _create(client, company="Taken", status="offer")
    turned_down = await _create(client, company="Turned down", status="offer")
    await _create(client, company="No", status="rejected")
    assert (await client.put(f"/applications/{taken['id']}", json={"status": "accepted"})).status_code == 200
    assert (await client.put(f"/applications/{turned_down['id']}", json={"status": "declined"})).status_code == 200

    links = await _links(client)
    assert links[("offer", "active")] == 1
    assert links[("offer", "accepted")] == 1
    assert links[("offer", "declined")] == 1
    assert ("accepted", "active") not in links
    assert ("declined", "active") not in links
    assert ("rejected", "active") not in links
    assert waiting["status"] == "offer"


async def test_sankey_search_filter_ignores_other_searches(client):
    first = await _create(client, status="offer")
    started = (await client.post("/searches", json={"name": "Later"})).json()
    await _create(client, status="applied")

    assert await _links(client, first["search_id"]) == {
        ("applied", "offer"): 1,
        ("offer", "active"): 1,
    }
    assert await _links(client, started["id"]) == {("applied", "active"): 1}


async def test_new_search_keeps_earlier_applications(client):
    before = await _create(client, company="Before")
    searches = (await client.get("/searches")).json()
    assert len(searches) == 1
    assert searches[0]["open"] is True
    assert searches[0]["name"] == "Current search"
    original_id = searches[0]["id"]
    assert before["search_id"] == original_id

    started = await client.post("/searches", json={"name": "Next"})
    assert started.status_code == 201
    new_search = started.json()
    assert new_search["name"] == "Next"
    assert new_search["open"] is True
    assert new_search["closed_on"] is None

    after = await _create(client, company="After")
    assert after["search_id"] == new_search["id"]
    assert before["search_id"] != after["search_id"]

    closed = (await client.get(f"/applications?search_id={original_id}")).json()
    assert [row["company"] for row in closed] == ["Before"]
    opened = (await client.get(f"/applications?search_id={new_search['id']}")).json()
    assert [row["company"] for row in opened] == ["After"]
    both = (await client.get("/applications")).json()
    assert {row["company"] for row in both} == {"Before", "After"}

    listing = (await client.get("/searches")).json()
    assert [row["id"] for row in listing] == [new_search["id"], original_id]
    assert listing[0]["open"] is True
    assert listing[1]["open"] is False
    assert listing[1]["closed_on"] is not None
    assert sum(1 for row in listing if row["open"]) == 1


async def test_blank_search_name_uses_current_search(client):
    resp = await client.post("/searches", json={"name": "   "})
    assert resp.status_code == 201
    assert resp.json()["name"] == "Current search"
    assert resp.json()["open"] is True


@pytest.mark.parametrize(
    ("stage", "expected"),
    [
        ("accepted", "accepted"),
        ("offer accepted", "accepted"),
        ("Accepted Offer", "accepted"),
        ("declined", "declined"),
        ("offer declined", "declined"),
        ("Declined Offer", "declined"),
    ],
)
async def test_csv_stage_aliases_for_offer_outcomes(client, stage, expected):
    started = (await client.post("/searches", json={"name": "Import"})).json()
    csv_content = CSV_HEADER + f"Stripe,Engineer,{stage},2024-01-15,,,,\n"
    resp = await client.post(
        "/applications/import-csv",
        files={"file": ("apps.csv", csv_content.encode(), "text/csv")},
    )
    assert resp.status_code == 200
    assert resp.json()["imported"] == 1
    apps = (await client.get("/applications")).json()
    assert apps[0]["status"] == expected
    assert apps[0]["search_id"] == started["id"]


async def test_ensure_job_searches_backfill_is_idempotent(db_session):
    later = date(2024, 6, 1)
    earlier = date(2024, 1, 2)
    db_session.add_all(
        [
            Application(
                company="Later",
                role="Engineer",
                status="applied",
                date_applied=later,
                job_description="",
            ),
            Application(
                company="Earlier",
                role="Engineer",
                status="offer",
                date_applied=earlier,
                job_description="",
            ),
        ]
    )
    await db_session.commit()

    assert await ensure_job_searches(db_session) == 2
    searches = (await db_session.execute(select(JobSearch))).scalars().all()
    assert len(searches) == 1
    assert searches[0].closed_on is None
    assert searches[0].name == "Search started 2024-01-02"
    assert searches[0].started_on == earlier

    apps = (await db_session.execute(select(Application))).scalars().all()
    assert {app.search_id for app in apps} == {searches[0].id}

    assert await ensure_job_searches(db_session) == 0
    again = (await db_session.execute(select(JobSearch))).scalars().all()
    assert len(again) == 1
    assert again[0].id == searches[0].id
    still = (await db_session.execute(select(Application))).scalars().all()
    assert {app.search_id for app in still} == {searches[0].id}


async def test_ensure_adds_a_missing_search_id_column():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(JobSearch.__table__.create)
        await conn.execute(
            text(
                "CREATE TABLE applications ("
                "id INTEGER PRIMARY KEY, company VARCHAR NOT NULL, role VARCHAR NOT NULL, "
                "status VARCHAR, date_applied DATE, job_url VARCHAR, job_description TEXT NOT NULL, "
                "resume_id INTEGER, tailored_resume TEXT, cover_letter TEXT, notes TEXT, "
                "location VARCHAR, salary_range VARCHAR, created_at DATETIME, updated_at DATETIME)"
            )
        )
        await conn.execute(
            text(
                "INSERT INTO applications (company, role, status, date_applied, job_description) "
                "VALUES ('Old', 'Engineer', 'applied', '2023-05-04', '')"
            )
        )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        assert await ensure_job_searches(session) == 1
        searches = (await session.execute(select(JobSearch))).scalars().all()
        assert len(searches) == 1
        assert searches[0].name == "Search started 2023-05-04"
        assert searches[0].closed_on is None
        app = (await session.execute(select(Application))).scalar_one()
        assert app.search_id == searches[0].id
        assert await ensure_job_searches(session) == 0
    await engine.dispose()
