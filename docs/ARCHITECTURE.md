# ARCHITECTURE.md — Plataforma Bioma

## Objetivo
Sistema Full-Stack (DB + backend + frontend + copiloto RAG) para Fundación Yarumo. Lógica crítica vive en PostgreSQL; IA respeta acreditación.

## Flujo del proyecto (ruta sugerida)

```
1. Modela primero ──► 2. Base de datos blindada ──► 3. Backend delgado ──► 4. Auth y actor ──► 5. Copiloto ──► 6. Frontend ──► 7. Cierre
   ANÁLISIS/MER/DDL    RLS + funciones + trigger     Clean Arch + keyset    JWT + withRls        pgvector+RAG     3 zonas+i18n      Docker+docs
```

Estado actual: bloques 1-7 completados (compilan). Bloque 8 pendiente (Copiloto RAG).

## Diagrama de capas (Clean Architecture)

```
┌─────────────────────────────────────────────────┐
│ interface/          Express routes, controllers  │  ← depende de application
│  ├─ controllers.ts  login/refresh/perfil, CRUD  │
│  └─ index.ts        app + helmet/cors/cookie    │
├─────────────────────────────────────────────────┤
│ application/        Casos de uso delgados       │  ← depende de domain
│  └─ use-cases.ts    validar → infra → mapear    │
├─────────────────────────────────────────────────┤
│ infrastructure/     DB, repos, servicios externos│  ← depende de domain
│  ├─ database.ts     pg.Pool + withRls           │
│  ├─ database.raw.ts listar/registrar/editar     │
│  └─ auth.repository store/rotate refresh tokens │
├─────────────────────────────────────────────────┤
│ domain/             Entidades, errores, auth     │  ← sin dependencias
│  ├─ index.ts        Avistamiento, AppError      │
│  └─ auth.ts         JWT, bcrypt, payloads       │
└─────────────────────────────────────────────────┘
         ▲
         │ dominio no importa pg ni Express (SOLID Dip)
```

**Dependencias:** `interface → application → domain ← infrastructure`. Inversión lograda: `infrastructure` importa `domain` para tipos, no al revés.

## Modelo de datos (3FN)

```
bio_investigadores 1──N bio_avistamientos N──1 bio_especies
                         N──1 bio_sitios
                  1──N bio_refresh_tokens (auth)

bio_avistamientos: id BIGSERIAL PK, obs_ref UNIQUE, investigador_id FK RESTRICT,
  especie_id FK RESTRICT, sitio_id FK RESTRICT,
  clasificacion CHECK 1-3, lat/lon CHECK rangos, notas_campo TEXT, embedding TEXT (vector(1536) cuando pgvector),
  registrado_en timestamptz, anulado BOOL, fecha_anulacion
Índice parcial: (investigador_id, especie_id, sitio_id, DATE(registrado_en)) WHERE NOT anulado
```
Ver `MER.sql` y `ddl_bioma.sql:77-95`.

## Seguridad por nivel de acreditación

```
Regla:  investigador puede ver avistamiento SI  clasificacion <= acreditacion  OR  autor = investigador
Niveles: 1=público, 2=restringido, 3=confidencial
```

**Implementación:**
- Rol `app_user NOINHERIT NOBYPASSRLS` + `ENABLE ROW LEVEL SECURITY` `ddl_bioma.sql:77-95` / `sql/002_auth.sql`.
- Actor por transacción: `backend/src/infrastructure/database.ts:15` `SELECT set_config('app.current_user_id', $1, true)` dentro de `withRls()`.
- Políticas:
  ```sql
  USING ((SELECT nivel_acreditacion FROM bio.investigadores WHERE id = current_setting(...)) >= clasificacion
         OR investigador_id = current_setting(...)::bigint)
  ```
- Vista `bio.avistamientos_visor` encapsula condición para RAG y backend.
- Anulación lógica: `anulado=TRUE` `backend/src/infrastructure/database.raw.ts:128`, nunca `DELETE`.

**Validación psql:**
```sql
SET app.current_user_id = 1; SELECT * FROM bio.avistamientos_visor; -- ve solo propios + clasificacion 1
SET app.current_user_id = 3; SELECT * FROM bio.avistamientos_visor WHERE clasificacion=3; -- coordinadora ve todo
```

## Flujo de request autenticado

```
Cliente --POST /api/auth/login {email,password}--> backend/src/interface/controllers.ts:6
  → domain/auth.ts:28 login() → bcrypt.compare → pg findInvestigadorByEmail → generateAccessToken(15m) + generateRefreshToken(7d)
  → hashRefreshToken(sha256) → storeRefreshToken → Set-Cookie refresh_token HttpOnly → {accessToken, user}

Cliente --GET /api/avistamientos + Header: Authorization: Bearer <access>--> backend/src/domain/auth.ts:55 authenticateJWT
  → jwt.verify(ACCESS_SECRET) → req.userId/acreditacion
  → interface/controllers.ts:27 listarAvistamientos → infrastructure/database.raw.ts:24 listar_avistamientos(actorId)
  → withRls(actorId, client => client.query("SELECT ... FROM bio.avistamientos ...")) → RLS filtra
  → SELECT * FROM bio.avistamientos_visor (aplica política)
  → 200 {data, meta:{pagina, limite, tiene_siguiente}, correlationId}

Cliente --POST /api/auth/refresh + Cookie: refresh_token--> domain/auth.ts:45 refreshTokens()
  → verifyRefreshToken → findRefreshToken → check revoked/expires → revoke old → store new → new pair + Set-Cookie

Cliente --PUT /api/avistamientos/:id {nuevo_clasificacion}--> controllers.ts:72 editar → infrastructure/database.raw.ts:128 editar_o_anular
  → withRls(actorId) → SELECT bio.editar_o_anular_avistamiento(id, nuevaClas, notas, actorId) → valida permisos en BD → 200 o 403
```

**Nunca del body:** `registrar` `interface/controllers.ts:65` usa `(req as any).userId` como `investigador_id`, ignora `req.body.investigador_id`.

## Paginación y correlación

- **Keyset:** `WHERE id < $marker ORDER BY registrado_en DESC LIMIT $n+1` `infrastructure/database.raw.ts:98-104` — evita `OFFSET` en tablas grandes.
- **Correlation:** Middleware `req.correlationId = x-correlation-id || randomUUID()` `interface/index.ts:14`, propagado en `meta` y logs.

## Vectorial y RAG (bloque 4)

```
bio.avistamientos.notas_campo ──trigger──► bio.avistamientos.embedding (TEXT md5 placeholder)
                                    (cuando pgvector: vector(1536) + IVFFlat)
Copiloto query: query_embedding = modelo.notas(pregunta) → SELECT ... WHERE (clasificacion<=acreditacion OR autor) AND anulado=FALSE ORDER BY embedding <=> query_embedding DESC LIMIT 10
```
Trigger `BEFORE INSERT OR UPDATE` `ddl_bioma.sql:258` garantiza consistencia.

## Tecnologías

| Capa | Stack |
|------|-------|
| BD | PostgreSQL 16 + pgvector (placeholder TEXT) `sql/002_auth.sql`, `ddl_bioma.sql` |
| Backend | Node 22, Express 4, pg 8, bcryptjs, jsonwebtoken, helmet, cors, cookie-parser `package.json:12-16` |
| Build | TypeScript 5, tsc `tsconfig.json:2-8` `rootDir: ./backend/src` `outDir: ./backend/dist` |
| Auth | JWT access 15m + refresh 7d rotado sha256 `domain/auth.ts:28-52` |
| Frontend | Vite React 18, 3 zonas grid, lazy keyset, i18n es/en `frontend/src/i18n/*`, ofuscación `frontend/src/utils/security.ts:2` |
| Deploy | Pendiente (`docker compose up db+backend+frontend`, migraciones `sql/`) |

## Patrones

- **Repository implícito:** `infrastructure` objeto `database.raw.ts:24` aísla `pg`. Justificado: requisito “evaluar patrón, justificarlo” — permite mock para QA sin tocar dominio.
- **Thin use-cases:** `application/use-cases.ts:5` solo valida y delega; lógica crítica en BD.
- **SOLID:** SRP por use-case, DIP dominio sin pg/Express.

## Estructura de archivos

```
examen/
├── seed.json, proyecto-integrador-bioma.md
├── ANÁLISIS_NORMALIZACIÓN.md, MER.sql, ddl_bioma.sql, MER_Proyecto_Bioma_actualizado.pdf
├── sql/002_auth.sql
├── backend/src/{domain,application,infrastructure,interface}/ + index.ts → backend/dist/
├── frontend/src/{components,hooks,utils,i18n}/ + App.tsx → frontend/dist/
├── package.json, tsconfig.json, frontend/package.json, frontend/vite.config.ts
├── DECISIONS.md, ARCHITECTURE.md
└── .env.example (pendiente)
```

## Frontend (bloque 7) — implementado

- **Layout:** `frontend/src/App.tsx:14` grid 3 zonas `repeat(auto-fit, minmax(280px,1fr))` → mapa/lista + copiloto + perfil
- **Form:** `AvistamientoForm.tsx:4` estados `pendiente/enviado/fallido`
- **Lazy:** `useKeysetHistory.ts:6` marker + scroll preservado, estados `carga/vacio/error` `HistoryList.tsx:10`
- **i18n:** `frontend/src/i18n/es.json|en.json` sin strings hardcodeados, `t()` helper
- **Seguridad UI:** `utils/security.ts:2` `displayCoords` ofusca `toFixed(1)±` si `clasificacion>acreditacion && no autor`
- **Copilot/Perfil:** `CopilotPanel.tsx:12` `Profile.tsx:4`

## Pendiente

- Copiloto RAG: OpenAI SDK intercambiable, system prompt versionado `proyecto-integrador-bioma.md:93`, citas `[obs-...]`, negativas transparentes
- QA: 2 pruebas con `withRls` contra Postgres real
- Docker Compose + README
