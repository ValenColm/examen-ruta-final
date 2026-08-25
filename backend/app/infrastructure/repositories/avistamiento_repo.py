from app.infrastructure.database import get_pool, with_rls

async def registrar_avistamiento(obs_ref: str, investigador_id: int, especie_id: int, sitio_id: int, clasificacion: int, lat: float, lon: float, notas_campo: str):
    async with with_rls(investigador_id) as conn:
        await conn.execute("SELECT bio.registrar_avistamiento($1,$2,$3,$4,$5,$6,$7,$8)", obs_ref, investigador_id, especie_id, sitio_id, clasificacion, lat, lon, notas_campo)
        row = await conn.fetchrow("SELECT * FROM bio.avistamientos WHERE obs_ref=$1", obs_ref)
        return dict(row) if row else None

async def listar_avistamientos(actor_id: int, especie_id=None, sitio_id=None, clasificacion=None, limite=20, marker=None):
    async with with_rls(actor_id) as conn:
        query = """
          SELECT a.*, e.nombre_cientifico, e.nombre_comun, s.nombre AS sitio_nombre, s.region
          FROM bio.avistamientos a JOIN bio.especies e ON a.especie_id=e.id JOIN bio.sitios s ON a.sitio_id=s.id
          WHERE a.anulado=FALSE
        """
        params = []
        if clasificacion is not None:
            params.append(clasificacion); query += f" AND a.clasificacion=${len(params)}"
        if especie_id is not None:
            params.append(especie_id); query += f" AND a.especie_id=${len(params)}"
        if sitio_id is not None:
            params.append(sitio_id); query += f" AND a.sitio_id=${len(params)}"
        if marker is not None:
            params.append(marker); query += f" AND a.id < ${len(params)}"
        params.append(limite+1); query += f" ORDER BY a.registrado_en DESC, a.id DESC LIMIT ${len(params)}"
        rows = await conn.fetch(query, *params)
        has_more = len(rows) > limite
        datos = rows[:limite]
        return {"datos": [dict(r) for r in datos], "has_more": has_more}

async def encontrar_avistamiento(actor_id: int, avistamiento_id: int):
    async with with_rls(actor_id) as conn:
        row = await conn.fetchrow("SELECT * FROM bio.avistamientos_visor WHERE id=$1", avistamiento_id)
        return dict(row) if row else None

async def editar_o_anular(actor_id: int, avistamiento_id: int, nueva_clas=None, nuevas_notas=None):
    async with with_rls(actor_id) as conn:
        row = await conn.fetchrow("SELECT * FROM bio.editar_o_anular_avistamiento($1,$2,$3,$4)", avistamiento_id, nueva_clas, nuevas_notas, actor_id)
        return dict(row) if row else None

async def listar_investigadores():
    pool = await get_pool()
    rows = await pool.fetch("SELECT * FROM bio.listar_investigadores()")
    return [dict(r) for r in rows]
