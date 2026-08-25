"""Backfill de embeddings reales (OpenAI text-embedding-3-small) para bio.sightings."""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

from app.infrastructure.database import get_pool
from app.infrastructure.ai.openai_provider import OpenAIProvider


async def backfill():
    provider = OpenAIProvider()
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT s.id, s.obs_ref, s.field_notes,
                   sp.common_name, sp.scientific_name, si.name AS sitio_nombre
            FROM bio.sightings s
            JOIN bio.species sp ON sp.id = s.species_id
            JOIN bio.sites si ON si.id = s.site_id
            WHERE s.field_notes IS NOT NULL
        """)
        print(f"Filas a re-embedir: {len(rows)}")
        for row in rows:
            texto = (
                f"Especie: {row['common_name']} ({row['scientific_name']}). "
                f"Sitio: {row['sitio_nombre']}. "
                f"Notas de campo: {row['field_notes']}"
            )
            emb = await provider.embeddings.aembed_query(texto)
            emb_str = "[" + ",".join(str(x) for x in emb) + "]"
            await conn.execute(
                "UPDATE bio.sightings SET embedding = $1::vector WHERE id = $2",
                emb_str,
                row["id"],
            )
            print(f"  {row['obs_ref']} actualizado ({len(emb)} dims)")
        distinct = await conn.fetchval("SELECT count(DISTINCT embedding) FROM bio.sightings")
        print(f"Embeddings distintos: {distinct}")


if __name__ == "__main__":
    asyncio.run(backfill())
