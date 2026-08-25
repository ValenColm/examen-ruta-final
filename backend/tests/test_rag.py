import pytest

@pytest.mark.asyncio
async def test_retrieve_context_returns_documents(db_conn, researcher_id, species_id, site_id):
    from app.application.rag_service import retrieve_context
    from app.infrastructure.ai.mock_provider import MockProvider

    await db_conn.execute(
        "INSERT INTO bio.sightings (obs_ref, researcher_id, species_id, site_id, classification, exact_latitude, exact_longitude, field_notes) VALUES ($1,$2,$3,$4,$5,$6,$7,$8)",
        "obs-rag-1", researcher_id, species_id, site_id, 1, 0.1, -70.0, "jaguar cerca del rio"
    )

    try:
        provider = MockProvider()
        results = await retrieve_context(researcher_id, provider, "¿Dónde hay jaguares?", k=5)
        assert isinstance(results, list)
        assert len(results) >= 1
        doc, score = results[0]
        assert hasattr(doc, "page_content")
        assert "obs_ref" in doc.metadata
        assert 0 <= score <= 1
    finally:
        await db_conn.execute("DELETE FROM bio.sightings WHERE obs_ref=$1", "obs-rag-1")

@pytest.mark.asyncio
async def test_retrieve_context_respects_rls(db_conn, researcher_id, species_id, site_id):
    from app.application.rag_service import retrieve_context
    from app.infrastructure.ai.mock_provider import MockProvider

    # Avistamiento confidencial de OTRO investigador
    other = await db_conn.fetchrow(
        "INSERT INTO bio.researchers (name, email, job_position, accreditation_level) VALUES ($1,$2,$3,$4) RETURNING id",
        "RLS Other", "rls-other@test.com", "Senior", 3
    )
    other_id = other["id"]

    await db_conn.execute(
        "INSERT INTO bio.sightings (obs_ref, researcher_id, species_id, site_id, classification, exact_latitude, exact_longitude, field_notes) VALUES ($1,$2,$3,$4,$5,$6,$7,$8)",
        "obs-rls-secret", other_id, species_id, site_id, 3, 0.2, -71.0, "registro confidencial ajeno"
    )

    try:
        # Investigador nivel 1 propio para la consulta
        low = await db_conn.fetchrow(
            "INSERT INTO bio.researchers (name, email, job_position, accreditation_level) VALUES ($1,$2,$3,$4) RETURNING id",
            "RLS Low", "rls-low@test.com", "Intern", 1
        )
        low_id = low["id"]

        provider = MockProvider()
        results = await retrieve_context(low_id, provider, "registro confidencial ajeno", k=10)
        obs_refs = [d.metadata["obs_ref"] for d, _ in results]
        assert "obs-rls-secret" not in obs_refs
    finally:
        await db_conn.execute("DELETE FROM bio.sightings WHERE obs_ref=$1", "obs-rls-secret")
        await db_conn.execute("DELETE FROM bio.researchers WHERE email IN ($1,$2)", "rls-other@test.com", "rls-low@test.com")
