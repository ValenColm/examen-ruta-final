import pytest

@pytest.mark.asyncio
async def test_researcher_crud(db_conn, researcher_id):
    # Create verified in fixture
    r = await db_conn.fetchrow("SELECT * FROM bio.researchers WHERE id=$1", researcher_id)
    assert r is not None
    assert r["name"] == "Test User"
    assert r["accreditation_level"] == 3

    # Update
    await db_conn.execute("UPDATE bio.researchers SET name=$1 WHERE id=$2", "Updated", researcher_id)
    r = await db_conn.fetchrow("SELECT name FROM bio.researchers WHERE id=$1", researcher_id)
    assert r["name"] == "Updated"

@pytest.mark.asyncio
async def test_unique_email(db_conn):
    await db_conn.execute("DELETE FROM bio.researchers WHERE email='unique@test.com'")
    try:
        await db_conn.execute(
            "INSERT INTO bio.researchers (name, email, job_position, accreditation_level) VALUES ($1,$2,$3,$4)",
            "User1", "unique@test.com", "Pos1", 1
        )
        with pytest.raises(Exception) as exc:
            await db_conn.execute(
                "INSERT INTO bio.researchers (name, email, job_position, accreditation_level) VALUES ($1,$2,$3,$4)",
                "User2", "unique@test.com", "Pos2", 2
            )
        assert "duplicate key" in str(exc.value).lower() or "unique" in str(exc.value).lower()
    finally:
        await db_conn.execute("DELETE FROM bio.researchers WHERE email='unique@test.com'")

@pytest.mark.asyncio
async def test_accreditation_check(db_conn):
    with pytest.raises(Exception) as exc:
        await db_conn.execute(
            "INSERT INTO bio.researchers (name, email, job_position, accreditation_level) VALUES ($1,$2,$3,$4)",
            "Bad", "bad@test.com", "Pos", 5
        )
    assert "check" in str(exc.value).lower() or "accreditation" in str(exc.value).lower()