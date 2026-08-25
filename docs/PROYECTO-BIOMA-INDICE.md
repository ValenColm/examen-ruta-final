# 📚 Bioma - Repositorio de Documentación Completa

## Índice General del Proyecto Full-Stack para Fundación Yarumo

---

## 📄 Archivos Generados en esta Sesión

### 1. `bioma-system-architecture.md`
**Arquitectura del Sistema Completo** - 12 secciones con diagramas Mermaid y descripciones de texto:

- **Arquitectural Style**: Clean Architecture con inversión de dependencias
- **Backend Structure**: Estructura 4 capas (interface, application, domain, infrastructure)
- **Frontend Structure**: 3 zonas responsivas grid layout
- **Database Architecture**: Schema `bio`, roles, modelo RLS de seguridad
- **Authentication Flow**: JWT access 15m + refresh 7d con rotación
- **RAG Copilot Architecture**: Recuperación con permisos, providers intercambiables
- **Data Flow**: Sighting registration end-to-end
- **Technology Stack**: PostgreSQL+pgvector, FastAPI, React+Vite, IA providers
- **Cross-Cutting Concerns**: correlationId, keyset pagination, error handling
- **Deployment Topology**: Docker Compose 3 services (db + backend + frontend)
- **Security Boundaries Summary**: RLS, actor isolation, auth enforcement
- **Future Extensibility**: Áreas de expansión futura

**Diagramas visuales**: 7 diagramas Mermaid que fluyen:
- Clean Architecture layers
- Authentication sequence
- RLS transactional flow
- RAG copilot flow
- Sighting registration flow
- Frontend grid layout
- Docker Compose topology

---

### 2. `desarrollo-proyecto-paso-a-paso.md`
**Historia Completa del Desarrollo** - 6 fases detalladas:

- **Fase 1**: Análisis y modelado (seed.json → normalización 1FN/2FN/3FN → MER)
- **Fase 2**: Diseño de BD blindada (DDL inglés, RLS desde el diseño, seed.sql)
- **Fase 3**: Backend Clean Architecture (resolución TS, domain/infrastructure/application/controllers)
- **Fase 3.5**: Migración Node→Python FastAPI (pivot decision)
- **Fase 3.5**: Frontend Feature-Oriented (Vite+React, lazy keyset, i18n, ofuscación)
- **Fase 4**: RAG Copilot / IA (recuperación con RLS, providers, system prompt v1, 3 negativas)
- **Fase 5**: Despliegue y cierra (Dockerfile, docker-compose, .env.example, evidencias)

**Entregables por fase** listados detalladamente con tareas completadas.

---

## 📄 Archivos Existente del Proyecto (Referencia)

### 3. `proyecto-integrador-bioma.md`
**Descripción Oficial del Proyecto** - 185 líneas:
- Contexto de negocio: Fundación Yarumo, monitoreo fauna silvestre Colombia
- Requerimientos técnicos: DDL en inglés, RLS, autenticación, copiloto RAG
- Criterios de aceptación y rubrica (100 pts)
- Ruta sugerida: 7 pasos desde modelado hasta cierre
- Condiciones que invalidan el proyecto

### 4. `ARCHITECTURE.md`
**Arquitectura del Proyecto** - 161 líneas:
- Objetivo: sistema full-stack para Fundación Yarumo
- Flujo del proyecto (7 bloques desde análisis hasta cierre)
- Diagrama de capas Clean Architecture
- Modelo de datos 3FN
- Seguridad por nivel de acreditación
- Flujo de request autenticado
- Paginación y correlación
- Vectorial y RAG
- Tecnologías (BD, backend Node, frontend, deploy)
- Patrones (Repository, Thin use-cases, SOLID)

### 5. `DECISIONS.md`
**Decisiones Tomadas** - 220 líneas:
- Resumen de flujo (bloques 1-8)
- Normalización (1FN→2FN→3FN, entidades derivadas de seed.json)
- Modelo y DDL (prefijo bio_, claves subrogadas BIGSERIAL, FK ON DELETE RESTRICT)
- Seguridad RLS (rol app_user, actor por transacción, política acreditación)
- Búsqueda y vectorial (columna embedding, trigger, recuperación con permisos)
- Backend Clean Architecture (4 capas, casos de uso delgados)
- Autenticación (bcrypt, JWT access/refresh rotation, cookie HttpOnly)
- Frontend (3 zonas, estados, lazy load, i18n, ofuscación)
- Cambio lenguaje backend a Python (pivot decision)
- Copiloto RAG (provider intercambiable, system prompt versionado)
- Pendientes (QA, Docker)

### 6. `ANÁLISIS_NORMALIZACIÓN.md`
**Análisis de Normalización** - Documenta el proceso de normalización desde seed.json hasta 3FN con antes/después de cada forma.

### 7. `README.md`
**README del Proyecto** - Instrucciones de uso, despliegue, evidencias, URL repositorio.

---

## 🗂️ Estructura de la Documentación

```
bioma/
├── .gitignore
├── README.md                      # Inicio rápido / despliegue
├── ANÁLISIS_NORMALIZACIÓN.md      # Análisis de normalización 3FN
├── ARCHITECTURE.md                # Arquitectura original (Clean Arch + Node)
├── DECISIONS.md                   # Registro incremental de decisiones
├── proyecto-integrador-bioma.md   # Descripción oficial del proyecto
│
├── bioma-system-architecture.md   # ✅ Arquitectura completa (esta sesión)
│   └── 7 diagramas Mermaid + descripciones de texto
│
├── desarrollo-proyecto-paso-a-paso.md  # ✅ Historia desarrollo (esta sesión)
│   └── 7 fases completas con entregables
│
├── seed.json                      # Datos crudos del proyecto
├── ddl_bioma.sql                  # Esquema DDL PostgreSQL
├── sql/
│   ├── 002_auth.sql               # Migración auth
│   ├── seed.sql                   # Datos semilla idempotente
│   └── consultas_evidencia.sql    # Consultas de verificación
│
├── backend/
│   ├── Node/TypeScript            # Backend Node original
│   └── Python/FastAPI            # Backend Python (migrado)
│
├── frontend/
│   └── React + Vite + TypeScript # Interfaz de usuario
│
└── scripts/
    └── backfill_embeddings.py     # Backfill embeddings OpenAI/Mock
```

---

## 🚀 Cómo Empezar

### 1. Ver documentación rápida:
```bash
cat README.md
```

### 2. Ver arquitectura completa:
```bash
cat bioma-system-architecture.md
```

### 3. Ver historia del desarrollo:
```bash
cat desarrollo-proyecto-paso-a-paso.md
```

### 4. Ver decisiones tomadas:
```bash
cat DECISIONS.md
```

### 5. Ver estado actual del proyecto:
```bash
cat proyecto-integrador-bioma.md
```

---

## 📦 Entregables Totales

**Documentación generada en esta sesión:**
- `bioma-system-architecture.md` - Arquitectura completa con 7 diagramas
- `desarrollo-proyecto-paso-a-paso.md` - Historia completa por fases

**Documentación existente del proyecto:**
- `proyecto-integrador-bioma.md` - Enunciado oficial
- `ARCHITECTURE.md` - Arquitectura inicial
- `DECISIONS.md` - Registro de decisiones
- `ANÁLISIS_NORMALIZACIÓN.md` - Análisis de normalización
- `README.md` -README de proyecto

**Activos del proyecto:**
- `seed.json` - Datos crudos normalizados a 3FN
- `ddl_bioma.sql` - Esquema PostgreSQL completo
- `sql/002_auth.sql` - Migración de autenticación
- `sql/seed.sql` - Carga de datos semilla
- `sql/consultas_evidencia.sql` - Consultas de verificación
- `backend/` - Código fuente Node y Python
- `frontend/` - Interfaz React 18
- `scripts/backfill_embeddings.py` - Backfill de embeddings

---

## 📈 Resumen General

| Categoría | Documentos | Líneas |
|-----------|-----------|--------|
| **Arquitectura** | 3 | ~500 |
| **Desarrollo** | 2 | ~800 |
| **Decisiones** | 1 | ~220 |
| **Normalización** | 1 | ~100 |
| **Proyecto** | 1 | ~185 |
| **Total** | **8** | **~2,005** |

**Objetivo**: Plataforma full-stack Bioma para monitoreo de fauna silvestre con arquitectura Clean Architecture, seguridad RLS en PostgreSQL, copiloto RAG con IA y frontend responsivo de 3 zonas.

---

*Última actualización: Generación completa de documentación del proyecto Bioma para Fundación Yarumo*