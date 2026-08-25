import pytest
from app.infrastructure.ai.gemini_provider import GeminiProvider
from app.infrastructure.ai.mock_provider import MockProvider

@pytest.mark.asyncio
async def test_gemini_mock_embed():
    p = GeminiProvider()
    emb = await p.embed("jaguar")
    assert len(emb) == 1536  # text-embedding-3-small compatible dims
    assert all(isinstance(x, float) for x in emb)
    # Deterministic
    emb2 = await p.embed("jaguar")
    assert emb == emb2

@pytest.mark.asyncio
async def test_openai_provider_fallback():
    import os
    from app.infrastructure.ai.openai_provider import OpenAIProvider
    saved = os.environ.pop("OPENAI_API_KEY", None)
    try:
        p = OpenAIProvider()
        assert p.chat_model is None          # sin key -> mock chat
        assert p.embeddings is not None      # pero embeddings siempre disponibles
        emb = await p.embed("oso de anteojos")
        assert len(emb) == 1536
    finally:
        if saved is not None:
            os.environ["OPENAI_API_KEY"] = saved

@pytest.mark.asyncio
async def test_gemini_mock_generate():
    p = GeminiProvider()
    ans = await p.generate("System prompt", "question", "context about jaguar")
    assert "Gemini mock" in ans
    assert "question" in ans
    assert "context" in ans

@pytest.mark.asyncio
async def test_mock_provider():
    p = MockProvider()
    ans = await p.generate("System", "question", "")
    assert "contexto" in ans.lower()

    ans = await p.generate("System", "question", "some context")
    assert "context" in ans.lower()