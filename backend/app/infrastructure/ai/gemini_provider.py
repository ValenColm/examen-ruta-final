from app.domain.ai_provider import AIProvider
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_core.messages import SystemMessage, HumanMessage
from typing import List
import os

from app.infrastructure.ai.mock_provider import MockEmbeddings

class GeminiProvider(AIProvider):
    def __init__(self):
        api_key = os.getenv("GEMINI_API_KEY")
        self._chat_model = None
        if api_key and api_key.startswith("AIza"):
            self._chat_model = ChatGoogleGenerativeAI(
                model="gemini-2.0-flash",
                google_api_key=api_key,
                temperature=0.1,
                convert_system_message_to_human=True
            )
            self._embeddings = GoogleGenerativeAIEmbeddings(
                model="models/text-embedding-004",
                google_api_key=api_key
            )
        else:
            self._embeddings = MockEmbeddings()
    
    @property
    def chat_model(self):
        return self._chat_model
    
    @property
    def embeddings(self):
        return self._embeddings
    
    async def generate(self, system_prompt: str, user_question: str, context: str) -> str:
        if not self._chat_model:
            return self._mock_generate(system_prompt, user_question, context)
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=f"Contexto:\n{context}\n\nPregunta: {user_question}")
        ]
        resp = await self._chat_model.ainvoke(messages)
        return resp.content
    
    async def embed(self, text: str) -> List[float]:
        if not self._embeddings:
            return self._mock_embed(text)
        return await self._embeddings.aembed_query(text)
    
    def _mock_generate(self, system_prompt, user_question, context):
        if not context.strip():
            return "No tengo suficiente contexto para responder con seguridad."
        return f"[Gemini mock] {system_prompt[:40]}... Q:{user_question} Ctx:{context[:120]}"
    
    def _mock_embed(self, text):
        import hashlib
        h = hashlib.md5(text.encode()).hexdigest()
        return [(int(h[i % 32], 16) / 15.0) for i in range(1536)]