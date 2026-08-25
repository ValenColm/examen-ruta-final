# Bioma — Plataforma de Monitoreo de Fauna 🦜

Proyecto integrador — **Fundación Yarumo**. Sistema full-stack para el registro, consulta
segura y análisis de avistamientos de fauna, con **copiloto RAG** (LangChain + OpenAI +
pgvector) que responde exclusivamente con información que el investigador autenticado
puede ver según su nivel de acreditación.

## Stack

| Capa | Tecnología |
|---|---|
| Base de datos | PostgreSQL 16 + **pgvector** (embeddings 1536 dims) |
| Backend | Python / FastAPI + asyncpg + Clean Architecture |
| IA | LangChain · OpenAI (`gpt-4o-mini` + `text-embedding-3-small`) · proveedor intercambiable (OpenAI / Gemini / Mock) |
| Seguridad | JWT access+refresh (jti único), bcrypt, RLS por sesión (`SET LOCAL ROLE app_user`), roles `NOBYPASSRLS` |
| Frontend | React + TypeScript + Vite (3 zonas responsivas, i18n ES/EN) |

## Estructura del repositorio

```
├── ddl_bioma.sql                  # DDL completo: tablas, vistas, funciones, triggers, políticas RLS
├── seed.json                      # Datos de carga (especies, sitios, investigadores, avistamientos)
├── MER.sql / MER_...pdf           # Modelo Entidad-Relación
├── ANÁLISIS_NORMALIZACIÓN.md      # Normalización (1FN→3FN)
├── sql/002_auth.sql               # Migración auth (Block 6)
├── sql/consultas_evidencia.sql    # Consultas SQL de demostración (RLS, vectores, keyset)
├── postman_collection.json        # Colección Postman exportada (evidencias API)
├── docker-compose.yml             # Orquestación completa (db + backend + frontend)
├── run_tests.sh                   # Runner de pruebas backend + frontend
├── ARCHITECTURE.md                # Arquitectura de la solución
├── DECISIONS.md                   # ADRs — decisiones y justificación
└── backend/                       # FastAPI (Clean Architecture)
    ├── app/domain/                # Entidades, puertos, prompts versionados
    ├── app/application/           # Casos de uso, servicio RAG
    ├── app/infrastructure/        # asyncpg, vectorstore pgvector RLS, providers IA
    ├── app/api/                   # Rutas, schemas Pydantic, middlewares
    └── tests/                     # 30 pruebas pytest (unitarias + integración)
```

## Cómo levantar

### Opción local (desarrollo)

```bash
# 1. BD con pgvector
docker run --rm -d --name bioma-pgvector -p 5433:5432 pgvector/pgvector:pg16

# 2. Esquema + datos
psql "postgresql://postgres:postgres@localhost:5433/postgres" -f ddl_bioma.sql
# crear BD bioma_test_pgvector y cargar seed.json según scripts/sql/

# 3. Backend
cd backend
pip install -r requirements.txt
python -m uvicorn app.api.main:app --port 8000

# 4. Frontend
cd ../frontend
npm install && npm run dev     # http://localhost:5173
```

### Opción Docker (completa)

```bash
docker compose up --build
# db: 5432 · backend: 8000 · frontend: 5173 (nginx proxy /api → backend)
```

Variables de entorno (`.env`, NO versionado):
`DATABASE_URL`, `OPENAI_API_KEY`, `AI_PROVIDER=openai|gemini|mock`,
`JWT_ACCESS_SECRET`, `JWT_REFRESH_SECRET`.

## Documentación de la API

- **Swagger/OpenAPI**: con el backend corriendo → http://localhost:8000/docs
- **OpenAPI JSON**: http://localhost:8000/openapi.json
- **Colección Postman**: importar `postman_collection.json`
  (los requests de login capturan los tokens automáticamente; ejecutar en orden)

### Endpoints principales

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/auth/register` | Registro (acreditación mínima por defecto) |
| POST | `/auth/login` | Login → access + refresh token |
| POST | `/auth/refresh` | Renovación (cookie o body) |
| GET | `/avistamientos` | Lista paginada keyset filtrada por **RLS** |
| POST/PUT | `/avistamientos[/{id}]` | Registro/edición con reglas de negocio en BD |
| POST | `/copilot/ask` | Copiloto RAG (citas `[obs-XXXX]`, negativas explícitas) |
| GET | `/copilot/providers` | Proveedor IA activo |
| GET | `/health` | Health check |

## Copiloto RAG — requisitos cubiertos

- Contexto recuperado **exclusivamente** de avistamientos visibles (RLS por token)
- Respuestas con **citas** a los avistamientos fuente `[obs-XXXX]`
- **Honestidad**: `sin_contexto`, `fuera_alcance`, `sin_acreditacion`, `contexto_insuficiente`
- Conoce al investigador **desde el token** (nombre/cargo inyectados server-side)
- Proveedor **intercambiable** mediante interfaz común `AIProvider`
- **System prompt versionado** (`v1`) devuelto en cada respuesta
- Notas de campo tratadas como **dato no confiable**
- Ubicación de especie restringida: **niega sin inventar ni aproximar**

## Pruebas

```bash
./run_tests.sh          # suite completa backend + typecheck frontend
cd backend && python -m pytest   # solo backend: 30 pruebas
```

Cobertura: hashing/JWT, CRUD, CHECK constraints, unicidad, **políticas RLS por nivel**,
paginación keyset, recuperación vectorial, intercambiabilidad de proveedores IA,
negativas del copiloto y registro/login.

## Credenciales demo (BD local de desarrollo)

| Usuario | Email | Nivel | Password |
|---|---|---|---|
| Camila Andrade | camila.andrade@yarumo.org | 3 (confidencial) | `camila123` |
| Valentina Ríos | valentina.rios@yarumo.org | 1 (público) | `vale123` |

> ⚠️ Las contraseñas se establecen manualmente en la BD local; cualquier usuario nuevo
> puede crearse vía `POST /auth/register`.

## Seguridad

- Los archivos `.env` (con credenciales/API keys) están excluidos del repositorio
- El acceso a datos pasa siempre por `app_user NOBYPASSRLS` dentro de una transacción
  con `SET LOCAL ROLE`; el superusuario nunca sirve peticiones de lectura de avistamientos
- Tokens JWT con `jti` único; refresh tokens almacenados como hash SHA-256 con rotación

---
*Proyecto académico — Cohorte RIWI. Repositorio: https://github.com/ValenColm/examen-ruta-final*
