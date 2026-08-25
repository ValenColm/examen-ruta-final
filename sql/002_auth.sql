-- 002_auth.sql — Bloque 6: Autenticación y autorización (bilingüe ES/EN)
-- Hash seguro + JWT access (15m) + refresh con rotación
-- Compatible con DDL inglés (bio.researchers / bio.refresh_tokens) y vista español (bio.investigadores / bio.bio_refresh_tokens)

ALTER TABLE bio.researchers ADD COLUMN IF NOT EXISTS password_hash TEXT;
ALTER TABLE bio.investigadores ADD COLUMN IF NOT EXISTS password_hash TEXT;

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
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_expires ON bio.refresh_tokens(expires_at) WHERE revoked_at IS NULL;

CREATE TABLE IF NOT EXISTS bio.bio_refresh_tokens (
  id BIGSERIAL PRIMARY KEY,
  investigador_id BIGINT NOT NULL REFERENCES bio.investigadores(id) ON DELETE CASCADE,
  token_hash TEXT NOT NULL UNIQUE,
  expires_at TIMESTAMPTZ NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  revoked_at TIMESTAMPTZ,
  replaced_by_hash TEXT,
  CHECK (expires_at > created_at)
);
CREATE INDEX IF NOT EXISTS idx_refresh_investigador ON bio.bio_refresh_tokens(investigador_id);
CREATE INDEX IF NOT EXISTS idx_refresh_expires ON bio.bio_refresh_tokens(expires_at) WHERE revoked_at IS NULL;
