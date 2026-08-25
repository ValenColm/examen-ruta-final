from app.domain.ai_provider import AIProvider
from langchain_core.language_models import BaseChatModel
from langchain_core.embeddings import Embeddings
from typing import List, Optional, Any

class MockChatModel(BaseChatModel):
    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        from langchain_core.outputs import ChatGeneration, ChatResult
        content = "Respuesta mock basada en contexto"
        for m in messages:
            if hasattr(m, 'content') and 'Contexto:' in m.content:
                content = f"Respuesta mock: {m.content[:200]}"
                break
        return ChatResult(generations=[ChatGeneration(message=self._make_message(content))])
    
    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
        return self._generate(messages, stop, run_manager, **kwargs)
    
    @property
    def _llm_type(self):
        return "mock"
    
    def _make_message(self, content):
        from langchain_core.messages import AIMessage
        return AIMessage(content=content)

class MockEmbeddings(Embeddings):
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return [self.embed_query(t) for t in texts]
    
    async def aembed_documents(self, texts: List[str]) -> List[List[float]]:
        return self.embed_documents(texts)
    
    def embed_query(self, text: str) -> List[float]:
        import hashlib
        h = hashlib.md5(text.encode()).hexdigest()
        return [(int(h[i % 32], 16) / 15.0) for i in range(1536)]
    
    async def aembed_query(self, text: str) -> List[float]:
        return self.embed_query(text)

class MockProvider(AIProvider):
    def __init__(self):
        self._chat_model = MockChatModel()
        self._embeddings = MockEmbeddings()
    
    @property
    def chat_model(self):
        return self._chat_model
    
    @property
    def embeddings(self):
        return self._embeddings
    
    async def generate(self, system_prompt: str, user_question: str, context: str) -> str:
        if not context.strip():
            return "No tengo suficiente contexto para responder con seguridad."
        return f"Respuesta mock basada en contexto: {context[:200]}"
    
    async def embed(self, text: str) -> List[float]:
        return await self._embeddings.aembed_query(text)