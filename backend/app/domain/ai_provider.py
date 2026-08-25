from abc import ABC, abstractmethod
from typing import List
from langchain_core.language_models import BaseChatModel
from langchain_core.embeddings import Embeddings

class AIProvider(ABC):
    @property
    @abstractmethod
    def chat_model(self) -> BaseChatModel:
        """Modelo de chat LangChain para generación"""
        ...

    @property
    @abstractmethod
    def embeddings(self) -> Embeddings:
        """Modelo de embeddings LangChain para vectorización"""
        ...

    @abstractmethod
    async def generate(self, system_prompt: str, user_question: str, context: str) -> str:
        """Método legacy para compatibilidad"""
        ...

    @abstractmethod
    async def embed(self, text: str) -> List[float]:
        """Método legacy para compatibilidad"""
        ...
