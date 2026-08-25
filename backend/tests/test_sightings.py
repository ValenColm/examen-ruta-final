import pytest

@pytest.mark.asyncio
async def test_sighting_crud(db_conn, researcher_id, species_id, site_id):
    r = await db_conn.fetchrow(
        "INSERT INTO bio.sightings (obs_ref, researcher_id, species_id, site_id, classification, exact_latitude, exact_longitude, field_notes) VALUES ($1,$2,$3,$4,$5,$6,$7,$8) RETURNING id",
        "obs-test-001", researcher_id, species_id, site_id, 1, 0.1, -70.0, "test note"
    )
    assert r is not None
    sighting_id = r["id"]

    r = await db_conn.fetchrow("SELECT * FROM bio.sightings WHERE id=$1", sighting_id)
    assert r["obs_ref"] == "obs-test-001"
    assert r["classification"] == 1
    assert r["embedding"] is not None

@pytest.mark.asyncio
async def test_classification_check(db_conn, researcher_id, species_id, site_id):
    with pytest.raises(Exception) as exc:
        await db_conn.execute(
            "INSERT INTO bio.sightings (obs_ref, researcher_id, species_id, site_id, classification, exact_latitude, exact_longitude) VALUES ($1,$2,$3,$4,$5,$6,$7)",
            "obs-bad", researcher_id, species_id, site_id, 5, 0.1, -70.0
        )
    assert "check" in str(exc.value).lower()

@pytest.mark.asyncio
async def test_partial_unique_day(db_conn, researcher_id, species_id, site_id):
    await db_conn.execute(
        "INSERT INTO bio.sightings (obs_ref, researcher_id, species_id, site_id, classification, exact_latitude, exact_longitude, field_notes) VALUES ($1,$2,$3,$4,$5,$6,$7,$8)",
        "obs-unique-1", researcher_id, species_id, site_id, 1, 0.1, -70.0, "note 1"
    )
    with pytest.raises(Exception) as exc:
        await db_conn.execute(
            "INSERT INTO bio.sightings (obs_ref, researcher_id, species_id, site_id, classification, exact_latitude, exact_longitude, field_notes) VALUES ($1,$2,$3,$4,$5,$6,$7,$8)",
            "obs-unique-2", researcher_id, species_id, site_id, 1, 0.1, -70.0, "note 2"
        )
    assert "duplicate" in str(exc.value).lower() or "unique" in str(exc.value).lower()

@pytest.mark.asyncio
async def test_partial_unique_allows_void(db_conn, researcher_id, species_id, site_id):
    await db_conn.execute(
        "INSERT INTO bio.sightings (obs_ref, researcher_id, species_id, site_id, classification, exact_latitude, exact_longitude, field_notes, is_voided) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)",
        "obs-void-1", researcher_id, species_id, site_id, 1, 0.1, -70.0, "note 1", True
    )
    # voided = true should not conflict
    r = await db_conn.fetchrow(
        "INSERT INTO bio.sightings (obs_ref, researcher_id, species_id, site_id, classification, exact_latitude, exact_longitude, field_notes) VALUES ($1,$2,$3,$4,$5,$6,$7,$8) RETURNING id",
        "obs-void-2", researcher_id, species_id, site_id, 1, 0.1, -70.0, "note 2"
    )
    assert r is not None