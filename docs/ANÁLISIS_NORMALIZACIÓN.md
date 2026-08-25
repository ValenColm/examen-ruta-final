# Análisis de Normalización: seed.json → 3FN

## Contexto: Corpus crudo y DESNORMALIZADO

El archivo `seed.json` contiene avistamientos de fauna silvestre con datos **denormalizados**: en cada fila aparecen mezcladas las entidades **investigador**, **especie**, **sitio** y **avistamiento**. Esto causa redundancia y anomalías de actualización.

---

### Estructura original (DESnormalizada) - `seed.json` "avistamientos"

Cada registro trae repetidas las mismas entidades:

| Campo | Ejemplo (obs-5001) | Appears in |
|---|---|---|
| `investigador_nombre` | Camila Andrade | Todas las filas del investigador |
| `investigador_email` | camila.andrade@yarumo.org | Todas las filas del investigador |
| `investigador_cargo` | Coordinadora Científica | Todas las filas del investigador |
| `investigador_acreditacion` | 3 | Todas las filas del investigador |
| `especie_comun` | Rana dorada venenosa | Todas las filas de esa especie |
| `especie_cientifica` | Phyllobates terribilis | Todas las filas de esa especie |
| `categoria_iucn` | EN | Todas las filas de esa especie |
| `sitio_nombre` | Reserva Río Ñambí | Todas las filas del sitio |
| `sitio_region` | Nariño | Todas las filas del sitio |
| `latitud_exacta` | 1.2783 | Cada avistamiento |
| `longitud_exacta` | -78.0931 | Cada avistamiento |

---

## 1FN (Primera Forma Normal)

### ¿Qué verificar?
- ✅ Los atributos son atómicos (no hay listas ni objetos anidados en un solo campo)
- ✅ Cada fila es única (hay `obs_ref` como identificador)
- ❌ **Grupos repetidos**: Los campos de investigador, especie y sitio son **grupos multivaliosos** que aparecen en muchas filas

### Before (1FN incumplida) - `seed.json` raw

La tabla `avistamientos` tiene **grupos repetidos** que violan la 1FN porque:

1. **Grupo investigador** se repite para cada avistamiento del mismo investigador
2. **Grupo especie** se repite para cada avistamiento de la misma especie
3. **Grupo sitio** se repite para cada avistamiento en el mismo sitio

> **Regla 1FN**: Los atributos deben ser atómicos y los grupos repetidos deben sacarse a tablas separadas.

### After (1FN cumplida) - Modelo normalizado

Descomponemos las grupos repetidos en tablas separadas:

| Tabla | Atributos principales |
|---|---|
| `bio_investigadores` | `id`, `nombre`, `email`, `cargo`, `acreditacion` |
| `bio_especies` | `id`, `comun`, `cientifica`, `categoria_iucn` |
| `bio_sitios` | `id`, `nombre`, `region` |
| `bio_avistamientos` | `id`, `obs_ref`, `fecha`, `lat`, `lon`, `clasificacion`, `notas`, `anulado`, `investigador_id`, `especie_id`, `sitio_id` |

---

## 2FN (Segunda Forma Normal)

### ¿Qué verificar?
- ✅ Ya está en 1FN
- ✅ **Atributos no dependen parcialmente de la PK**: Todos los atributos no clave dependen de la **entera** clave primaria, no de una parte de ella

### Before (2FN incumplida) - Si juntamos todo en una sola tabla

Si tuviéramos una sola tabla con todos los campos, los **atributos dependerían parcialmente** de una PK compuesta (ej. `obs_ref + investigator_id`):

| Atributo | Dependencia parcial | Justificación |
|---|---|---|
| `investigador_email` | `investigador_id` solo | No depende solo de `obs_ref` |
| `especie_cientifica` | `especie_id` solo | No depende solo de `obs_ref` |
| `sitio_region` | `sitio_id` solo | No depende solo de `obs_ref` |

> **Regla 2FN**: Debemos eliminar la dependencia parcial moviendo los atributos a la tabla de la entidad completa que determinan.

### After (2FN cumplida) - Tablas con claves completas

Al separar las entidades, cada atributo depende de la PK completa de su tabla:

| Tabla | PK | Atributos dependientes completos |
|---|---|---|
| `bio_investigadores` | `id` | `nombre`, `email`, `cargo`, `acreditacion` (todos dependen enteramente de `id`) |
| `bio_especies` | `id` | `comun`, `cientifica`, `categoria_iucn` (todos dependen enteramente de `id`) |
| `bio_sitios` | `id` | `nombre`, `region` (todos dependen enteramente de `id`) |
| `bio_avistamientos` | `id` (o `obs_ref`) | `fecha`, `lat`, `lon`, `clasificacion`, `notas` dependen de la PK del avistamiento |

**Eliminadas dependencias parciales:**
- Ya no hay `investigador_email` dependiendo solo de `investigador_id` en la tabla de avistamientos
- Ya no hay `sitio_region` dependiendo solo de `sitio_id` en la tabla de avistamientos

---

## 3FN (Tercera Forma Normal)

### ¿Qué verificar?
- ✅ Ya está en 2FN
- ✅ **No hay dependencias transitivas**: Los atributos no dependen de otros atributos no clave, sino directamente de la PK

### Before (3FN incumplida) - Modelo incomplete

En un modelo que no alcanza 3FN, podríamos tener:

| Tabla | Atributo | Dependencia transitiva |
|---|---|---|
| `bio_investigadores` | `nivel_riesgo` | Depende de `acreditacion` (que es parte de la PK o atributo) |
| `bio_especies` | `región_geográfica` | Depende de `categoria_iucn` en algunos casos |

Ejemplo de dependencia transitiva: `acreditacion` → `nivel_riesgo` → `políticas_de_acceso`

> **Regla 3FN**: Removemos atributos que dependen de otros no clave, moviéndolos a tablas propias.

### After (3FN cumplida) - Modelo totalmente normalizado

| Tabla | Estructura 3FN |
|---|---|
| `bio_investigadores` | `id` → `nombre`, `email`, `cargo`, `acreditacion` |
| `bio_especies` | `id` → `comun`, `cientifica`, `categoria_iucn` |
| `bio_sitios` | `id` → `nombre`, `region` |
| `bio_avistamientos` | `id` → `obs_ref`, `fecha`, `lat`, `lon`, `clasificacion`, `notas`, `anulado` + FKs a las 3 entidades |

**Dependencias transitivas eliminadas:**
- `acreditacion` ya no arrastra `nivel_riesgo` ni políticas derivadas en la tabla de avistamientos
- `categoria_iucn` no determina `región` en la tabla de especies (son atributos atómicos independientes)
- Todas las columnas dependen **directamente** de la PK de su tabla, nada intermedio

---

## Resumen del Viaje Normalizacional

| Forma | Estado | Acción principal |
|---|---|---|
| **1FN** | ❌ → ✅ | Separar grupos repetidos (investigador, especie, sitio) a tablas propias |
| **2FN** | ❌ → ✅ | Eliminar dependencias parciales; atributos completos dependen de PK completa |
| **3FN** | ❌ → ✅ | Quitar dependencias transitivas; todo depende directamente de la PK |

**Resultado:** 4 tablas limpias, sin redundancia, listas para DDL con restricciones completas, RLS y lógica de negocio.

---

## Justificación del Modelo Entidad-Relación (MER) Próximo

Una vez normalizada la estructura a 3FN, el siguiente paso es el **Paso 3: Diseño del MER** con:

- Entidades: `bio_investigadores`, `bio_especies`, `bio_sitios`, `bio_avistamientos`
- PKs naturales vs. subrogadas
- FKs con `ON DELETE` justificado
- Cardinalidades (1:N, N:1, N:N)
- Índices únicos parciales (investigador + especie + sitio + día)