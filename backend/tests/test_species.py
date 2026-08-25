import pytest

@pytest.mark.asyncio
async def test_species_crud(db_conn, species_id):
    r = await db_conn.fetchrow("SELECT * FROM bio.species WHERE id=$1", species_id)
    assert r is not None
    assert r["common_name"] == "Test Species"
    assert r["iucn_category"] == "LC"

@pytest.mark.asyncio
async def test_unique_scientific_name(db_conn):
    await db_conn.execute("DELETE FROM bio.species WHERE scientific_name='Unique species'")
    try:
        await db_conn.execute(
            "INSERT INTO bio.species (common_name, scientific_name, iucn_category) VALUES ($1,$2,$3)",
            "Sp1", "Unique species", "LC"
        )
        with pytest.raises(Exception) as exc:
            await db_conn.execute(
                "INSERT INTO bio.species (common_name, scientific_name, iucn_category) VALUES ($1,$2,$3)",
                "Sp2", "Unique species", "VU"
            )
        assert "duplicate" in str(exc.value).lower() or "unique" in str(exc.value).lower()
    finally:
        await db_conn.execute("DELETE FROM bio.species WHERE scientific_name='Unique species'")

@pytest.mark.asyncio
async def test_iucn_check(db_conn):
    with pytest.raises(Exception) as exc:
        await db_conn.execute(
            "INSERT INTO bio.species (common_name, scientific_name, iucn_category) VALUES ($1,$2,$3)",
            "Bad", "Bad species", "XX"
        )
    assert "check" in str(exc.value).lower() or "iucn" in str(exc.value).lower()