-- ============================================================
-- DDL: Proyecto Integrador Bioma - PostgreSQL 15+ (ENGLISH, bio_ prefix)
-- Modelo normalizado 3FN a partir de seed.json — traducido a inglés
-- ============================================================

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE SCHEMA IF NOT EXISTS bio;

-- ------------------------------------------------------------
-- TABLE 1: bio_researchers
-- ------------------------------------------------------------
CREATE TABLE bio.researchers (
    id BIGSERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    job_position VARCHAR(100) NOT NULL,
    accreditation_level SMALLINT NOT NULL CHECK (accreditation_level IN (1, 2, 3)),
    password_hash TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ------------------------------------------------------------
-- TABLE 2: bio_species
-- ------------------------------------------------------------
CREATE TABLE bio.species (
    id BIGSERIAL PRIMARY KEY,
    common_name VARCHAR(100) NOT NULL,
    scientific_name VARCHAR(150) NOT NULL UNIQUE,
    iucn_category VARCHAR(10) NOT NULL CHECK (iucn_category IN ('EN','VU','NT','LC','CR','EX','EW')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ------------------------------------------------------------
-- TABLE 3: bio_sites
-- ------------------------------------------------------------
CREATE TABLE bio.sites (
    id BIGSERIAL PRIMARY KEY,
    name VARCHAR(150) NOT NULL UNIQUE,
    region VARCHAR(100) NOT NULL,
    approx_location TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ------------------------------------------------------------
-- TABLE 4: bio_sightings (avistamientos)
-- ------------------------------------------------------------
CREATE TABLE bio.sightings (
    id BIGSERIAL PRIMARY KEY,
    obs_ref VARCHAR(20) NOT NULL UNIQUE,
    researcher_id BIGINT NOT NULL REFERENCES bio.researchers(id) ON DELETE RESTRICT,
    species_id BIGINT NOT NULL REFERENCES bio.species(id) ON DELETE RESTRICT,
    site_id BIGINT NOT NULL REFERENCES bio.sites(id) ON DELETE RESTRICT,
    classification SMALLINT NOT NULL CHECK (classification IN (1, 2, 3)),
    exact_latitude DOUBLE PRECISION NOT NULL CHECK (exact_latitude >= -90 AND exact_latitude <= 90),
    exact_longitude DOUBLE PRECISION NOT NULL CHECK (exact_longitude >= -180 AND exact_longitude <= 180),
    field_notes TEXT,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    edited_at TIMESTAMPTZ,
    is_voided BOOLEAN NOT NULL DEFAULT FALSE,
    voided_at TIMESTAMPTZ,
    embedding vector(1536) -- OpenAI text-embedding-3-small (pgvector 0.8.6, Docker pgvector/pgvector:pg16); dev fallback TEXT if extension missing
);

CREATE UNIQUE INDEX idx_sighting_unique_day
ON bio.sightings (researcher_id, species_id, site_id, ((recorded_at AT TIME ZONE 'UTC')::date))
WHERE is_voided = FALSE;

CREATE INDEX idx_sighting_researcher ON bio.sightings (researcher_id);
CREATE INDEX idx_sighting_species ON bio.sightings (species_id);
CREATE INDEX idx_sighting_site ON bio.sightings (site_id);
CREATE INDEX idx_sighting_classification ON bio.sightings (classification);
CREATE INDEX idx_sighting_recorded ON bio.sightings (recorded_at DESC);
CREATE INDEX idx_sighting_voided ON bio.sightings (is_voided);

-- Backwards compatibility views (español) — trazabilidad seed.json
CREATE OR REPLACE VIEW bio.investigadores AS SELECT id, name AS nombre, email, job_position AS cargo, accreditation_level AS nivel_acreditacion, password_hash, created_at AS fecha_creacion, updated_at AS ultima_actualizacion FROM bio.researchers;
CREATE OR REPLACE VIEW bio.especies AS SELECT id, common_name AS nombre_comun, scientific_name AS nombre_cientifico, iucn_category AS categoria_iucn, created_at AS fecha_creacion FROM bio.species;
CREATE OR REPLACE VIEW bio.sitios AS SELECT id, name AS nombre, region, approx_location AS ubicacion_aproximada, created_at AS fecha_creacion FROM bio.sites;
CREATE OR REPLACE VIEW bio.avistamientos AS SELECT id, obs_ref, researcher_id AS investigador_id, species_id AS especie_id, site_id AS sitio_id, classification AS clasificacion, exact_latitude AS latitud_exacta, exact_longitude AS longitud_exacta, field_notes AS notas_campo, recorded_at AS registrado_en, edited_at AS editado_en, is_voided AS anulado, voided_at AS fecha_anulacion, embedding FROM bio.sightings;

-- ------------------------------------------------------------
-- Functions (Block 3)
-- ------------------------------------------------------------
CREATE OR REPLACE FUNCTION bio.registrar_avistamiento(
    p_obs_ref VARCHAR, p_researcher_id BIGINT, p_species_id BIGINT, p_site_id BIGINT,
    p_classification SMALLINT, p_lat DOUBLE PRECISION, p_lon DOUBLE PRECISION, p_field_notes TEXT
) RETURNS VOID AS $$
DECLARE v_accred SMALLINT;
BEGIN
  SELECT accreditation_level INTO v_accred FROM bio.researchers WHERE id = p_researcher_id;
  IF NOT FOUND THEN RAISE EXCEPTION 'Researcher % not found', p_researcher_id USING ERRCODE='22023'; END IF;
  IF p_classification > v_accred THEN RAISE EXCEPTION 'No permission classification % > accreditation %', p_classification, v_accred USING ERRCODE='42501'; END IF;
  INSERT INTO bio.sightings (obs_ref, researcher_id, species_id, site_id, classification, exact_latitude, exact_longitude, field_notes, recorded_at)
  VALUES (p_obs_ref, p_researcher_id, p_species_id, p_site_id, p_classification, p_lat, p_lon, p_field_notes, now());
END; $$ LANGUAGE plpgsql SECURITY DEFINER;

CREATE OR REPLACE FUNCTION bio.listar_investigadores()
RETURNS TABLE (id BIGINT, name VARCHAR, email VARCHAR, job_position VARCHAR, accreditation_level SMALLINT) AS $$
BEGIN RETURN QUERY SELECT id, name, email, job_position, accreditation_level FROM bio.researchers ORDER BY name; END; $$ LANGUAGE plpgsql SECURITY DEFINER;

CREATE OR REPLACE FUNCTION bio.editar_o_anular_avistamiento(p_sighting_id BIGINT, p_new_class SMALLINT, p_new_notes TEXT, p_actor_id BIGINT)
RETURNS TABLE (id BIGINT, obs_ref VARCHAR, researcher_id BIGINT, species_id BIGINT, site_id BIGINT, classification SMALLINT, is_voided BOOLEAN, mensaje VARCHAR) AS $$
DECLARE v_researcher BIGINT; v_class SMALLINT; v_accred SMALLINT;
BEGIN
  SELECT researcher_id, classification INTO v_researcher, v_class FROM bio.sightings WHERE id=p_sighting_id;
  IF NOT FOUND THEN RETURN QUERY SELECT p_sighting_id, NULL::VARCHAR, NULL::BIGINT,NULL::BIGINT,NULL::BIGINT,NULL::SMALLINT,NULL::BOOLEAN,'ERROR: not found'; RETURN; END IF;
  SELECT accreditation_level INTO v_accred FROM bio.researchers WHERE id=p_actor_id;
  IF (v_class > v_accred) AND (v_researcher != p_actor_id) THEN RETURN QUERY SELECT p_sighting_id,NULL::VARCHAR,NULL::BIGINT,NULL::BIGINT,NULL::BIGINT,NULL::SMALLINT,NULL::BOOLEAN,'NO_PERMISO'; RETURN; END IF;
  IF p_new_class IS NULL THEN
    UPDATE bio.sightings SET is_voided=TRUE, voided_at=now(), edited_at=now() WHERE id=p_sighting_id;
  ELSE
    IF p_new_class > v_accred AND v_researcher != p_actor_id THEN RETURN QUERY SELECT p_sighting_id,NULL::VARCHAR,NULL::BIGINT,NULL::BIGINT,NULL::BIGINT,NULL::SMALLINT,NULL::BOOLEAN,'NO_PERMISO'; RETURN; END IF;
    UPDATE bio.sightings SET classification=p_new_class, field_notes=COALESCE(p_new_notes, field_notes), edited_at=now() WHERE id=p_sighting_id;
  END IF;
  RETURN QUERY SELECT id, obs_ref, researcher_id, species_id, site_id, classification, is_voided, 'EXITO' FROM bio.sightings WHERE id=p_sighting_id;
END; $$ LANGUAGE plpgsql SECURITY DEFINER;

-- Trigger embedding — pgvector 0.8.6 placeholder; prod: replace with gemini text-embedding-004
CREATE OR REPLACE FUNCTION bio.upd_sighting_embedding() RETURNS TRIGGER AS $$
BEGIN 
  IF NEW.embedding IS NULL THEN
    NEW.embedding := array_fill(0.01, ARRAY[1536])::vector;
  END IF;
  RETURN NEW; 
END; $$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS trg_sighting_embedding_insert ON bio.sightings;
CREATE TRIGGER trg_sighting_embedding_insert BEFORE INSERT ON bio.sightings FOR EACH ROW EXECUTE FUNCTION bio.upd_sighting_embedding();
DROP TRIGGER IF EXISTS trg_sighting_embedding_update ON bio.sightings;
CREATE TRIGGER trg_sighting_embedding_update BEFORE UPDATE ON bio.sightings FOR EACH ROW EXECUTE FUNCTION bio.upd_sighting_embedding();
CREATE OR REPLACE FUNCTION bio.upd_avistamiento_embedding() RETURNS TRIGGER AS $$ 
BEGIN 
  IF NEW.embedding IS NULL THEN
    NEW.embedding := array_fill(0.01, ARRAY[1536])::vector;
  END IF;
  RETURN NEW; 
END; $$ LANGUAGE plpgsql;

-- RLS
DO $$ BEGIN CREATE ROLE app_user WITH NOINHERIT NOBYPASSRLS; EXCEPTION WHEN DUPLICATE_OBJECT THEN NULL; END $$;
ALTER ROLE app_user WITH NOINHERIT NOBYPASSRLS;
GRANT USAGE ON SCHEMA bio TO app_user;
GRANT SELECT, INSERT, UPDATE ON bio.researchers, bio.species, bio.sites, bio.sightings TO app_user;
ALTER TABLE bio.sightings ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS pol_sighting_access ON bio.sightings;
CREATE POLICY pol_sighting_access ON bio.sightings USING ((SELECT accreditation_level FROM bio.researchers WHERE id = current_setting('app.current_user_id', true)::bigint) >= classification OR researcher_id = current_setting('app.current_user_id', true)::bigint);
DROP POLICY IF EXISTS pol_sighting_insert ON bio.sightings;
CREATE POLICY pol_sighting_insert ON bio.sightings FOR INSERT WITH CHECK (researcher_id = current_setting('app.current_user_id', true)::bigint);
DROP POLICY IF EXISTS pol_sighting_update ON bio.sightings;
CREATE POLICY pol_sighting_update ON bio.sightings FOR UPDATE USING ((SELECT accreditation_level FROM bio.researchers WHERE id = current_setting('app.current_user_id', true)::bigint) >= classification OR researcher_id = current_setting('app.current_user_id', true)::bigint);

-- View for RLS
CREATE OR REPLACE VIEW bio.sightings_visor AS
SELECT s.id, s.obs_ref, s.researcher_id, sp.scientific_name, sp.common_name, st.name AS site_name, st.region AS site_region, s.classification, s.exact_latitude, s.exact_longitude, s.field_notes, s.recorded_at, s.is_voided, s.edited_at
FROM bio.sightings s JOIN bio.species sp ON s.species_id=sp.id JOIN bio.sites st ON s.site_id=st.id
WHERE ((SELECT accreditation_level FROM bio.researchers WHERE id = current_setting('app.current_user_id', true)::bigint) >= s.classification OR s.researcher_id = current_setting('app.current_user_id', true)::bigint);
CREATE OR REPLACE VIEW bio.avistamientos_visor AS SELECT id, obs_ref, researcher_id AS investigador_id, scientific_name AS nombre_cientifico, common_name AS nombre_comun, site_name AS sitio_nombre, site_region AS sitio_region, classification AS clasificacion, exact_latitude AS latitud_exacta, exact_longitude AS longitud_exacta, field_notes AS notas_campo, recorded_at AS registrado_en, is_voided AS anulado, edited_at AS editado_en FROM bio.sightings_visor;

-- Permisos para vistas consultadas por app_user (security_invector mantiene RLS del usuario consultor)
ALTER VIEW bio.avistamientos SET (security_invoker = true);
ALTER VIEW bio.avistamientos_visor SET (security_invoker = true);
ALTER VIEW bio.sightings_visor SET (security_invoker = true);
ALTER VIEW bio.especies SET (security_invoker = true);
ALTER VIEW bio.sitios SET (security_invoker = true);
GRANT SELECT ON bio.avistamientos, bio.avistamientos_visor, bio.sightings_visor, bio.especies, bio.sitios TO app_user;

-- Auth tables (Block 6)
CREATE TABLE IF NOT EXISTS bio.refresh_tokens (
  id BIGSERIAL PRIMARY KEY,
  researcher_id BIGINT NOT NULL REFERENCES bio.researchers(id) ON DELETE CASCADE,
  token_hash TEXT NOT NULL UNIQUE,
  expires_at TIMESTAMPTZ NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  revoked_at TIMESTAMPTZ,
  replaced_by_hash TEXT,
  CHECK (expires_at > created_at)
);
CREATE INDEX IF NOT EXISTS idx_refresh_researcher ON bio.refresh_tokens(researcher_id);
CREATE INDEX IF NOT EXISTS idx_refresh_expires ON bio.refresh_tokens(expires_at) WHERE revoked_at IS NULL;
-- View compat
CREATE OR REPLACE VIEW bio.bio_refresh_tokens AS SELECT id, researcher_id AS investigador_id, token_hash, expires_at, created_at, revoked_at, replaced_by_hash FROM bio.refresh_tokens;
