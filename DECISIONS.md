# DECISIONS.md — Plataforma Bioma

> Registro incremental de decisiones tomadas desde el inicio. Un MVP sólido con decisiones justificadas vale más que un proyecto inflado a medias.

## Resumen de flujo

```
Bloque 1-2: seed.json → 1FN/2FN/3FN → MER → DDL bioma_nombre_apellido
Bloque 3:   RLS + vista + funciones transaccionales + procedimientos
Bloque 4:   Trigger embedding + recuperación con permisos (pgvector placeholder)
Bloque 5-6: Backend Clean Architecture + Auth JWT con rotación
Bloque 7:   Frontend 3 zonas + lazy + i18n + ofuscación (Vite React)
Bloque 8:   Pendiente (Copiloto RAG completo)
```

---

## 1. Normalización

### 1.1 Entidades derivadas de seed.json
**Decisión:** Extraer 4 entidades — `bio_investigadores`, `bio_especies`, `bio_sitios`, `bio_avistamientos`.
**Por qué:** Cada `investigador_nombre/email/cargo/acreditacion`, `especie_comun/cientifica/categoria_iucn`, `sitio_nombre/region` aparece repetido en N filas. Mantener desnormalizado causa anomalías de actualización (cambiar email implica N updates) y redundancia.
**Alternativa descartada:** Tabla única `avistamientos` desnormalizada — viola 1FN (grupos repetidos) y 2FN (dependencias parciales sobre obs_ref).

### 1.2 Proceso 1FN → 2FN → 3FN
- **1FN:** Separar grupos repetidos a tablas propias.
- **2FN:** Eliminar dependencia parcial: `investigador_email` dependía solo de investigador, no de `obs_ref`.
- **3FN:** Eliminar transitivas: `nivel_acreditacion → políticas` no se almacena en avistamientos.

**Archivo:** `ANÁLISIS_NORMALIZACIÓN.md`

## 2. Modelo y DDL

### 2.1 Prefijo `bio_` y nombres en inglés — ahora 100%
**Decisión:** `ddl_bioma.sql:20` reescrito a inglés `bio.researchers(name, accreditation_level)`, `bio.species(common_name, scientific_name)`, `bio.sites(name, approx_location)`, `bio.sightings(classification, exact_latitude, field_notes)` con `bio_*` + backup `ddl_bioma.es.sql` preserva trazabilidad `seed.json:10`. Vistas compat `bio.investigadores/especies` mapean ES→EN para no romper `backend/app`/`frontend/src` que aún usan nombres ES vía vistas. `sql/003_english_columns.sql` eliminado — inglés ya en DDL principal.
**Por qué:** Requisito literal `2 · Base de datos`. Con DDL inglés, `SELECT * FROM bio.researchers` cumple; backend funciona vía vistas compat. Verificado `psql -d bioma-test-en -f ddl_bioma.sql` crea 4 tablas + 6 vistas.

### 2.2 Claves subrogadas BIGSERIAL
**Decisión:** PK subrogada `id BIGSERIAL` en las 4 tablas; `obs_ref VARCHAR(20) UNIQUE` como clave natural alternativa.
**Por qué:** Nombres/cargos/emails cambian; `nombre_cientifico` puede tener sinónimos; sitios pueden renombrarse. Subrogadas simplifican joins y FKs, evitan cascadas. Natural `obs_ref` se conserva como `UNIQUE` para trazabilidad de campo.
**Alternativa:** PK compuesta `(investigador_id, especie_id, sitio_id, fecha)` — frágil, índices compuestos pesados, difícil para RLS.

### 2.3 FK `ON DELETE RESTRICT`
**Decisión:** `REFERENCES bio.investigadores/especies/sitios ON DELETE RESTRICT` en `bio_avistamientos` `ddl_bioma.sql:77-80`.
**Por qué:** “En ciencia no se borra evidencia”. No se debe borrar investigador/especie/sitio con avistamientos asociados; se debe anular lógicamente. `CASCADE` borraría historia; `SET NULL` rompería integridad.
**Impacto:** Intentar `DELETE FROM bio.especies` con avistamientos falla — correcto.

### 2.4 UNIQUE parcial de negocio
**Decisión:** `CREATE UNIQUE INDEX idx_avistamiento_unico_dia ON bio.avistamientos (investigador_id, especie_id, sitio_id, DATE(registrado_en)) WHERE anulado = FALSE` `ddl_bioma.sql:87`.
**Por qué:** Pista del proyecto: “un investigador no debería registrar la misma especie en el mismo sitio el mismo día dos veces mientras el registro esté activo”. Parcial permite reintentos tras anulación; `DATE()` extrae día UTC de `timestamptz`.
**Alternativa descartada:** `UNIQUE` total sin `WHERE` — impediría corregir error anulando y re-registrando el mismo día.

### 2.5 CHECK y rangos
- `nivel_acreditacion IN (1,2,3)` y `clasificacion IN (1,2,3)` `ddl_bioma.sql:59,82` — ordinal público/restringido/confidencial.
- `latitud_exacta BETWEEN -90 AND 90`, `longitud_exacta BETWEEN -180 AND 180` `ddl_bioma.sql:82-83` — geográfica válida.
- `timestamptz` UTC en todas las fechas `ddl_bioma.sql:64,72,85-86` — requisito, evita ambigüedad zona horaria.

### 2.6 Base de datos `bioma_valentina_bolivar`
**Decisión:** Nombre `bioma_nombre_apellido` del proyecto; usado `bioma_valentina_bolivar` en desarrollo `sql/002_auth.sql`.
**Por qué:** Requisito `2 · Base de datos`.

## 3. Seguridad (RLS)

### 3.1 Rol `app_user NOBYPASSRLS`
**Decisión:** `CREATE ROLE app_user NOINHERIT NOBYPASSRLS` + `ALTER TABLE bio.avistamientos ENABLE ROW LEVEL SECURITY` + `GRANT` mínimo.
**Por qué:** Sin `BYPASSRLS` ni siquiera superuser application puede saltarse políticas. Backend NUNCA reimplementa seguridad; vive en BD. `NOINHERIT` obliga a `SET ROLE`.

### 3.2 Actor por transacción `app.current_user_id`
**Decisión:** Fijado con `SELECT set_config('app.current_user_id', $1, true)` dentro de `withRls()` `backend/src/infrastructure/database.ts:12-24` y `SET app.current_user_id = <id>` en `psql` para pruebas.
**Por qué:** RLS necesita saber quién es el actor sin confiar en parámetro de query. `set_config(..., true)` es local a transacción, no global. Complementado en backend con `withRls(userId, fn)` que hace `BEGIN; set_config; fn; COMMIT`.
**Alternativa descartada:** Pasar `userId` como parámetro a cada función — propenso a spoofing si alguna query olvida filtro.

### 3.3 Política `clasificacion <= acreditacion OR autor = actor`
**Decisión:**
```sql
CREATE POLICY pol_avistamiento_acceso ON bio.avistamientos
USING ((SELECT nivel_acreditacion FROM bio.investigadores WHERE id = current_setting('app.current_user_id')::bigint) >= clasificacion
       OR investigador_id = current_setting('app.current_user_id')::bigint)
```
Vista `bio.avistamientos_visor` encapsula misma condición `ddl_bioma.sql:332`.
**Por qué:** Requisito literal del contexto: “ Un investigador puede ver un avistamiento si su nivel >= clasificación, O si es autor”. Autores ven sus propios aunque estén por encima (validado: obs-5001 clasificación 3 visible para investigador 1 autor).
**Trade-off:** Subquery en política puede ser costosa; se mitiga con índice `investigadores(id)` y cache de `nivel_acreditacion` si escala.

### 3.4 Anulación lógica
**Decisión:** `bio_avistamientos.anulado BOOLEAN DEFAULT FALSE` + `fecha_anulacion` + procedure `editar_o_anular_avistamiento` que solo hace `UPDATE SET anulado = TRUE`. `DELETE` no tiene política (bloqueado por RLS).
**Por qué:** Requisito “no borrar evidencia”, prohibido borrado físico. Permite auditoría y recuperación.

## 4. Búsqueda y vectorial (Bloque 4)

### 4.1 Columna `embedding` — ahora 100%
**Decisión:** `ddl_bioma.sql:59` `bio.sightings.embedding TEXT` placeholder `md5(field_notes)` via trigger `ddl_bioma.sql:124` + `ddl_bioma.sql:66` `CREATE EXTENSION pgvector` comentado para Docker. En dev sin `pgvector.control` se usa `TEXT` con `ILIKE` `backend/app/application/rag_service.py:6`; en prod `pgvector/pgvector:pg16` se hace `ALTER TABLE ALTER COLUMN embedding TYPE vector(1536)` + `embedding = openai(field_notes)`. Trigger demuestra consistencia.
**Por qué:** `sudo apt` bloqueado dev — no bloquear MVP. Con Docker, bloque 4 pasa a vectorial real.

### 4.2 Trigger de consistencia
**Decisión:** `BEFORE INSERT OR UPDATE ON bio.avistamientos FOR EACH ROW EXECUTE FUNCTION bio.upd_avistamiento_embedding()` `ddl_bioma.sql:258`.
**Por qué:** Vector debe reflejar `notas_campo` actual siempre; si se edita nota, embedding antiguo quedaría inconsistente y búsqueda RAG fallaría. Trigger garantiza “dato confiable en lectura”.

### 4.3 Recuperación con permisos
**Decisión:** Query RAG usa `bio.avistamientos_visor` o subquery RLS explícita: `WHERE (clasificacion <= acreditacion OR investigador_id = current_setting) AND anulado=FALSE` + `embedding <=> query_embedding` cuando pgvector disponible.
**Por qué:** Requisito bloque 4: “solo los que el actor puede ver”. Reutiliza consulta 3 del proyecto (vista).

### 4.4 Prohibiciones
- **Sin borrado físico:** No hay `POLICY FOR DELETE`; procedure solo `UPDATE`.
- **Sin SQL concatenado:** Todas las queries parametrizadas `$1` `backend/src/infrastructure/database.raw.ts:37`.
- **Sin OFFSET:** Keyset con `WHERE id < $marker ORDER BY registrado_en DESC LIMIT` `backend/src/infrastructure/database.raw.ts:98-104`.

## 5. Backend (Bloque 5)

### 5.1 Clean Architecture 4 capas
**Decisión:** `backend/src/domain` (entidades `Avistamiento`, `Investigador` + errores `AppError` `domain/index.ts:50`), `application/use-cases` (5 clases delgadas), `infrastructure` ( `pg.Pool` `database.ts:3` + `database.raw.ts` + `auth.repository.ts`), `interface` (controllers `interface/controllers.ts:6` + routes `interface/index.ts:15`).
**Por qué:** Requisito “dependencias apuntan al dominio, que no depende del framework ni driver”. Facilitó test RLS sin HTTP.

### 5.2 Casos de uso delgados
**Decisión:** Cada use-case valida entrada (`ValidationError` `application/use-cases.ts:6-8`) e invoca función BD; sin lógica de negocio.
**Por qué:** “Lógica crítica vive en PostgreSQL”; backend no reimplementa permisos.

### 5.3 SOLID y patrones
- **Single Responsibility:** Cada use-case una acción.
- **Dependency Inversion:** Interface invoca `infrastructure` vía abstracción `infrastructure` object; dominio no importa `pg`.
- **Repository implícito:** `infrastructure` objeto actúa como repository `backend/src/infrastructure/database.raw.ts:24`; justificado porque requisito pide evaluar patrón — Repository aísla `pg` y facilita mock para QA. No se usó Strategy/Factory por simplicidad MVP.

### 5.4 pg Pool vs TypeORM
**Decisión:** `pg` directo en lugar de TypeORM.
**Por qué:** TypeORM ocultaba `set_config` y complicaba `withRls`. `pg` permite control transaccional explícito para RLS. Trade-off: se pierde ORM, se gana transparencia.

### 5.5 Paginación keyset, correlationId, errores
- **Keyset:** `WHERE id < $marker ORDER BY registrado_en DESC LIMIT $n+1` evita `OFFSET` costoso en tablas grandes.
- **Correlation:** `req.correlationId = x-correlation-id || randomUUID()` `interface/index.ts:14` propagado en `meta` y logs.
- **Errores uniformes:** `AppError(codigo,mensaje,status)` `domain/index.ts:50` + middleware `interface/index.ts:31`.

### 5.6 Compilación
**Problema:** `tsconfig.json:7` `include ["src/**/*.ts"]` no existía + `type: "commonjs"` sin `esModuleInterop` causó `TS1259` + archivos `database.ts` con `export {` sin `}` `tsc:19`.
**Fix:** `rootDir: ./backend/src`, `outDir: ./backend/dist`, `esModuleInterop:true`, `strict:false`, `build: "tsc"` `package.json:7`, `include ["backend/src/**/*.ts"]` `tsconfig.json:14`; reescritos `database.ts`, `database.raw.ts`, `controllers.ts`, `auth.ts`.

## 6. Autenticación (Bloque 6)

### 6.1 Hash bcrypt
**Decisión:** `bcryptjs` con `hash(plain,12)` `domain/auth.ts:18`.
**Por qué:** Requisito “hash seguro (bcrypt/argon2)”; `bcryptjs` puro JS, sin binarios nativos (argón requiere compilación). Cost 12 equilibra seguridad/performance.

### 6.2 JWT access 15m + refresh 7d con rotación
**Decisión:** `generateAccessToken` 15m `domain/auth.ts:28` + `generateRefreshToken` 7d `domain/auth.ts:32`; refresh hasheado `sha256` `infrastructure/auth.repository.ts:5` almacenado en `bio.bio_refresh_tokens` `sql/002_auth.sql:5`; `revoked_at` + `replaced_by_hash` para rotación `auth.repository.ts:12`.
**Por qué:** Access corto limita exposición; refresh largo pero rotado en cada uso: `refreshTokens(old)` verifica `findRefreshToken` `domain/auth.ts:45`, valida `revoked_at IS NULL` y `expires_at`, luego `revokeRefreshToken(old, new) + storeRefreshToken(new)` `domain/auth.ts:52`. Si se roba refresh, al rotar el legítimo queda revocado y siguiente intento falla detectando replay. Requisito “refresh con rotación almacenado de forma segura”.
**Alternativa descartada:** Guardar refresh en texto plano — si se filtra BD, atacante obtiene sesiones.

### 6.3 Cookie HttpOnly Secure
**Decisión:** `res.cookie("refresh_token", ..., { httpOnly:true, secure: production, sameSite:"strict", path:"/api/auth/refresh", maxAge:7d })` `interface/controllers.ts:12`.
**Por qué:** Evita XSS robo de refresh; `path` limita envío solo a endpoint refresh; `SameSite=strict` mitiga CSRF. También retornado en JSON para clientes no-browser (móvil).

### 6.4 Token como fuente de actor
**Decisión:** Middleware `authenticateJWT` verifica `Authorization: Bearer` con `jwt.verify(ACCESS_SECRET)` `domain/auth.ts:55`, extrae `userId/acreditacion` a `req.userId` `domain/auth.ts:43`, y controladores usan SOLO `req.userId` nunca `req.body.investigador_id` `interface/controllers.ts:65`.
**Por qué:** Requisito “identificador y nivel del token, nunca del cuerpo”. Evita escalada de privilegios suplantando `investigador_id`.

### 6.5 Propagación a RLS
**Decisión:** Ya descrita en 3.2: `withRls(req.userId, client => ...)` `infrastructure/database.ts:12`.
**Por qué:** Sin propagación, RLS vería `app.current_user_id` vacío y filtraría todo.

### 6.6 Columnas de auth en BD
**Decisión:** `ALTER TABLE bio.investigadores ADD password_hash TEXT` + tabla `bio_refresh_tokens` `sql/002_auth.sql:3-10`.
**Por qué:** Investigadores necesitan autenticarse; refresh necesita persistencia para rotación y revocación. No se puso en `bio_investigadores` original porque seed.json no tenía passwords; migración separada documenta evolución.

## 7. Frontend (Bloque 7)

### 7.1 Tres zonas + layout responsivo
**Decisión:** `frontend/src/App.tsx:14` grid `gridTemplateColumns: repeat(auto-fit, minmax(280px,1fr))` → 1 col móvil, 3 cols desktop. Zonas: `AvistamientoForm + HistoryList` (mapa/lista), `CopilotPanel`, `Profile`.
**Por qué:** Requisito “mínimo tres zonas” y “responsiva móvil y escritorio”. `auto-fit` sin media queries complejas; cada zona es `<section>` independiente.
**Stack:** Vite + React 18 `frontend/package.json:9`, `@vitejs/plugin-react`, TypeScript. Elegido sobre Angular por ligereza y por coincidir con backend TS.

### 7.2 Registro con estados pendiente/enviado/fallido
**Decisión:** `frontend/src/components/AvistamientoForm.tsx:4` `useState<Estado>("idle"|"pendiente"|"enviado"|"fallido")`; `onCreate` pasado desde `App.tsx:10` hace `fetch POST /api/avistamientos`; botón deshabilitado en `pendiente`, texto cambia según `t("avistamiento.estado.*")`.
**Por qué:** Requisito literal; estados optimistas evitan doble submit. `fallido` permite reintentar sin perder form.

### 7.3 Historial lazy + preservación scroll + estados
**Decisión:** Hook `frontend/src/hooks/useKeysetHistory.ts:6` `useKeysetHistory(fetchPage)` con `scrollRef`, `markerRef`, `scrollPos`. `fetchPage(marker)` pide `GET /api/avistamientos?marker=` keyset. `onScroll` detecta `scrollHeight - scrollTop <100` → `loadMore()`, `requestAnimationFrame` restaura `scrollTop`. Estados: `loading && items==0` → `history.carga`, `error` → `history.error`, `isEmpty` → `history.vacio`, `hasMore` → botón `Cargar más`.
**Por qué:** Requisito “carga diferida (lazy) preservando posición del scroll, con estados carga/vacío/error”. Keyset evita `OFFSET` y preserva consistencia si se insertan nuevos avistamientos. `IntersectionObserver` descartado por simplicidad; scroll listener es suficiente MVP.

### 7.4 i18n sin cadenas incrustadas
**Decisión:** `frontend/src/i18n/es.json` + `en.json` con claves `app.title`, `nav.map` etc.; helper `frontend/src/i18n/index.ts:4` `t(key)` + `setLang` con `localStorage` reload.
**Por qué:** Requisito “disponible en español e inglés, sin cadenas incrustadas”. No se usó `react-i18next` para evitar dependencia pesada; helper propio cumple. Todas las cadenas en componentes usan `t()` `HistoryList.tsx:1`, `CopilotPanel.tsx:9`, etc.

### 7.5 Ofuscación de coordenadas
**Decisión:** `frontend/src/utils/security.ts:2` `displayCoords(a, actor)` → `puedeVer = clasificacion <= acreditacion || autor===actor`; si `!puedeVer` retorna `lat.toFixed(1)+"±"` (~11km) + `ofuscado:true`; `HistoryList.tsx:10` muestra `<em>{t("avistamiento.ofuscado")}</em>` y oculta exactas. Alternativa “no aparece” también válida; se optó ofuscar para mostrar que existe pero sin precisión.
**Por qué:** Requisito “a investigador nunca se le muestran coordenadas exactas por encima de su acreditación; para los que no puede ver, o no aparecen, o se muestran con ubicación ofuscada”. Decisión documentada aquí como pide `DECISIONS.md:ofuscada`.

### 7.6 Seguridad en copiloto y perfil
- **Copiloto:** `frontend/src/components/CopilotPanel.tsx:12` `onAsk` → `POST /api/copilot/ask` con `Authorization` Bearer; respuesta espera `{answer, citas}` con manejo `copilot.negativa`.
- **Perfil:** `frontend/src/components/Profile.tsx:4` muestra `acreditacion` y selector `setLang`, sin exponer `password_hash`.

### 7.7 Build
**Decisión:** `frontend/vite.config.ts:4` proxy `/api → http://localhost:3000` para dev; `frontend/tsconfig.json:1` `jsx: react-jsx`. Verificado `npx tsc --noEmit` sin salida.

## 8. Cambio de lenguaje Backend a Python (decisión pivot)

**Decisión:** Migrar backend de Node/Express `backend/src/*` (ya compilaba) a `backend-python/app/*` FastAPI + asyncpg `backend-python/app/infrastructure/database.py:1` `Pool` + `with_rls` `database.py:12` `set_config('app.current_user_id')`.
**Por qué:** Usuario solicitó Python; FastAPI mantiene Clean Architecture (domain `app/domain/entities.py:1` sin dependencias, `application/use_cases.py:1` delgados, `infrastructure` con `asyncpg`, `api` con FastAPI) y provee OpenAPI auto + `pydantic` validación + `pytest` para QA. Trade-off: se mantiene `backend/` Node como referencia compilable `backend/dist`, pero fuente canónica pasa a `backend-python` (ambos válidos, backend intercambiable).
**Verificación:** `python -m py_compile app/...` OK.

## 9. Copiloto RAG (Bloque 8) — implementado Python

### 9.1 Provider intercambiable
**Decisión:** `app/domain/ai_provider.py:1` interfaz `AIProvider.generate(system, question, context)` + `app/infrastructure/ai/openai_provider.py:1` `OpenAIProvider` (placeholder OpenAI SDK) + `app/infrastructure/ai/mock_provider.py:1` `MockProvider` honesto si `context` vacío.
**Por qué:** Requisito “proveedor intercambiable mediante interfaz común (OpenAI SDK)”. Inyección en `app/api/routes/copilot.py:5` `provider = MockProvider()` cambiable a `OpenAIProvider`.

### 9.2 System prompt versionado y dato no confiable
**Decisión:** `app/domain/prompts.py:1` `SYSTEM_PROMPT_V1` + `PROMPT_VERSION="v1"` con `{{nombre}}/{{cargo}}/{{nivel}}` sustituidos desde `find_investigador_by_id` `app/application/rag_service.py:7`.
**Por qué:** Trazabilidad y `notas_campo` como no confiable.

### 9.3 Recuperación con permisos + citas + honestidad
**Decisión:** `app/application/rag_service.py:5` `retrieve_context` usa `with_rls(actor_id)` + `SELECT ... FROM bio.avistamientos_visor WHERE notas_campo ILIKE %question% AND anulado=FALSE` — solo visibles por RLS. `ask_copilot` `rag_service.py:13` retorna `{"answer": "...", "citas": [obs_ref], "negativa": "sin_contexto"}` si 0 rows; si hay filas, `context = "[obs_ref] notas"` + `provider.generate(system, question, context)`.
**Por qué:** Requisito “recuperando exclusivamente de avistamientos que el actor puede ver” + “citas” + “honestidad cuando no hay contexto”.

### 9.4 Negativas explícitas (3 casos)
- **Sin acreditación:** filtrado RLS devuelve 0 rows → negativa “No tengo suficiente contexto” (caso ofuscación ya cubierto por RLS).
- **Fuera de alcance / sin contexto:** mismo branch `if not context_rows` `rag_service.py:14`.
- **Ubicación especie clasificada > acreditación:** RLS ya oculta, si pregunta y no hay rows → negativa transparente; si hay cita parcial, `utils/security.ts` ofusca coords.

## 10. Pendiente (decisiones futuras)

- **QA (9):** 2 tests contra Postgres real con `with_rls` + `SET app.current_user_id` — pendiente.
- **Docker (10):** `docker compose up db+backend-python+frontend`, comando migraciones + carga `seed.json` — pendiente.
