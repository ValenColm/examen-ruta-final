# Bioma — Plataforma de Monitoreo de Fauna 🦜

Proyecto integrador — **Fundación Yarumo**. Sistema full-stack para el registro, consulta
segura y análisis de avistamientos de fauna, con **copiloto RAG** (LangChain + OpenAI +
pgvector) que responde exclusivamente con información que el investigador autenticado
puede ver según su nivel de acreditación.

## 🚀 Quick Start: Levantar en 3 minutos

La forma más rápida de tener el proyecto corriendo:

```bash
# 1. Desde el directorio del proyecto:
docker compose up --build
```

Esto levanta los 3 servicios automáticamente:

| Servicio | Puerto | Qué hace |
|---|---|---|
| **db** | 55432 (host) → 5432 (container) | PostgreSQL 15 + pgvector. Carga automática de `ddl_bioma.sql` + `seed.json` |
| **backend** | 8000 | FastAPI + Clean Architecture. Procesa embeddings y levanta API REST |
| **frontend** | 5173 | React + Vite. Lista en http://localhost:5173 |

**¿Listo?** Accede a http://localhost:5173. Si quieres entrar con credenciales ya configuradas, continúa en la sección "Usuarios de prueba".

## 🔐 Autenticación: Registro e Login

El proyecto usa **JWT access (15m) + refresh (7d)** con rotación. Las contraseñas **no vienen en seed.json**, deben crearse al primer uso.

### Opción 1: Desde la API (recomendado para testing)

```bash
# 1. Registrar un nuevo usuario (acreditación 1 pública por defecto)
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"nombre":"Tu Nombre","email":"tu@email.com","password":"password123","cargo":"Investigador"}'

# 2. Hacer login y obtener tokens
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"tu@email.com","password":"password123"}'

# Response: {accessToken, refreshToken, user}
# El refresh_token se guarda en HttpOnly cookie del navegador
```

### Opción 2: Desde el frontend

1. Ir a http://localhost:5173
2. Click en **"Registrarse"** 
3. Llenar: nombre, email, password, cargo
4. Auto-login. El usuario creado tendrá **acreditación 1** (público).

### Usuarios de prueba (ya configurados)

Si solo quieres probar, usa estas credenciales (las passwords se establecieron en la migración inicial):

| Usuario | Email | Nivel | Acceso |
|---|---|---|---|
| **Camila Andrade** | camila.andrade@yarumo.org | 3 (Coordinadora) | Ve **todo**, incluidos confidenciales |
| **Valentina Ríos** | valentina.rios@yarumo.org | 1 (Técnica) | Ve **públicos** + sus propios |
| **Néstor Quiñones** | nestor.quinones@yarumo.org | 2 (Biólogo) | Ve públicos + **sus propios** avistamientos |

> ⚠️ **Importante:** Si creas un usuario nuevo vía API, tendrá acreditación **1** (público) por defecto. Para cambiar el nivel, se debe modificar directamente en la BD o usar el flujo de edición de avistamientos.

## 📡 Endpoints Principales

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/auth/register` | Registrar nuevo investigador (acreditación 1 por defecto) |
| POST | `/auth/login` | Login → accessToken (15m) + refreshToken (7d) |
| POST | `/auth/refresh` | Renovación de accessToken usando refresh token (body o cookie) |
| GET | `/avistamientos` | Lista paginada keyset filtrada por **RLS** (según token JWT) |
| POST/PUT | `/avistamientos[/{id}]` | Registro o edición con validación en BD |
| POST | `/copilot/ask` | Copiloto RAG (responde con citas `[obs-XXXX]`) |
| GET | `/copilot/providers` | Ver proveedor IA activo y versión de prompt |
| GET | `/health` | Health check del servidor |

## 📡 Ejemplos Rápidos

### 1. Login rápido

```bash
# Login como Valentina (nivel 1, pública)
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"valentina.rios@yarumo.org","password":"vale123"}'
```

### 2. Ver avistamientos (RLS aplicado automáticamente)

```bash
curl http://localhost:8000/avistamientos \
  -H "Authorization: Bearer <accessToken>"
# Solo verá avistamientos que su nivel de acreditación permite
```

### 3. Preguntar al Copiloto

```bash
curl -X POST http://localhost:8000/copilot/ask \
  -H "Authorization: Bearer <accessToken>" \
  -H "Content-Type: application/json" \
  -d '{"question":"¿Dónde avistamos jaguares?"}'
# Response: {"answer": "...", "citas": ["obs-..."], "negativa": null}
```

## 📊 Estructura del Proyecto (archivos clave)

```
/docs/                  # Este README + documentación técnica
/backen/              # FastAPI + Clean Architecture
/frontend/            # React + Vite + 3 zonas responsivas
/seed.json            # Datos crudos normalizados a 3FN
/ddl_bioma.sql        # Esquema completo (tablas, vistas, RLS, triggers)
/sql/002_auth.sql     # Migración: passwords, refresh_tokens
/docker-compose.yml   # 3 servicios (db + backend + frontend)
/run_tests.sh         # Ejecutar pruebas automatizadas
```

## 🧪 Pruebas Automatizadas

```bash
# Desde el directorio backend:
cd /home/cohorte5/Desktop/examen/backend
./run_tests.sh     # Pruebas completas backend + typecheck frontend

# O pruebas individuales:
python -m pytest tests/test_rls.py    # 2 tests RLS (acreditación vs autoría)
python -m pytest tests/test_auth.py   # hashing, JWT, refresh rotation
python -m pytest tests/test_rag.py    # Recuperación con permisos IA
```

## 📦 Variables de Entorno (`.env`)

No versionar nunca. Archivo raíz (solo para desarrollo local):

```
DATABASE_URL=postgresql://postgres:postgres@localhost:5433/bioma_test_pgvector
JWT_ACCESS_SECRET=tu-secret-minimo-32-caracteres
JWT_REFRESH_SECRET=tu-refresh-secret-minimo-32-caracteres
OPENAI_API_KEY=sk-...          # Opcional: si vacío, usa MockProvider
AI_PROVIDER=openai|gemini|mock
```

## 📚 Documentos Relacionados

- `ARCHITECTURE.md` — Arquitectura completa (12 secciones con diagramas)
- `DECISIONS.md` — Registro de decisiones tomadas durante el proyecto
- `proyecto-integrador-bioma.md` — Enunciado oficial del proyecto y requisitos
- `ANÁLISIS_NORMALIZACIÓN.md` — Normalización 1FN→2FN→3FN desde `seed.json`

---

*Proyecto académico — Cohorte RIWI. Repositorio: https://github.com/ValenColm/examen-ruta-final*