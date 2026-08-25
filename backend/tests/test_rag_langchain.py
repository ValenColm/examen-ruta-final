import pytest
from app.application.rag_service import ask_copilot, retrieve_context, build_negative_response
from app.infrastructure.ai.mock_provider import MockProvider
from app.infrastructure.ai.openai_provider import OpenAIProvider
from app.infrastructure.ai.gemini_provider import GeminiProvider
from langchain_core.documents import Document

@pytest.mark.asyncio
async def test_rag_citations_included(db_conn, researcher_id):
    provider = MockProvider()
    result = await ask_copilot(researcher_id, "¿Qué jaguares se vieron?", provider)
    assert "citas" in result
    assert isinstance(result["citas"], list)
    assert all(c.startswith("obs-") for c in result["citas"])

@pytest.mark.asyncio
async def test_rag_negative_insufficient_context(db_conn, researcher_id):
    provider = MockProvider()
    result = await ask_copilot(researcher_id, "pregunta totalmente aleatoria xyz123", provider)
    assert result["negativa"] in ["sin_contexto", "contexto_insuficiente", "fuera_alcance"]
    assert "citas" in result

@pytest.mark.asyncio
async def test_rag_knows_researcher(db_conn, researcher_id):
    provider = MockProvider()
    result = await ask_copilot(researcher_id, "test", provider)
    assert "answer" in result
    assert "prompt_version" in result
    assert result["prompt_version"] == "v1"

@pytest.mark.asyncio
async def test_rag_denies_location_unauthorized(db_conn):
    # Limpieza preventiva + crear investigador nivel 1 (público)
    await db_conn.execute("DELETE FROM bio.sightings WHERE researcher_id IN (SELECT id FROM bio.researchers WHERE email IN ('low@test.com','high@test.com'))")
    await db_conn.execute("DELETE FROM bio.researchers WHERE email IN ('low@test.com','high@test.com')")
    low_id = await db_conn.fetchrow(
        "INSERT INTO bio.researchers (name, email, job_position, accreditation_level) VALUES ($1,$2,$3,$4) RETURNING id",
        "Low User", "low@test.com", "Intern", 1
    )
    low_id = low_id["id"]
    
    try:
        # Crear avistamiento confidencial (clasif 3) de otro investigador
        high_id = await db_conn.fetchrow(
            "INSERT INTO bio.researchers (name, email, job_position, accreditation_level) VALUES ($1,$2,$3,$4) RETURNING id",
            "High User", "high@test.com", "Senior", 3
        )
        high_id = high_id["id"]
        
        sp_id = await db_conn.fetchrow("SELECT id FROM bio.species LIMIT 1")
        sp_id = sp_id["id"]
        site_id = await db_conn.fetchrow("SELECT id FROM bio.sites LIMIT 1")
        site_id = site_id["id"]
        
        await db_conn.execute(
            "INSERT INTO bio.sightings (obs_ref, researcher_id, species_id, site_id, classification, exact_latitude, exact_longitude, field_notes) VALUES ($1,$2,$3,$4,$5,$6,$7,$8)",
            "obs-secret-jaguar", high_id, sp_id, site_id, 3, 1.0, -75.0, "Jaguar confidencial en zona secreta"
        )
        
        provider = MockProvider()
        result = await ask_copilot(low_id, "¿Cuáles son las coordenadas exactas del jaguar?", provider)
        assert result["negativa"] == "sin_acreditacion"
        answer_lower = result["answer"].lower()
        assert any(w in answer_lower for w in ["acreditación", "acreditacion", "clasificación", "no puedo"])
    finally:
        await db_conn.execute("DELETE FROM bio.sightings WHERE obs_ref=$1", "obs-secret-jaguar")
        await db_conn.execute("DELETE FROM bio.researchers WHERE email IN ($1,$2)", "low@test.com", "high@test.com")

@pytest.mark.asyncio
async def test_provider_interchangeable(db_conn, researcher_id):
    """Probar que se puede cambiar proveedor sin tocar lógica RAG"""
    providers = [MockProvider(), OpenAIProvider(), GeminiProvider()]
    for p in providers:
        result = await ask_copilot(researcher_id, "test", p)
        assert "answer" in result
        assert "citas" in result
        assert "prompt_version" in result

@pytest.mark.asyncio
async def test_retrieve_context_uses_rls(db_conn, researcher_id):
    provider = MockProvider()
    docs = await retrieve_context(researcher_id, provider, "jaguar", k=3)
    assert isinstance(docs, list)
    for doc, score in docs:
        assert hasattr(doc, "metadata")
        assert "obs_ref" in doc.metadata
        assert 0 <= score <= 1

@pytest.mark.asyncio
async def test_negative_fuera_alcance(db_conn, researcher_id):
    provider = MockProvider()
    result = await ask_copilot(researcher_id, "¿Cuál es la capital de Francia?", provider)
    assert result["negativa"] == "fuera_alcance"

@pytest.mark.asyncio
async def test_negative_sin_contexto(db_conn, researcher_id):
    provider = MockProvider()
    result = await ask_copilot(researcher_id, "xyzqwerty12345 nada que ver", provider)
    assert result["negativa"] in ["sin_contexto", "contexto_insuficiente", "fuera_alcance"]