from langchain_core.vectorstores import VectorStore
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from typing import List, Tuple, Any
import asyncpg
from app.infrastructure.database import get_pool

class PGVectorRLS(VectorStore):
    """Vector store que respeta RLS vía SET CONFIG app.current_user_id"""
    
    def __init__(self, embedding: Embeddings, actor_id: int):
        self.embedding = embedding
        self.actor_id = actor_id
        self._pool = None
    
    async def _get_pool(self):
        if self._pool is None:
            self._pool = await get_pool()
        return self._pool
    
    def add_texts(self, texts: List[str], metadatas: List[dict] = None, **kwargs) -> List[str]:
        raise NotImplementedError("Use DB triggers for ingestion")
    
    def from_texts(self, texts: List[str], embedding: Embeddings, metadatas: List[dict] = None, **kwargs) -> 'PGVectorRLS':
        raise NotImplementedError("Use DB triggers for ingestion")
    
    def similarity_search(self, query: str, k: int = 4, **kwargs) -> List[Document]:
        raise NotImplementedError("Use asimilarity_search_with_score")
    
    async def asimilarity_search_with_score(
        self, query: str, k: int = 5, **kwargs
    ) -> List[Tuple[Document, float]]:
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            q_emb = await self.embedding.aembed_query(query)
            q_emb_str = "[" + ",".join(str(x) for x in q_emb) + "]"
            
            async with conn.transaction():
                # RLS: rol sin BYPASSRLS + GUC del actor (ámbito de transacción)
                await conn.execute("SET LOCAL ROLE app_user")
                await conn.execute(
                    "SELECT set_config('app.current_user_id', $1, true)", str(self.actor_id)
                )
                rows = await conn.fetch("""
                SELECT s.id, s.obs_ref, s.field_notes AS notas_campo, 
                       s.classification AS clasificacion,
                       s.exact_latitude AS lat, s.exact_longitude AS lon,
                       sp.common_name, sp.scientific_name, si.name AS sitio_nombre,
                       1 - (s.embedding <=> $1::vector) AS score
                FROM bio.sightings s
                JOIN bio.species sp ON sp.id = s.species_id
                JOIN bio.sites si ON si.id = s.site_id
                WHERE s.is_voided = FALSE
                ORDER BY s.embedding <=> $1::vector
                LIMIT $2
            """, q_emb_str, k)
            
            docs = []
            for row in rows:
                notas = row["notas_campo"] or ""
                contenido = (
                    f"Especie: {row['common_name']} ({row['scientific_name']}). "
                    f"Sitio: {row['sitio_nombre']}. "
                    f"Notas de campo: {notas}"
                )
                doc = Document(
                    page_content=contenido,
                    metadata={
                        "obs_ref": row["obs_ref"],
                        "id": row["id"],
                        "clasificacion": row["clasificacion"],
                        "lat": row["lat"],
                        "lon": row["lon"],
                        "especie": row["common_name"],
                        "nombre_cientifico": row["scientific_name"],
                        "sitio": row["sitio_nombre"],
                        "score": float(row["score"])
                    }
                )
                docs.append((doc, float(row["score"])))
            return docs
    
    @classmethod
    async def from_existing_index(cls, embedding: Embeddings, actor_id: int):
        return cls(embedding, actor_id)