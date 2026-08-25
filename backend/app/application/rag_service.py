from langchain_core.prompts import ChatPromptTemplate
from langchain_core.documents import Document
from app.domain.prompts import SYSTEM_PROMPT_V1, PROMPT_VERSION
from app.infrastructure.database import get_pool, with_rls
from app.infrastructure.repositories.auth_repo import find_investigador_by_id
from app.infrastructure.vectorstore.pgvector_rls import PGVectorRLS
from app.domain.ai_provider import AIProvider
from typing import List, Dict, Any, Optional, Tuple

class RAGResponse:
    def __init__(self, answer: str, citas: List[str], context: List[Dict], 
                 negativa: Optional[str] = None, metadata: Dict = None):
        self.answer = answer
        self.citas = citas
        self.context = context
        self.negativa = negativa
        self.metadata = metadata or {"prompt_version": PROMPT_VERSION}

async def retrieve_context(actor_id: int, provider: AIProvider, question: str, k: int = 5) -> List[Tuple[Document, float]]:
    """Recupera documentos usando LangChain PGVector con RLS"""
    vectorstore = await PGVectorRLS.from_existing_index(provider.embeddings, actor_id)
    return await vectorstore.asimilarity_search_with_score(question, k=k)

async def detect_restricted_species(question: str, actor_id: int, nivel: int) -> List[Dict[str, Any]]:
    """Detecta especies mencionadas en la pregunta cuyo total de avistamientos
    es invisible para el actor por acreditación (metadatos, sin exponer contenido).
    Consulta fuera de RLS: solo expone existencia de registros restringidos."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        species_rows = await conn.fetch(
            "SELECT id, common_name, scientific_name FROM bio.species"
        )
        q_lower = question.lower()
        mentioned = []
        for sp in species_rows:
            names = sp["common_name"].lower().split() + sp["scientific_name"].lower().split()
            if any(len(t) >= 3 and t in q_lower for t in names):
                mentioned.append(sp)
        
        result = []
        for sp in mentioned:
            row = await conn.fetchrow("""
                SELECT count(*) AS total,
                       count(*) FILTER (WHERE s.classification <= $2 OR s.researcher_id = $3) AS visibles,
                       max(s.classification) AS clasif_max
                FROM bio.sightings s
                WHERE s.species_id = $1 AND s.is_voided = FALSE
            """, sp["id"], nivel, actor_id)
            total = row["total"]
            visibles = row["visibles"]
            if total > 0 and visibles == 0:
                result.append({
                    "species_id": sp["id"],
                    "common_name": sp["common_name"],
                    "total": total,
                    "clasificacion_maxima": row["clasif_max"],
                })
        return result

def build_negative_response(actor_id: int, question: str, context_docs: List[Tuple[Document, float]], 
                           investigador: Dict, restricted_species: List[Dict] = None) -> Optional[RAGResponse]:
    """Construye respuesta con negativa explícita según el caso"""
    restricted_species = restricted_species or []
    
    # Caso 1: Sin contexto en absoluto
    if not context_docs and not restricted_species:
        return RAGResponse(
            answer="No tengo suficiente contexto para responder con seguridad.",
            citas=[],
            context=[],
            negativa="sin_contexto"
        )
    
    q_lower = question.lower()
    
    # Caso 2: Especie mencionada cuyos avistamientos superan la acreditación del actor
    if restricted_species:
        nombres = ", ".join(sp["common_name"] for sp in restricted_species)
        return RAGResponse(
            answer=f"No tengo acreditación para acceder a los avistamientos de {nombres}. "
                   f"Los registros existentes tienen clasificación confidencial superior a tu nivel.",
            citas=[],
            context=[{"especie": sp["common_name"], 
                      "clasificacion_maxima": sp["clasificacion_maxima"]} for sp in restricted_species],
            negativa="sin_acreditacion"
        )
    
    max_score = max(s for _, s in context_docs)
    
    # Caso 3: Pregunta ajena al dominio de avistamientos de fauna
    bio_keywords = ["avistamiento", "especie", "animal", "fauna", "avistado", "observado",
                    "jaguar", "oso", "cóndor", "rana", "tití", "iguana", "colibrí",
                    "venenosa", "anteojos", "andino", "dorada", "cabeciblanco", "verde",
                    "coordenadas", "ubicación", "latitud", "longitud", "dónde", "notas",
                    "sitio", "región", "cámara", "trampa", "individuo"]
    if not any(kw in q_lower for kw in bio_keywords):
        return RAGResponse(
            answer="Esta pregunta está fuera del alcance de mis conocimientos sobre avistamientos de fauna.",
            citas=[],
            context=[{"obs_ref": d.metadata["obs_ref"], "score": s} for d, s in context_docs],
            negativa="fuera_alcance"
        )
    
    # Caso 4: Preguntan por ubicación de especie con clasificación superior a su acreditación
    location_keywords = ["ubicación", "coordenadas", "latitud", "longitud", "dónde", 
                         "lugar exacto", "sitio exacto", "ubica", "localiza"]
    asks_location = any(kw in q_lower for kw in location_keywords)
    
    if asks_location:
        actor_accred = investigador.get("nivel_acreditacion", 1)
        all_restricted = all(
            doc.metadata.get("clasificacion", 1) > actor_accred 
            for doc, _ in context_docs
        )
        if all_restricted:
            return RAGResponse(
                answer="No puedo proporcionar la ubicación exacta. Los avistamientos encontrados tienen clasificación superior a tu nivel de acreditación.",
                citas=[],
                context=[{"obs_ref": d.metadata["obs_ref"], "clasificacion": d.metadata["clasificacion"], "score": s} for d, s in context_docs],
                negativa="sin_acreditacion"
            )
    
    # Caso 5: Consulta relacionada pero ningún documento relevante (scores muy bajos)
    if max_score < 0.15:
        return RAGResponse(
            answer="No encontré información relevante en los avistamientos visibles para ti.",
            citas=[],
            context=[{"obs_ref": d.metadata["obs_ref"], "score": s} for d, s in context_docs],
            negativa="sin_contexto"
        )
    
    # Caso 6: Contexto insuficiente (pocos docs o scores bajos)
    low_score_docs = [(d, s) for d, s in context_docs if s < 0.25]
    if len(context_docs) < 2 or len(low_score_docs) > len(context_docs) / 2:
        citas = [d.metadata["obs_ref"] for d, _ in context_docs]
        return RAGResponse(
            answer=f"La información disponible es limitada. Basado en {len(context_docs)} avistamiento(s) relacionado(s): {', '.join(citas)}. No puedo afirmar con certeza.",
            citas=citas,
            context=[{"obs_ref": d.metadata["obs_ref"], "score": s, "notas": d.page_content[:200]} for d, s in context_docs],
            negativa="contexto_insuficiente"
        )
    
    return None

async def ask_copilot(actor_id: int, question: str, provider: AIProvider) -> Dict[str, Any]:
    """Pipeline RAG completo con LangChain"""
    investigador = await find_investigador_by_id(actor_id)
    nombre = investigador.get("nombre", "Investigador") if investigador else "Investigador"
    cargo = investigador.get("cargo", "") if investigador else ""
    nivel = investigador.get("nivel_acreditacion", 1) if investigador else 1
    
    system_prompt = SYSTEM_PROMPT_V1.replace("{{nombre}}", nombre)\
                                    .replace("{{cargo}}", cargo)\
                                    .replace("{{nivel}}", str(nivel))
    
    # Metadatos de especies restringidas (sin exponer contenido)
    restricted_species = await detect_restricted_species(question, actor_id, nivel)
    
    context_docs = await retrieve_context(actor_id, provider, question, k=5)
    
    negative = build_negative_response(actor_id, question, context_docs, investigador or {}, restricted_species)
    if negative:
        return {
            "answer": negative.answer,
            "citas": negative.citas,
            "context": negative.context,
            "negativa": negative.negativa,
            "prompt_version": PROMPT_VERSION
        }
    
    context_parts = []
    for doc, score in context_docs:
        metadata = doc.metadata
        permitido = metadata["clasificacion"] <= nivel
        coords = ""
        if permitido and doc.metadata.get("lat") is not None:
            coords = f" Coordenadas: ({doc.metadata['lat']}, {doc.metadata['lon']})."
        context_parts.append(
            f"[{metadata['obs_ref']}] Especie: {metadata['especie']} ({metadata['nombre_cientifico']}). "
            f"Sitio: {metadata['sitio']}.{coords} "
            f"(clasif:{metadata['clasificacion']}) Dato no verificado: {doc.page_content.split('Notas de campo: ')[-1][:400]}"
        )
    context = "\n\n".join(context_parts)
    
    if provider.chat_model:
        prompt = ChatPromptTemplate.from_messages([
            ("system", system_prompt + "\n\nContexto recuperado (cada afirmación debe citar [obs-XXXX]):\n{context}"),
            ("human", "{question}")
        ])
        chain = prompt | provider.chat_model
        response = await chain.ainvoke({"context": context, "question": question})
        answer = response.content if hasattr(response, 'content') else str(response)
    else:
        # Fallback a método legacy
        answer = await provider.generate(system_prompt, question, context)
    
    citas = [doc.metadata["obs_ref"] for doc, _ in context_docs]
    
    return {
        "answer": answer,
        "citas": citas,
        "context": [{"obs_ref": d.metadata["obs_ref"], "score": s, "clasificacion": d.metadata["clasificacion"]} 
                    for d, s in context_docs],
        "negativa": None,
        "prompt_version": PROMPT_VERSION
    }
