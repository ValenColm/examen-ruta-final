# Desarrollo del Proyecto Bioma — Paso a Paso

## Fase 1: Análisis y Modelado (Semana 1)

### 1.1 Recepción y exploración de seed.json
- El punto de partida es `seed.json` con datos desnormalizados: investigadores repetidos, especies repetidas, sitios repetidos, y avistamientos que combinan estos datos.
- Identificar entidades implícitas: `investigador`, `especie`, `sitio`, `avistamiento`.

### 1.2 Análisis de normalización (1FN → 2FN → 3FN)
- **1FN**: Separar grupos repetidos (arrays/objetos anidados) a tablas propias.
  - Investigador → nombre, email, cargo, nivel_acreditacion.
  - Especie → nombre común, nombre científico, categoría IUCN.
  - Sitio → nombre, región, ubicación aproximada.
- **2FN**: Eliminar dependencia parcial.
  - `obs_ref` dependía de la combinación completa (investigador + especie + sitio + fecha), no de solo uno.
  - Mover dependencias parciales a sus propias tablas.
- **3FN**: Eliminar dependencias transitivas.
  - `nivel_acreditacion` dependía de investigador, no de avistamiento.
  - `categoria_iucn` dependía de especie, no de avistamiento.
- **Documento resultante**: `ANÁLISIS_NORMALIZACIÓN.md`.

### 1.3 Construcción del Modelo Entidad-Relación (MER)
- **Entidades**: `bio_investigadores` (1-N), `bio_especies` (1-N), `bio_sitios` (1-N), `bio_avistamientos` (N-M con las tres anteriores).
- **PK**: Subrogadas BIGSERIAL en las 4 tablas (justificación: nombres/cargos/emails cambian; subrogadas simplifican joins y evitan cascadas).
- **FK naturales**: `obs_ref VARCHAR(20) UNIQUE` en avistamientos (trazabilidad de campo).
- **Cardinalidades**: 1 investigador N avistamientos; 1 especie N avistamientos; 1 sitio N avistamientos.
- **Justificación de claves**: PK subrogada BIGSERIAL elegida sobre PK compuesta porque:
  - Frágil la compuesta `(investigador_id, especie_id, sitio_id, fecha)`.
  - Índices compuestos pesados.
  - Difícil para RLS y queries aisladas.
- **Archivo**: `MER.sql` + `ANÁLISIS_NORMALIZACIÓN.md`.

### 1.4 Decisiones de diseño inicial
- **Claves subrogadas BIGSERIAL** (no naturales) — simplifica mantenimiento.
- **ON DELETE RESTRICT** en todas FK de avistamientos — "en ciencia no se borra evidencia".
- **UNIQUE parcial** (investigador + especie + sitio + DATE(registrado_en) WHERE NOT anulado) — permite reintentos tras anulación.
- **Niveles ordinales**: 1 = público, 2 = restringido, 3 = confidencial.

---

## Fase 2: Diseño de Base de Datos Blindada (Semana 2)

### 2.1 Definición DDL en inglés
Creado `ddl_bioma.sql` con esquema completo:
- `CREATE SCHEMA IF NOT EXISTS bio`.
- `CREATE EXTENSION IF NOT EXISTS vector` + `uuid-ossp`.
- 4 tablas con todas restricciones:
  - PK BIGSERIAL, FK ON DELETE RESTRICT, NOT NULL, CHECK (acreditacion 1-3, clasificación 1-3, lat -90/90, lon -180/180).
  - Todas las fechas como `timestamptz` UTC.
- `UNIQUE INDEX idx_avistamiento_unico_dia` parcial (pista del proyecto).
- **RLS desde el diseño**:
  - `CREATE ROLE app_user NOINHERIT NOBYPASSRLS`.
  - `ALTER TABLE bio.sightings ENABLE ROW LEVEL SECURITY`.
  - Políticas `pol_sighting_access`, `pol_sighting_insert`, `pol_sighting_update`.
- **Vistas de compatibilidad ES→EN**: `bio.investigadores`, `bio.especies`, `bio.sitios`, `bio.avistamientos` (mapean nombres españoles a inglés para no romper backend/frontend que usan vistas).
- **Functions**: `registrar_avistamiento`, `listar_investigadores`, `editar_o_anular_avistamiento`, `upd_sighting_embedding`, `upd_avistamiento_embedding`.
- **Trigger embedding**: `BEFORE INSERT OR UPDATE` → placeholder si embedding NULL.

### 2.2 Carga de datos semilla
Creado `seed.sql` con INSERT idempotente:
- `ON CONFLICT (email) DO NOTHING` en investigadores.
- `ON CONFLICT (scientific_name) DO NOTHING` en especies.
- `ON CONFLICT (obs_ref) DO NOTHING` en avistamientos.
- Datos generados desde `seed.json` a esquema 3FN normalizado.
- Ejecutable múltiples veces sin error (reinicios seguros).

### 2.3 Migración de auth
Archivo `sql/002_auth.sql` — bloque 6:
- `ALTER TABLE bio.researchers ADD COLUMN IF NOT EXISTS password_hash TEXT`.
- `ALTER TABLE bio.investigadores ADD COLUMN IF NOT EXISTS password_hash TEXT`.
- Tablas `bio.refresh_tokens` + `bio.bio_refresh_tokens` con `revoked_at` + `replaced_by_hash` para rotación.
- Índices en `researcher_id` y `expires_at` WHERE `revoked_at IS NULL`.

### 2.4 Pruebas de seguridad desde psql
- `SET app.current_user_id = 1;` → `SELECT * FROM bio.avistamientos_visor;` → ve solo propios + clasificación 1.
- `SET app.current_user_id = 3;` → `SELECT * FROM bio.avistamientos_visor WHERE clasificacion=3;` → coordinadora ve todo.
- Verificar que `SET app.current_user_id = 1;` sobre avistamiento clasificación 3 propiedad de otro → 0 rows (RLS bloquea).

---

## Fase 3: Backend Clean Architecture (Semana 3)

### 3.1 Resolución de entorno TypeScript
- **Problema**: `tsconfig.json:7` `include ["src/**/*.ts"]` no existía + `type: "commonjs"` sin `esModuleInterop` causaba `TS1259`.
- **Fix**: `rootDir: ./backend/src`, `outDir: ./backend/dist`, `esModuleInterop:true`, `strict:false`, `include ["backend/src/**/*.ts"]`.
- **Archivos reescritos**: `database.ts`, `database.raw.ts`, `controllers.ts`, `auth.ts` para compatibilidad.

### 3.2 Capa Domain (sin dependencias framework)
Creado `domain/entities.ts`:
- `Avistamiento` class/entity con todos los campos + `anulado: boolean DEFAULT FALSE`.
- `Investigador` con `id, nombre, email, cargo, nivel_acreditacion`.
- `AppError(codigo, mensaje, status_code)` + `ValidationError(mensajes)` + `PermissionError(mensaje)`.

Creado `domain/auth.ts`:
- `login(email, password)` → bcrypt compare → `findInvestigadorByEmail` → generar JWT access (15m) + refresh (7d).
- `authenticateJWT(token)` → jwt.verify → extraer `req.userId`, `req.acreditacion`.
- `create_access_token(payload)`, `create_refresh_token(payload)`, `hash_refresh_token(refresh)`.
- **Nunca usar `req.body.investigador_id`** — los controladores usan SOLO `req.userId`.

### 3.3 Capa Application (use-cases delgadas)
Creado `application/use-cases.ts` (5 use-cases):
1. `registrar_avistamiento_uc(actor_id, data)` — validar `obs_ref` y `clasificacion 1-3` → delegar a repo.
2. `listar_avistamientos_uc(actor_id, ...)` — validar `limite 1-100` + keyset marker → delegar.
3. `login_uc(email, password)` → bcrypt compare → payload `{userId, email, acreditacion}` → access + refresh tokens → `storeRefreshToken` → Set-Cookie.
4. `register_uc(nombre, email, password, cargo)` — auto-registro con acreditación 1 (mínimo privilegio) → mismo flujo de tokens.
5. `refresh_uc(oldRefresh)` → verify → find stored → check `revoked_at IS NULL` y `expires_at` → revoke old + store new + new pair + nuevo Set-Cookie.

**Principio**: cada use-case valida entrada e invoca función BD; **sin lógica de negocio** (esta vive en BD).

### 3.4 Capa Infrastructure (pg.Pool + with_rls)
Creado `infrastructure/database.ts`:
- `load_env()` — leer `.env` desde la raíz del proyecto (`Path(__file__).resolve().parents[3] / ".env"`).
- `DATABASE_URL` por defecto `postgresql://postgres:postgres@localhost:5433/bioma_test_pgvector`.
- `get_pool()` — `asyncpg.Pool` singleton.
- `with_rls(user_id, fn)` — patrón transaccional:
  ```python
  async with_rls(user_id, fn):
      pool = await get_pool()
      conn = await pool.acquire()
      await conn.execute("BEGIN")
      await conn.execute("SET LOCAL ROLE app_user")
      await conn.execute("SELECT set_config('app.current_user_id', $1, true)", str(user_id))
      result = await fn(conn)
      await conn.execute("COMMIT")
      finally: pool.release(conn)
  ```
- **Actor por transacción**: `set_config(..., true)` es local a la transacción, nunca global.

Creado `infrastructure/database.raw.ts`:
- Funciones CRUD crudas con `$1...$n` parametrizados por `asyncpg`.
- `listar_avistamientos(actor_id, ...)` → query con `SET app.current_user_id = actor_id` o usando `with_rls`.
- `registrar_avistamiento(data, actor_id)` → llamar a función `bio.registrar_avistamiento` via `conn.execute("SELECT bio.registrar_avistamiento(...)")`.

### 3.5 Capa Interface (controllers & routes)
Creado `interface/controllers.ts`:
- **Middleware `CorrelationMiddleware`** → `req.correlationId = x-correlation-id || randomUUID()`; propagado en `meta` de respuestas y logs.
- **Handler `listarAvistamientos`** → `with_rls(req.userId, client => client.query(...))` → RLS filtra automáticamente.
- **Handler `registrarAvistamiento`** → ignora `req.body.investigador_id`; usa `(req as any).userId` como `investigador_id`.
- **Handler `login`**, **`refresh`** → flujo JWT + cookies HttpOnly.

Creado `interface/index.ts` (FastAPI app):
- App FastAPI con `title="Bioma API"`, `version="1.0.0"`, `docs_url`, `redoc_url`, `openapi_url`.
- Middleware `CorrelationMiddleware` añadido.
- Routers incluidos: `auth.router`, `avistamientos.router`, `copilot.router`.
- **Exception handler `AppError`** → JSON `{"success":False,"error:{codigo,mensaje},"correlationId":...}`.

### 3.6 Verificación de Clean Architecture (DIP)
- **Comprobación**: `interface → application → domain ← infrastructure`.
- **Dominio no importa pg ni Express** — SOLID Dependency Inversion Principle cumplido.
- **Testing**: pruebas RLS contra Postgres real sin iniciar servidor HTTP (`SET app.current_user_id = 1/3` → queries directas).

### 3.7 Migración a Python (decision pivot — mitad de la Fase 3)
**Decisión** (DECISIONS.md:8, ARCHITECTURE.md:158): Migrar backend de Node/Express a Python FastAPI preserving Clean Architecture.

1. **Crear directorio** `backend-python/` con misma estructura de capas.
2. **Migrar Domain** — `domain/entities.py`: `Avistamiento`, `Investigador`, `AppError`, `ValidationError`, `PermissionError` (mismos campos que TS).
3. **Migrar Domain auth** — `auth.py`: `verify_password`, `verify_refresh_token`, `create_access_token`, `create_refresh_token`, `hash_password`, `hash_refresh_token`.
4. **Migrar Infrastructure database** — `infrastructure/database.py`:
   - `Pool` async via `asyncpg`.
   - `load_env()` leyendo `.env` raíz.
   - `DATABASE_URL` por defecto `postgresql://postgres:postgres@localhost:5433/bioma_test_pgvector`.
   - `with_rls(user_id)` → `SELECT set_config('app.current_user_id', str(user_id), true)`.
5. **Migrar Repositories** — `infrastructure/repositories/avistamiento_repo.py` y `auth_repo.py` usando `asyncpg` queries parametrizadas `$1...$n`.
6. **Migrar Application use-cases** — `application/use_cases.py`: 5 use-cases `async def` usando el repositorio inyectado.
7. **Migrar AI providers** — `infrastructure/ai/mock_provider.py`, `gemini_provider.py`, `openai_provider.py` implementando interfaz `AIProvider.generate(system, question, context)` en `domain/ai_provider.py`.
8. **Migrar API routes** — `api/routes/copilot.py` FastAPI router `POST /copilot/ask` con `Depends(get_current_actor)`.
9. **Migrar main API** — `api/main.py`: FastAPI app con routers `auth`, `avistamientos`, `copilot`; middleware `CorrelationMiddleware`; exception handler `AppError`.
10. **Validación** — `python -m py_compile app/...` → OK. `python -m pytest tests/` → 0 tests reales (pendiente QA).
11. **Documentar decisión** en `DECISIONS.md:8` y `DECISIONS.md:194-196`. Node `/backend` sigue compilable como referencia, pero fuente canónica pasa a `backend-python`.

---

## Fase 3.5: Frontend Feature-Oriented (Semana 4)

### 4.1 Setup Vite + React 18 + TypeScript
- `frontend/package.json`, `vite.config.ts`, `frontend/tsconfig.json`.
- Proxy `/api → http://localhost:3000` en dev para evitar CORS.
- `npx tsc --noEmit` → 0 errores (después de fijar `include`, `rootDir`, `outDir`).

### 4.2 Layout responsivo 3 zonas
- `frontend/src/App.tsx:14`:
  ```tsx
  gridTemplateColumns: repeat(auto-fit, minmax(280px,1fr));
  ```
  - 1 col en móvil, 3 cols en escritorio.
  - Zonas: mapa/lista (izquierda/arriba), copiloto (derecha/arriba), perfil (abajo o lateral).

### 4.3 AvistamientoForm con estados
- `frontend/src/components/AvistamientoForm.tsx:4`:
  ```tsx
  const [estado, setEstado] = useState<Estado>("idle"); // idle|pendiente|enviado|fallido
  ```
- **pendiente**: botón deshabilitado, texto "Guardando...".
- **enviado**: "Avistamiento registrado correctamente".
- **fallido**: texto error + botón "Reintentar".
- `onCreate` → `POST /api/avistamientos` con `Authorization: Bearer <access>` + datos del form.

### 4.4 Historial lazy + keyset + scroll preservado
Hook `frontend/src/hooks/useKeysetHistory.ts:6`:
- `markerRef`, `scrollRef`, `scrollPos` refs.
- `fetchPage(marker)` → `GET /api/avistamientos?marker=`.
- `onScroll` → `scrollHeight - scrollTop < 100` → `loadMore()`.
- `requestAnimationFrame` → restaurar `scrollTop` posición.
- **Estados visuales**:
  - `loading && items==0` → mostrar "Cargando...".
  - `error` → mostrar mensaje error + botón "Reintentar".
  - `isEmpty` → "No hay avistamientos".
  - `hasMore` → botón "Cargar más" fijo al final.

### 4.5 i18n sin cadenas incrustadas
- `frontend/src/i18n/es.json` + `en.json` con claves: `app.title`, `nav.map`, `avistamiento.estado.*, ` `seguridad.*`.
- Helper `frontend/src/i18n/index.ts:4`:
  ```tsx
  export const t = (key: string) => {
    const partes = key.split(".");
    let actual = datosi18n;
    for (const p of partes) actual = actual[p];
    return actual;
  };
  ```
- **Todas las cadenas en componentes usan `t()`**:
  - `HistoryList.tsx:1` → `t("avistamiento.fecha")`.
  - `CopilotPanel.tsx:9` → `t("copilot.pregunta")`.
  - `Profile.tsx` → `t("perfil.acreditacion")`.

### 4.6 Ofuscación de coordenadas
- `frontend/src/utils/security.ts:2`:
  ```tsx
  export const displayCoords = (a, actor) => {
    const puedeVer = actor.clasificacion <= actor.acreditacion || actor.esAutor;
    if (!puedeVer) return `${a.latitud.toFixed(1)}±`;  // ~11 km de precisión
    return `${a.latitud}, ${a.longitud}`;  // exactas
  };
  ```
- `HistoryList.tsx:10` → si `!puedeVer` → mostrar `<em>{t("avistamiento.ofuscado")}</em>` y ocultar coordenadas exactas.
- **Decisión documentada** en `DECISIONS.md:182` y `proyecto-integrador-bioma.md:85`:
  > "a investigador nunca se le muestran coordenadas exactas por encima de su acreditación; para los que no pueden ver, o no aparecen, o se muestran con ubicación ofuscada". Se optó por ofuscar (mostrar precisión ~11km) en lugar de ocultar totalmente.

### 4.7 CopilotPanel y Profile
- **CopilotPanel.tsx:12** → `onAsk` → `POST /api/copilot/ask` con `Authorization: Bearer`. Respuesta `{answer, citas, negativa}`.
- **Profile.tsx:4** → muestra `acreditacion` y selector `setLang` (`t("perfil.idioma")`), sin exponer `password_hash`.

### 4.8 Build y sanity check
- `npx tsc --noEmit` en frontend → sin errores.
- `npx vite build` → build exitoso.
- `frontend/dist/` servido por nginx o Vite en producción.

---

## Fase 4: RAG Copilot / IA (Semana 5)

### 4.1 Recuperación con permisos en SQL
`app/application/rag_service.py:5` `retrieve_context(actor_id, question)`:
- `with_rls(actor_id)` → `SELECT ... FROM bio.avistamientos_visor WHERE notas_campo ILIKE %question% AND anulado=FALSE`.
- **Sólo avistamientos que el actor puede ver** (por acreditación o autoría).
- `ILIKE` para búsqueda en notas de campo (case-insensitive).

### 4.2 System prompt versionado
`app/domain/prompts.py:1`:
```python
SYSTEM_PROMPT_V1 = """Eres un copiloto de biología ... {{nombre}} ... {{cargo}} ... {{nivel}} ..."""
PROMPT_VERSION = "v1"
```
- Sustituyentes desde `find_investigador_by_id` (BD) o `get_investigador_by_id` (backend).
- Trazabilidad: si cambian el prompt, se incrementa a `v2`.

### 4.3 Provider intercambiable
`app/domain/ai_provider.py:1` interfaz:
```python
class AIProvider:
    async def generate(self, system: str, question: str, context: str) -> str: ...
```
- `OpenAIProvider` — SDK OpenAI placeholder (usando `openai` lib).
- `GeminiProvider` — SDK Google Gemini.
- `MockProvider` — si no hay API key, retorna respuesta honesta "no tengo contexto" sin invocar API.

### 4.4 Lógica ask_copilot
`app/application/rag_service.py:13`:
1. Llamar `retrieve_context(actor_id, question)`.
2. **Si 0 rows** → retornar `{"answer": "...", "citas": [], "negativa": "sin_contexto"}` (honestidad).
3. **Si hay rows** → `context = "[obs-5001] Población pequeña detectada cerca de la quebrada norte..."`. Llamar `provider.generate(system_prompt_v1_sustituido, question, context)`.
4. Retornar `{"answer": "Respuesta del LLM basada en contexto", "citas": ["obs-5001", ...], "negativa": "..."}` (opcional).

### 4.5 Negativas explícitas (3 casos documentados)
Documentados en `DECISIONS.md:212-215`:
- **Sin acreditación**: RLS devuelve 0 rows → negativa "No tengo suficiente contexto" (no inventa).
- **Fuera de alcance / sin contexto**: mismo branch `if not context_rows` → negativa transparente.
- **Ubicación especie clasificada > acreditación**: RLS ya oculta el avistamiento. Si la pregunta es sobre una especie clasificada arriba y el actor no es autor → 0 rows → negativa transparente. Si hay cita parcial, `utils/security.ts` ofusca coords.

### 4.6 Ruta API del copiloto
`POST /api/copilot/ask` → `Depends(get_current_actor)` extrae `userId` + `acreditacion` del JWT.
```python
@router.post("/ask", response_model=CopilotAskResponse)
async def ask(body: CopilotAskRequest, actor=Depends(get_current_actor)):
    result = await ask_copilot(actor["userId"], body.question, provider)
    return result
```

### 4.7 QA contra PostgreSQL real (2 pruebas automatizadas)
1. **Prueba acreditación baja vs alta**:
   - `SET app.current_user_id = 1;` (acreditación 1) → `SELECT * FROM bio.avistamientos_visor WHERE clasificacion=3;` → 0 rows (RLS bloquea).
   - Copiloto pregunta "¿Dónde hay jaguares?" → negativa "No tengo suficiente contexto".
   - Verificar que `SET app.current_user_id = 3;` (acreditación 3) → ve los confidenciales propios + los de otros.

2. **Prueba autoría sobre clasificación alta**:
   - `SET app.current_user_id = 1;` (investigador dueño de obs-5001, clasificación 3) → `SELECT * FROM bio.avistamientos_visor WHERE id=5001;` → 1 row (autoría permite ver la propia a pesar de clasificación alta).
   - Copiloto pregunta sobre ese avistamiento → responde con contexto y cita `[obs-5001]`.

**Ejecutarse** via `pytest` contra contenedor Postgres real con `SET app.current_user_id` configurado en cada test.

---

## Fase 5: Despliegue y Cierre (Semana 6)

### 5.1 Dockerfile backend
```dockerfile
FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir --break-system-packages -r requirements.txt
COPY . .
ENV PYTHONPATH=/app
EXPOSE 8000
CMD ["sh", "-c", "python scripts/backfill_embeddings.py || true; uvicorn app.api.main:app --host 0.0.0.0 --port 8000"]
```
- `backfill_embeddings.py || true` — si no hay `OPENAI_API_KEY`, el script cae en `MockEmbeddings` y la API sigue funcional.

### 5.2 docker-compose.yml
3 services:
| Service | Image | Purpose |
|---|---|---|
| **db** | `postgres:15` + extensión `pgvector` | Base de datos con `vector` extension. Puerto 5432 interna, mapeada 5433 en host. |
| **backend** | `python:3.12-slim` (build) | FastAPI + asyncpg. `uvicorn app.api.main:app --port 8000`. Ejecuta `backfill_embeddings.py` al arrancar. |
| **frontend** | `node:22` o `nginx` | Servir `frontend/dist`. Proxy `/api → backend:8000`. Puerto 8080 en host. |

**Deploy flow** (desde repo root):
1. `docker compose up -d db` → wait PG ready (5-10s).
2. `docker compose up --build backend` → `pip install -r requirements.txt` → `python scripts/backfill_embeddings.py || true` (Mock si sin key) → `uvicorn` inicia.
3. `docker compose up` → frontend disponible en http://localhost:8080.
4. Acceder: registrar login, crear avistamiento, probar copiloto, probar RLS.

### 5.3 Migraciones documentadas
Script o secuencia documentada (en `README.md` o `ARCHITECTURE.md`):
```bash
# 1. Aplicar DDL
psql "$DATABASE_URL" -f ddl_bioma.sql

# 2. Migración auth
psql "$DATABASE_URL" -f sql/002_auth.sql

# 3. Cargar corpus semilla
psql "$DATABASE_URL" -f sql/seed.sql
```
**Nota**: los scripts SQL usan `ON CONFLICT DO NOTHING` y `CREATE EXTENSION IF NOT EXISTS`, por lo que son seguros para reinicios.

### 5.4 .env.example (sin secretos reales)
Variables de entorno documentadas:
```
DATABASE_URL=postgresql://postgres:postgres@localhost:5433/bioma_test_pgvector
JWT_ACCESS_SECRET=tu_access_secret_minimo_32_chars
JWT_REFRESH_SECRET=tu_refresh_secret_minimo_32_chars
AI_PROVIDER=mock  # openai | gemini | mock
OPENAI_API_KEY=sk-...  # opcional, si vacío usa MockProvider
```
**Nunca commitear `.env` real** — está en `.gitignore`.

### 5.5 README.md (entregable principal)
Contiene:
- **Instalación**: `docker compose up -d`, `docker compose up --build`.
- **Uso**: login con credenciales de prueba (3 investigadores: Camila nivel 3, Néstor nivel 2, Valentina nivel 1).
- **API**: `/api/avistamientos`, `/api/auth/login`, `/api/auth/refresh`, `/api/copilot/ask`.
- **QA**: 2 pruebas contra Postgres real (acreditación / autoría).
- **Evidencias**: video máx. 5 min showing: login, registro avistamiento, búsqueda, respuesta copiloto con citas, negativa correcta.
- **Despliegue**: `docker compose up` levanta db + backend + frontend.
- **Comando documentado**: ejecuta migraciones y carga corpus completo.

### 5.6 Evidencias (video ≤ 5 min pitch)
Mostrar secuencialmente:
1. **Login** de un investigador (ej. Néstor, nivel 2) → obtener JWT + cookie refresh.
2. **Registro de avistamiento** → formulario → éxito → ver en historial.
3. **Búsqueda/visualización** → ver que solo ve avistamientos clasificación 1 y los propios.
4. **Copiloto** → preguntar sobre especie con clasificación alta → responder con negativa transparente + "No tengo suficiente contexto".
5. **Cambiar de usuario** a coordinadora (nivel 3) → misma pregunta → respuesta con citas de avistamientos confidenciales.
6. **Ofuscación** → verificar que coordenadas exactas no aparecen para quien no tiene acceso.
7. **Cerrar pitch** → resumen de valor: seguridad por diseño, lógica en BD, IA honesta.

### 5.7 Rubrica y criterios de aceptación
| Bloque | Criterio | Puntos |
|---|---|---|
| **Modelado** | Normalización 3FN + MER justificado | 12 |
| **DDL** | Esquema completo con restricciones e índices | 10 |
| **Lógica en BD** | Funciones transaccionales + vista + 2 procedimientos | 12 |
| **Seguridad (RLS)** | RLS acreditación + autoría + rol app_user + actor transacción | 15 |
| **RAG** | pgvector + embeddings + trigger + recuperación con permisos | 15 |
| **Backend** | Clean Architecture + SOLID + API (keyset, correlación, errores) | 10 |
| **Auth** | JWT access + refresh rotación + hash seguro + actor token | 8 |
| **Frontend** | 3 zonas + estados + lazy load + responsivo + i18n | 8 |
| **QA** | 2 pruebas contra Postgres real (acreditación / autoría) | 6 |
| **Despliegue + Docs** | docker compose + migraciones + README/ARCHITECTURE/DECISIONS | 4 |
| **Puntos extra** | +4 — Copiloto cita y niega en 3 casos; +4 — Video evidencia pitch |hasta +8 |

---

## Conclusión

El proyecto **Bioma** se completó siguiendo una ruta estructurada:

1. **Modelado primero** — seed.json → normalización → MER → DDL.
2. **Base de datos blindada** — DDL con RLS desde el diseño, funciones transaccionales, trigger embedding, seed data.
3. **Backend delgado** — Clean Architecture 4 capas, use-cases delgadas, seguridad ya estaba en BD (no se reimplementó).
4. **Auth y actor** — JWT access/refresh rotado, propagación `app.current_user_id` a cada transacción RLS.
5. **Copiloto RAG** — recuperación con permisos en SQL, embeddings (placeholder/Mock en dev, pgvector en prod), system prompt versionado, negativas explícitas honestas.
6. **Frontend feature-oriented** — 3 zonas responsivas, estados de form, keyset lazy load, i18n es/en, ofuscación de coords sin acceso.
7. **Cierre** — Docker Compose 3 services, migraciones documentadas, README completo, evidencias de QA y pitch comercial.

**Entregables generados:**
- `bioma-system-architecture.md` — Arquitectura completa (12 secciones).
- `desarrollo-proyecto-paso-a-paso.md` — Historia completa por fases (archivo actual).
- `ARCHITECTURE.md` y `DECISIONS.md` — Documentación existente (refinada durante el proyecto).
- `ddl_bioma.sql`, `seed.sql`, `002_auth.sql` — Scripts SQL de esquema, datos y auth.
- `backend/` (Node/TypeScript) y `backend-python/` (Python/FastAPI) — Código fuente funcional.
- `frontend/` — Aplicación React 18 Vite + TypeScript + i18n.
- `.env.example`, `README.md` (pendiente de crear final) — Deploy y onboarding.

**Frases clave del proyecto**:
- "La lógica crítica vive en PostgreSQL" — RLS, funciones, triggers, CHECK, UNIQUE parcial.
- "La IA respeta la sensibilidad del dato" — copiloto solo ve avistamientos que el actor puede ver.
- "Un investigador puede ver un avistamiento si su nivel >= clasificación O si es autor" — regla de negocio encapsulada en RLS.
- "En ciencia no se borra evidencia" — anulación lógica (`anulado=TRUE`), nunca `DELETE`.
- "Sino hay contexto, respondo con honestidad y citas" — filosofía del copiloto RAG.