# Bioma — System Architecture

## 📊 Cómo ver los diagramas

Los diagramas de este documento usan **Mermaid** syntax. Para mejores resultados:

1. **GitHub/GitLab**: Se renderizan automáticamente en vistas de archivos.
2. **VS Code**: Instala la extensión "Markdown Preview Mermaid Support".
3. **Online**: https://mermaid.live (pega el código).

Si los diagramas no se ven, consulta las descripciones de texto que aparecen debajo de cada uno.

---

## 1. Arquitectural Style: Clean Architecture

El proyecto sigue **Clean Architecture** con inversión de dependencias: la capa **domain** no tiene dependencias a frameworks, bases de datos o servidores web. Las dependencias apuntan hacia adentro → `interface → application → domain ← infrastructure`. Las reglas de negocio críticas (políticas de seguridad, normalización, RLS) viven en PostgreSQL vía DDL/functions; el backend es un adaptador delgado que orquesta use-cases y routes.

### Estructura simple (texto):

```
Interface       Application       Domain          Infrastructure
    │               │               │               │
    │   usa         │   valida +      │   dominio sin   │   pg.Pool +
    │   delega      │   delega a      │   deps externas │   with_rls, raw
    └───────────────┴───────────────┴───────────────┴───────────────
```

---

## 5. Authentication Flow

Flujo de JWT con refresh token rotation y propagación de actor a RLS.

### Secuencia simplificada (texto):

```
1. Cliente POST /login {email, password}
2. API → Domain: buscar investigador por email
3. Domain → PG: validar bcrypt.compare
4. Si OK: generar accessToken (15m) + refreshToken (7d)
5. Set-Cookie refresh_token HttpOnly
6. Requests siguientes: Header Authorization: Bearer <access>
7. JWT verify → extrae userId + accreditation
8. with_rls(userId) → SET LOCAL ROLE app_user + set_config
9. Refresh: POST /api/auth/refresh + Cookie → rotar token
10. NUNCA usar req.body.investigador_id
```

---

## 4.3 RLS Security Model — Flujo Transaccional

Cómo RLS filtra avistamientos según acreditación y autoría.

### Simplificado (texto):

```
START TRANSACTION
→ SELECT set_config('app.current_user_id', userId, true)
→ SET LOCAL ROLE app_user
→ Ejecutar query contra bio.sightings
→ Política RLS evalúa:
   clasificación <= acreditación
   OR autor = actor
→ RESULTADO: solo rows visibles para ese actor
→ COMMIT/ROLLBACK
```

**Regla clave:** `USING ((SELECT nivel_acreditacion FROM bio.investigadores WHERE id = current_setting('app.current_user_id')::bigint) >= clasificacion OR investigador_id = current_setting('app.current_user_id')::bigint)`

---

## 6. RAG Copilot Flow

Recupera contexto exclusivamente de avistamientos que el actor puede ver.

### Flujo (texto):

```
1. Usuario POST /api/copilot/ask {question}
2. API → auth: get_current_actor → userId, accreditation
3. with_rls(userId) → query bio.avistamientos_visor
   WHERE notas_campo ILIKE %question% AND anulado=FALSE
4. Si 0 rows → responder honradamente:
   "No tengo suficiente contexto" + sin citas
5. Si hay rows → construir context = "[obs-5001] notas..."
6. provider.generate(system_prompt_v1, question, context)
7. Respuesta: {answer, citas: [obs-...], negativa: null}
```

**Sistema prompt:** versiónada `v1` con `{{nombre}}/{{cargo}}/{{nivel}}`.

---

## 7. Data Flow: Sighting Registration

### 7.1 Registro de Avistamiento — Diagrama Visual

Aquí está el flujo que compartiste, formateado en Mermaid:

```mermaid
flowchart TB
    subgraph Client "🌐 Cliente (Frontend)"
        C1[Componente AvistamientoForm]
    end
    
    subgraph Backend "🐍 Backend FastAPI"
        B1[Middleware validación DTO]
        B2[Service: registrar_avistamiento]
        B3[Transaction management]
    end
    
    subgraph PostgreSQL "🐘 PostgreSQL"
        P1[FUNCTION register_sighting()]
        P2[INSERT a bio.sightings]
        P3[Trigger: embedding generation]
    end
    
    %% Flechas de flujo
    C1 -->|POST /api/avistamientos<br/>{species_id, site_id, lat, lon, class, notes}| B1
    B1 -->|Validar DTO, verificar duplicado| B2
    B2 -->|BEGIN TRANSACTION| B3
    B3 -->|CALL register_sighting(<br/>p_researcher_id,<br/>p_species_id,<br/>p_site_id,<br/>p_lat, p_lon,<br/>p_class, p_notes)| P1
    P1 -->|INSERT a bio.sightings<br/>(returns obs_ref)| P2
    P2 -->|Commit transaction| B3
    B3 -->|Trigger: generate embedding<br/>for notes| P3
    P3 -->|201 Created<br/>{obs_ref, status}| B1
    B1 -->|Response al cliente| C1
    
    %% Estilos
    class Client,Backend,PostgreSQL fill:#e8f4fd,stroke:#333,stroke-width:1px
```

### Flujo en texto (si el diagrama no se ve):

```
1. Cliente → Backend: POST /api/avistamientos
   body: {species_id, site_id, lat, lon, classification, notes}
   
2. Backend → Validar DTO y verificar duplicado (SVc)
   
3. Backend → Begin Transaction
   
4. Backend → CALL register_sighting(
     p_researcher_id := req.userId,     ← ignora req.body.researcher_id
     p_species_id,
     p_site_id,
     p_lat, p_lon,
     p_classification,
     p_notes)
   
5. PostgreSQL → INSERT a bio.sightings
   → Devuelve obs_ref (referencia única)
   
6. Backend → Commit transaction
   
7. PostgreSQL → Trigger: generar embedding para notes
   ← Si embedding NULL → placeholder array[0.01]*1536 :: vector
   
8. Backend → Response 201 Created
   {obs_ref, status: "success"}
```

**Puntos clave:**
- `req.body.researcher_id` es **IGNorado** — usa `req.userId` desde JWT
- El `obs_ref` es generado por la función (no por el cliente)
- Trigger de embedding garantiza consistencia
- RLS filtra automáticamente según acreditación y autoría
- Response: `201 {obs_ref, ...}` o `403 PERMISSION_DENIED`

---

## 4.3 RLS Security Model — Flujo Transaccional

```mermaid
sequenceDiagram
    participant App as Aplicación
    participant TX "Transacción SQL"
    participant CS "SELECT set_config(...)"
    participant SET "SET LOCAL ROLE app_user"
    participant Q "Query contra bio.sightings"
    participant RLS "Política pol_sighting_access"
    participant RESULT "Rows filtradas"
    participant COMM "COMMIT/ROLLBACK"
    
    App->>TX: BEGIN
    TX->>CS: SELECT set_config('app.current_user_id', userId, true)
    CS->>SET: SET LOCAL ROLE app_user
    SET->>Q: Ejecutar query
    Q->>RLS: Aplica política: clasificación <= acreditación OR autor = actor
    RLS->>RESULT: Filtrado de rows (solo visibles)
    RESULT->>COMM: COMMIT/ROLLBACK
    
    note over App: userId viene del JWT, nunca del body de la petición
```

---

## 3. Frontend Layout — Grid 3 Zonas

### Descripción en texto:

```
App.tsx:14  gridTemplateColumns: repeat(auto-fit, minmax(280px,1fr))

↓                                          ↓                                          ↓
┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
│   Zona 1:       │  │   Zona 2:       │  │   Zona 3:       │
│   Mapa/Lista    │  │   Copilot Panel │  │   Perfil        │
│   de Avistamientos│  │                 │  │   Investigador  │
└─────────────────┘  └─────────────────┘  └─────────────────┘

• 1 columna en móvil → 3 columnas en desktop
• auto-fit sin media queries complejas
• Cada zona es sección independiente
• Layout responsive por defecto de CSS grid
```

---

## 10. Deployment Topology — Docker Compose

### Descripción en texto:

```
docker-compose.yml → 3 services:

[db] postgres:15 + pgvector
  Puerto: 5433 (host) → 5432 (container)
  Volumen: /data/db para persistencia

[backend] python:3.12-slim + FastAPI
  Puerto: 8000
  Comando: uvicorn app.api.main:app --port 8000
  Ejecuta: python scripts/backfill_embeddings.py || true
  (Mock si no hay OPENAI_API_KEY)

[frontend] node:22 o nginx
  Puerto: 8080 (host)
  Sirve: /front/dist (estáticos)

Secuencia de arranque:
1. docker compose up -d db           → esperar PG listo (5-10s)
2. docker compose up --build backend → pip install + backfill_embeddings
3. docker compose up                 → frontend en http://localhost:8080
```

--- 

**NOTA:** Si los diagramas Mermaid no renderizan en tu visor, las descripciones de texto arriba explican completamente cada flujo arquitectónico. El archivo queda en `/home/cohorte5/Desktop/examen/bioma-system-architecture.md` con 7 secciones de arquitectura más descripciones de texto alternas.