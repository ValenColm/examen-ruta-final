import os
import pytest
import pytest_asyncio

os.environ.setdefault("DATABASE_URL", "postgresql://postgres:postgres@localhost:5433/bioma_test_pgvector")
os.environ.setdefault("JWT_SECRET", "test-secret")
os.environ.setdefault("GEMINI_API_KEY", "")
os.environ["OPENAI_API_KEY"] = ""

from app.infrastructure.database import get_pool

@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def pool():
    pool = await get_pool()
    yield pool
    await pool.close()

@pytest_asyncio.fixture(loop_scope="session")
async def db_conn(pool):
    # Sin transacción explícita: ask_copilot usa otras conexiones del pool
    # y necesita ver los datos de los fixtures (autocommit).
    async with pool.acquire() as conn:
        yield conn

@pytest_asyncio.fixture(loop_scope="session")
async def researcher_id(db_conn):
    await db_conn.execute("DELETE FROM bio.sightings WHERE researcher_id IN (SELECT id FROM bio.researchers WHERE email=$1)", "test@example.com")
    await db_conn.execute("DELETE FROM bio.researchers WHERE email=$1", "test@example.com")
    r = await db_conn.fetchrow(
        "INSERT INTO bio.researchers (name, email, job_position, accreditation_level) VALUES ($1,$2,$3,$4) RETURNING id",
        "Test User", "test@example.com", "Tester", 3
    )
    yield r["id"]
    await db_conn.execute("DELETE FROM bio.sightings WHERE researcher_id=$1", r["id"])
    await db_conn.execute("DELETE FROM bio.researchers WHERE id=$1", r["id"])

@pytest_asyncio.fixture(loop_scope="session")
async def species_id(db_conn):
    await db_conn.execute("DELETE FROM bio.sightings WHERE species_id IN (SELECT id FROM bio.species WHERE scientific_name=$1)", "Testus species")
    await db_conn.execute("DELETE FROM bio.species WHERE scientific_name=$1", "Testus species")
    r = await db_conn.fetchrow(
        "INSERT INTO bio.species (common_name, scientific_name, iucn_category) VALUES ($1,$2,$3) RETURNING id",
        "Test Species", "Testus species", "LC"
    )
    yield r["id"]

@pytest_asyncio.fixture(loop_scope="session")
async def site_id(db_conn):
    await db_conn.execute("DELETE FROM bio.sightings WHERE site_id IN (SELECT id FROM bio.sites WHERE name=$1 AND region=$2)", "Test Site", "Test Region")
    await db_conn.execute("DELETE FROM bio.sites WHERE name=$1 AND region=$2", "Test Site", "Test Region")
    r = await db_conn.fetchrow(
        "INSERT INTO bio.sites (name, region) VALUES ($1,$2) RETURNING id",
        "Test Site", "Test Region"
    )
    yield r["id"]
