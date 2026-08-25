-- ============================================================================
-- CONSULTAS DE EVIDENCIA — Proyecto Bioma
-- Base: bioma_test_pgvector (pgvector/pg16) en localhost:5433
-- Ejecutar: psql "postgresql://postgres:postgres@localhost:5433/bioma_test_pgvector" -f sql/consultas_evidencia.sql
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. RLS POR NIVEL DE ACREDITACIÓN
-- El GUC app.current_user_id simula al actor autenticado (lo setea la API por token).
-- ----------------------------------------------------------------------------

-- Nivel 1 (Valentina, id=3): solo ve lo público O lo suyo aunque sea confidencial
BEGIN;
SET LOCAL ROLE app_user;
SELECT set_config('app.current_user_id', '3', true);
SELECT count(*)    AS visibles_nivel_1,
       count(*) FILTER (WHERE classification > 1 AND researcher_id <> 3) AS restringidos_ajenos  -- siempre 0: RLS
FROM bio.sightings WHERE is_voided = FALSE;
ROLLBACK;

-- Nivel 3 (Camila, id=1): ve todos los no anulados
BEGIN;
SET LOCAL ROLE app_user;
SELECT set_config('app.current_user_id', '1', true);
SELECT count(*) AS visibles_nivel_3 FROM bio.sightings WHERE is_voided = FALSE;
ROLLBACK;

-- Políticas definidas en el sistema
SELECT tablename, policyname, cmd FROM pg_policies WHERE schemaname = 'bio';

-- ----------------------------------------------------------------------------
-- 2. BÚSQUEDA VECTORIAL (RAG) — top-K por similitud coseno (<=>)
-- La API genera el embedding de la pregunta con text-embedding-3-small (1536 dims)
-- y ejecuta esta consulta SIEMPRE bajo SET LOCAL ROLE app_user (RLS activo).
-- ----------------------------------------------------------------------------
BEGIN;
SET LOCAL ROLE app_user;
SELECT set_config('app.current_user_id', '3', true);
WITH q AS (
  SELECT embedding FROM bio.sightings WHERE obs_ref = 'obs-5007'   -- proxy del embedding de una pregunta sobre jaguar
)
SELECT s.obs_ref,
       sp.common_name,
       si.name AS sitio,
       round((1 - (s.embedding <=> q.embedding))::numeric, 4) AS score_similitud
FROM bio.sightings s
CROSS JOIN q
JOIN bio.species sp ON sp.id = s.species_id
JOIN bio.sites   si ON si.id = s.site_id
WHERE s.is_voided = FALSE
ORDER BY s.embedding <=> q.embedding
LIMIT 5;
ROLLBACK;

-- ----------------------------------------------------------------------------
-- 3. TRIGGER DE EMBEDDINGS — consistencia en inserción
-- Si embedding llega NULL, el trigger BEFORE INSERT coloca placeholder (1536).
-- En producción el backfill (backend/scripts/backfill_embeddings.py) escribe el
-- vector real de OpenAI; aquí se demuestra que la fila nunca queda sin vector.
-- ----------------------------------------------------------------------------
INSERT INTO bio.sightings (obs_ref, researcher_id, species_id, site_id, classification,
                           exact_latitude, exact_longitude, field_notes, embedding)
VALUES ('obs-demo-trigger', 1, 7, 4, 2, 8.0, -74.0, 'Demo trigger embedding', NULL);
SELECT obs_ref, vector_dims(embedding) AS dims FROM bio.sightings WHERE obs_ref = 'obs-demo-trigger';
DELETE FROM bio.sightings WHERE obs_ref = 'obs-demo-trigger';

-- ----------------------------------------------------------------------------
-- 4. VISTAS VISOR vs TABLA BASE
-- avistamientos_visor une especie+sitio para alimentar al copiloto con contexto legible.
-- El filtro de la vista evalúa el GUC del actor: se consulta dentro del patrón de la API.
-- ----------------------------------------------------------------------------
BEGIN;
SET LOCAL ROLE app_user;
SELECT set_config('app.current_user_id', '3', true);
SELECT id, obs_ref, nombre_cientifico, nombre_comun, sitio_nombre, clasificacion
FROM bio.avistamientos_visor
WHERE anulado = FALSE
ORDER BY id;
ROLLBACK;

-- ----------------------------------------------------------------------------
-- 5. PAGINACIÓN KEYSET (usada por GET /avistamientos?marker=)
-- Más eficiente que OFFSET en tablas grandes: índice sobre (id) con filtro.
-- ----------------------------------------------------------------------------
SELECT id, obs_ref, classification
FROM bio.sightings
WHERE id > 5            -- marker = último id recibido por el cliente
ORDER BY id
LIMIT 10;

-- ----------------------------------------------------------------------------
-- 6. REGLAS DE NEGOCIO EN BD (CHECK + UNIQUE + PARTIAL UNIQUE)
-- ----------------------------------------------------------------------------
-- Clasificación solo 1..3:
DO $$ BEGIN
  INSERT INTO bio.sightings (obs_ref, researcher_id, species_id, site_id, classification,
                             exact_latitude, exact_longitude)
  VALUES ('obs-check-fail', 1, 7, 4, 9, 0, 0);
EXCEPTION WHEN check_violation THEN
  RAISE NOTICE 'OK: CHECK clasificacion rechazó nivel 9';
END $$;

-- Un avistamiento por investigador/obs_ref por día (unique parcial):
SELECT conname, pg_get_constraintdef(oid)
FROM pg_constraint
WHERE conrelid = 'bio.sightings'::regclass AND contype IN ('u','c');

-- ----------------------------------------------------------------------------
-- 7. FUNCIONES SECURITY DEFINER usadas por la API
-- ----------------------------------------------------------------------------
SELECT proname, prosecdef AS security_definer
FROM pg_proc
WHERE pronamespace = 'bio'::regnamespace AND proname IN (
  'registrar_avistamiento', 'editar_o_anular_avistamiento', 'listar_investigadores');

-- ----------------------------------------------------------------------------
-- 8. AUDITORÍA DEL COPILOTO: negativas posibles (referencia de diseño)
-- sin_contexto | fuera_alcance | sin_acreditacion | contexto_insuficiente
-- Se verifican vía API (ver postman_collection.json requests 08-11).
-- ----------------------------------------------------------------------------
