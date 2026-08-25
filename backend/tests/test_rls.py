import pytest

@pytest.mark.asyncio
async def test_rls_sighting_access(db_conn, researcher_id, species_id, site_id):
    # Limpieza preventiva de runs anteriores
    await db_conn.execute("DELETE FROM bio.sightings WHERE obs_ref IN ('obs-confidential','obs-low-own')")
    await db_conn.execute("DELETE FROM bio.sightings WHERE researcher_id IN (SELECT id FROM bio.researchers WHERE email='rls-access@test.com')")
    await db_conn.execute("DELETE FROM bio.researchers WHERE email='rls-access@test.com'")

    # Create another researcher with lower accreditation
    r2 = await db_conn.fetchrow(
        "INSERT INTO bio.researchers (name, email, job_position, accreditation_level) VALUES ($1,$2,$3,$4) RETURNING id",
        "Low User", "rls-access@test.com", "Intern", 1
    )
    low_id = r2["id"]

    try:
        # High accreditation researcher creates confidential sighting
        await db_conn.execute(
            "INSERT INTO bio.sightings (obs_ref, researcher_id, species_id, site_id, classification, exact_latitude, exact_longitude, field_notes) VALUES ($1,$2,$3,$4,$5,$6,$7,$8)",
            "obs-confidential", researcher_id, species_id, site_id, 3, 0.1, -70.0, "confidential note"
        )

        # High user (accreditation 3) can see classification 3
        async with db_conn.transaction():
            await db_conn.execute("SELECT set_config('app.current_user_id', $1, true)", str(researcher_id))
            rows = await db_conn.fetch("SELECT * FROM bio.sightings_visor WHERE classification=3")
            assert len(rows) >= 1

        # Low user (accreditation 1) cannot see classification 3
        async with db_conn.transaction():
            await db_conn.execute("SELECT set_config('app.current_user_id', $1, true)", str(low_id))
            rows = await db_conn.fetch("SELECT * FROM bio.sightings_visor WHERE classification=3")
            assert len(rows) == 0

        # Low user CAN see their own sightings even if classification > accreditation
        await db_conn.execute(
            "INSERT INTO bio.sightings (obs_ref, researcher_id, species_id, site_id, classification, exact_latitude, exact_longitude, field_notes) VALUES ($1,$2,$3,$4,$5,$6,$7,$8)",
            "obs-low-own", low_id, species_id, site_id, 3, 0.1, -70.0, "my own confidential"
        )
        async with db_conn.transaction():
            await db_conn.execute("SELECT set_config('app.current_user_id', $1, true)", str(low_id))
            rows = await db_conn.fetch("SELECT * FROM bio.sightings_visor WHERE obs_ref='obs-low-own'")
            assert len(rows) == 1
    finally:
        await db_conn.execute("DELETE FROM bio.sightings WHERE obs_ref IN ('obs-confidential','obs-low-own')")
        await db_conn.execute("DELETE FROM bio.researchers WHERE id=$1", low_id)

@pytest.mark.asyncio
async def test_rls_insert_own(db_conn, researcher_id, species_id, site_id):
    async with db_conn.transaction():
        await db_conn.execute("SELECT set_config('app.current_user_id', $1, true)", str(researcher_id))
        r = await db_conn.fetchrow(
            "INSERT INTO bio.sightings (obs_ref, researcher_id, species_id, site_id, classification, exact_latitude, exact_longitude) VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING id",
            "obs-rls-insert", researcher_id, species_id, site_id, 1, 0.1, -70.0
        )
        assert r is not None

    # Cannot insert with different researcher_id
    async with db_conn.transaction():
        await db_conn.execute("SELECT set_config('app.current_user_id', $1, true)", str(researcher_id))
        with pytest.raises(Exception):
            await db_conn.execute(
                "INSERT INTO bio.sightings (obs_ref, researcher_id, species_id, site_id, classification, exact_latitude, exact_longitude) VALUES ($1,$2,$3,$4,$5,$6,$7)",
                "obs-rls-fail", 99999, species_id, site_id, 1, 0.1, -70.0
            )