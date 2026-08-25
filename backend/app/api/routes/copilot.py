from fastapi import APIRouter, Depends
from app.api.middlewares.auth_middleware import get_current_actor
from app.application.rag_service import ask_copilot
from app.infrastructure.ai.openai_provider import OpenAIProvider
from app.infrastructure.ai.gemini_provider import GeminiProvider
from app.infrastructure.ai.mock_provider import MockProvider
from app.api.schemas import CopilotAskRequest, CopilotAskResponse

router = APIRouter(prefix="/copilot", tags=["Copilot RAG"])

# Provider intercambiable via env variable AI_PROVIDER (openai, gemini, mock)
import os
_provider_name = os.getenv("AI_PROVIDER", "openai").lower()
if _provider_name == "gemini":
    provider = GeminiProvider()
elif _provider_name == "mock":
    provider = MockProvider()
else:
    provider = OpenAIProvider()

@router.post("/ask", response_model=CopilotAskResponse, summary="Preguntar al copiloto RAG")
async def ask(body: CopilotAskRequest, actor=Depends(get_current_actor)):
    result = await ask_copilot(actor["userId"], body.question, provider)
    return result

@router.get("/providers", summary="Listar proveedores disponibles")
async def list_providers():
    return {
        "current": type(provider).__name__,
        "available": ["OpenAIProvider", "GeminiProvider", "MockProvider"],
        "prompt_version": "v1"
    }
