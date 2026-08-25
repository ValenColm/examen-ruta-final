# Entity-Relationship Model (ERM) — Bioma Project

## Entities and Attributes

### 1. bio_researchers
- `id` BIGSERIAL PK (surrogate: avoids dependency on changing names)
- `name` VARCHAR(100) NOT NULL
- `email` VARCHAR(150) NOT NULL UNIQUE
- `job_position` VARCHAR(100) NOT NULL
- `accreditation_level` SMALLINT NOT NULL CHECK (accreditation_level IN (1,2,3)) -- 1=public, 2=restricted, 3=confidential
- `password_hash` TEXT
- `created_at` TIMESTAMPTZ NOT NULL DEFAULT now()
- `updated_at` TIMESTAMPTZ NOT NULL DEFAULT now()

### 2. bio_species
- `id` BIGSERIAL PK (surrogate)
- `common_name` VARCHAR(100) NOT NULL
- `scientific_name` VARCHAR(150) NOT NULL UNIQUE
- `iucn_category` VARCHAR(10) NOT NULL CHECK (iucn_category IN ('EN','VU','NT','LC','CR','EX','EW'))
- `created_at` TIMESTAMPTZ NOT NULL DEFAULT now()

### 3. bio_sites
- `id` BIGSERIAL PK (surrogate)
- `name` VARCHAR(150) NOT NULL
- `region` VARCHAR(100) NOT NULL
- `approx_location` TEXT
- `created_at` TIMESTAMPTZ NOT NULL DEFAULT now()

### 4. bio_sightings
- `id` BIGSERIAL PK (surrogate)
- `obs_ref` VARCHAR(20) NOT NULL UNIQUE
- `researcher_id` BIGINT NOT NULL FK → bio_researchers(id) ON DELETE RESTRICT
- `species_id` BIGINT NOT NULL FK → bio_species(id) ON DELETE RESTRICT
- `site_id` BIGINT NOT NULL FK → bio_sites(id) ON DELETE RESTRICT
- `classification` SMALLINT NOT NULL CHECK (classification IN (1,2,3))
- `exact_latitude` DOUBLE PRECISION NOT NULL
- `exact_longitude` DOUBLE PRECISION NOT NULL
- `field_notes` TEXT
- `recorded_at` TIMESTAMPTZ NOT NULL DEFAULT now()
- `edited_at` TIMESTAMPTZ
- `is_voided` BOOLEAN NOT NULL DEFAULT FALSE
- `voided_at` TIMESTAMPTZ
- `embedding` TEXT

## Relationships and Cardinalities

### Researcher → Sighting (1:N)
- One researcher can have many sightings
- One sighting belongs to one researcher
- **FK justification**: `ON DELETE RESTRICT` — do not delete researchers with sightings; void logically

### Species → Sighting (1:N)
- One species can have many sightings
- One sighting records one species
- **Partial UNIQUE** `(researcher_id, species_id, site_id, DATE(recorded_at)) WHERE is_voided=FALSE` — researcher should not register same species at same site same day twice while active

### Site → Sighting (1:N)
- One site can have many sightings
- One sighting belongs to one site

## Indexes and Constraints

### Partial unique index
```sql
CREATE UNIQUE INDEX idx_sighting_unique_day
ON bio_sightings (researcher_id, species_id, site_id, ((recorded_at AT TIME ZONE 'UTC')::date))
WHERE is_voided = FALSE;
```

### Query indexes
```sql
CREATE INDEX idx_sighting_researcher ON bio_sightings(researcher_id);
CREATE INDEX idx_sighting_species ON bio_sightings(species_id);
CREATE INDEX idx_sighting_site ON bio_sightings(site_id);
CREATE INDEX idx_sighting_classification ON bio_sightings(classification);
CREATE INDEX idx_sighting_recorded ON bio_sightings(recorded_at DESC);
```

## Visual Summary

```
bio_researchers (1) --- (N) bio_sightings  FK researcher_id
bio_species (1) --- (N) bio_sightings      FK species_id
bio_sites (1) --- (N) bio_sightings        FK site_id

bio_sightings attrs:
- obs_ref UNIQUE
- classification CHECK (1-3)
- exact_latitude/longitude NOT NULL
- is_voided BOOLEAN default FALSE
- RLS: classification <= accreditation_level OR author = app.current_user_id
```

## Design Decisions

1. **Surrogate BIGSERIAL**: Over natural keys (obs_ref + researcher + species + site) because names change, facilites joins.
2. **CHECK accreditation/classification**: Only 1,2,3 valid.
3. **approx_location TEXT**: Site approx coords; exact coords in bio_sightings with RLS.
4. **ON DELETE RESTRICT**: No cascade; void logically.
5. **Partial UNIQUE WHERE is_voided=FALSE**: Allows re-register after void.
6. **All dates timestamptz UTC**: Requirement.

## Compatibility Views (ES → EN)

```sql
CREATE VIEW bio.investigadores AS SELECT id, name AS nombre, job_position AS cargo ... FROM bio.researchers;
CREATE VIEW bio.especies AS SELECT id, common_name AS nombre_comun ... FROM bio.species;
CREATE VIEW bio.sitios AS SELECT id, name AS nombre ... FROM bio.sites;
CREATE VIEW bio.avistamientos AS SELECT id, researcher_id AS investigador_id ... FROM bio.sightings;
```
Views keep traceability to seed.json Spanish fields while DDL is English.
