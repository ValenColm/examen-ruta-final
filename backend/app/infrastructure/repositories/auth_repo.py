from app.infrastructure.database import get_pool
import hashlib

def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

async def find_investigador_by_email(email: str):
    pool = await get_pool()
    row = await pool.fetchrow("SELECT id, nombre, email, cargo, nivel_acreditacion, password_hash FROM bio.investigadores WHERE email=$1", email)
    return dict(row) if row else None

async def find_investigador_by_id(id_: int):
    pool = await get_pool()
    row = await pool.fetchrow("SELECT id, nombre, email, cargo, nivel_acreditacion FROM bio.investigadores WHERE id=$1", id_)
    return dict(row) if row else None

async def create_investigador(nombre: str, email: str, password_hash: str, cargo: str = "Investigador", nivel: int = 1):
    """Crea un investigador. El nivel se asigna por defecto al mínimo (1);
    la acreditación superior la otorga un administrador."""
    import asyncpg
    pool = await get_pool()
    try:
        row = await pool.fetchrow(
            """INSERT INTO bio.researchers (name, email, password_hash, job_position, accreditation_level)
               VALUES ($1,$2,$3,$4,$5)
               RETURNING id, name AS nombre, email, job_position AS cargo, accreditation_level AS nivel_acreditacion""",
            nombre, email, password_hash, cargo, nivel,
        )
        return dict(row) if row else None
    except asyncpg.UniqueViolationError:
        return None

async def store_refresh(investigador_id: int, token_hash: str, expires_at):
    pool = await get_pool()
    await pool.execute("INSERT INTO bio.bio_refresh_tokens (investigador_id, token_hash, expires_at) VALUES ($1,$2,$3)", investigador_id, token_hash, expires_at)

async def find_refresh(token_hash: str):
    pool = await get_pool()
    row = await pool.fetchrow("SELECT * FROM bio.bio_refresh_tokens WHERE token_hash=$1", token_hash)
    return dict(row) if row else None

async def revoke_refresh(token_hash: str, replaced_by: str | None):
    pool = await get_pool()
    await pool.execute("UPDATE bio.bio_refresh_tokens SET revoked_at=now(), replaced_by_hash=$2 WHERE token_hash=$1", token_hash, replaced_by)
