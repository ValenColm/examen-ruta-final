import os
import asyncpg
from contextlib import asynccontextmanager
from pathlib import Path

def load_env():
    env_path = Path(__file__).resolve().parents[3] / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k, v)

load_env()

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5433/bioma_test_pgvector")

_pool: asyncpg.Pool | None = None

async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(DATABASE_URL)
    return _pool

@asynccontextmanager
async def with_rls(user_id: int):
    pool = await get_pool()
    conn = await pool.acquire()
    try:
        await conn.execute("BEGIN")
        await conn.execute("SET LOCAL ROLE app_user")
        await conn.execute("SELECT set_config('app.current_user_id', $1, true)", str(user_id))
        yield conn
        await conn.execute("COMMIT")
    except Exception:
        await conn.execute("ROLLBACK")
        raise
    finally:
        await pool.release(conn)
