# 007 — Análisis de coherencia y correcciones aplicadas

**Fecha**: 2026-11-24  
**Origen**: informe de `/speckit.analyze` producido en la conversación anterior en modo solo lectura; no
se había persistido. Este documento lo conserva y registra las correcciones documentales aplicadas
después. **No** se ejecutó un nuevo `/speckit.analyze` en esta edición; solo se hicieron comprobaciones
documentales de coherencia.

## 1. Artefactos revisados

- `specs/007-aceptacion-integrada-demo/spec.md`
- `specs/007-aceptacion-integrada-demo/plan.md`
- `specs/007-aceptacion-integrada-demo/tasks.md`
- `specs/007-aceptacion-integrada-demo/research.md`
- `specs/007-aceptacion-integrada-demo/data-model.md`
- `specs/007-aceptacion-integrada-demo/contracts/demo-instance.md`
- `specs/007-aceptacion-integrada-demo/quickstart.md`
- `specs/007-aceptacion-integrada-demo/checklists/requirements.md`
- `.specify/memory/constitution.md`, `AGENTS.md`, `.gitignore`
- `docs/planificacion/00-contexto-inicial.md`, `docs/planificacion/007-ultimo-resultado.md`,
  `docs/planificacion/handoff-007.md`
- `docs/referencias/02-Rubrica_PAIII_2026.xlsx` (hoja `Rubrica`)
- Pruebas existentes de IA/consumo: `tests/contract/test_ai_settings_routes.py`,
  `tests/contract/test_ai_usage_routes.py`, `tests/unit/test_ai_usage_queries.py`,
  `tests/unit/test_provider_usage_persistence.py`
- Pruebas de garantías: `tests/integration/test_qdrant_availability.py`,
  `tests/unit/test_rule_no_matches.py`, `tests/unit/test_delivery_recovery.py`,
  `tests/unit/test_rule_revalidation.py`, `tests/unit/test_rule_recovery_operational.py`,
  `tests/unit/test_cross_mode_delivery.py`, `tests/contract/test_report_isolation.py`
- Código reutilizado: `seed/demo.py`, `documents/service.py`, `corpus/ingest.py`,
  `ai_config/service.py`, `retrieval/collections.py`, `config.py`, `Makefile`.

## 2. Hallazgos originales

| ID | Categoría | Severidad | Ubicación | Hallazgo |
|---|---|---|---|---|
| I1 | Inconsistencia | HIGH | `tasks.md` T003–T005; `contracts/demo-instance.md` | `--validate` se declaraba read-only, pero la secuencia omitía la inicialización del marcador antes de Alembic; una raíz nueva podía quedar no vacía sin marcador y ser rechazada. |
| I2 | Inconsistencia | HIGH | `tasks.md` T004 | La comprobación decía que `--validate` “solo escribe el marcador”, contradiciendo “no escribe”. |
| C1 | Cobertura | HIGH | `tasks.md` T009; mapa SC-003 | SC-003 se asignaba solo a T006 (seed); el recorrido no reiniciaba ni acreditaba conversación, informes, contactos, reglas, eventos y evaluaciones. |
| C2 | Cobertura | HIGH | `tasks.md` T011; mapa FR-016–019/SC-008 | No había tarea que ejercitara `/settings/ai` ni `/settings/ai/usage`; no se citaban las pruebas existentes ni se afirmaba Claude/Anthropic. |
| I3 | Inconsistencia | HIGH | `tasks.md` T014/T020/T018/T019/T026 | La guía cambiaba con la matriz después de exportar y revisar el PDF; T026 regeneraba sin revisión visual posterior. |
| D1 | Duplicación | MEDIUM | `tasks.md` T014 vs T020 | La matriz se pedía en dos tareas. |
| C3 | Cobertura | MEDIUM | `tasks.md` mapa de cobertura | FR-042–FR-044 no aparecían en el mapa. |
| U1 | Falta de especificación | MEDIUM | `tasks.md` T020 | La matriz citaba solo el resumen histórico, no la rúbrica original disponible. |
| A1 | Ambigüedad | MEDIUM | `tasks.md` T017 | Exigía “páginas > 10”, un umbral artificial. |
| I4 | Inconsistencia | MEDIUM | `handoff-007.md` | Indicaba ejecutar `/speckit.tasks` aunque las tareas ya existían. |
| I5 | Inconsistencia | MEDIUM | `tasks.md` T001; `.gitignore` | Exigía que `storage/` no estuviera ignorado, cuando ya lo está y debe seguir así. |
| I6 | Inconsistencia | MEDIUM | `tasks.md` T016/T017 | No dependían de la actualización de la guía; podían validar contenido viejo. |
| A2 | Ambigüedad | LOW | `tasks.md` T017 | “mínimo coherente con la guía” no era medible. |
| L1 | Redundancia | LOW | `plan.md` | Nota histórica sobre generar `tasks.md` en `/speckit.tasks`. |

## 3. Correcciones aplicadas

| Hallazgo | Archivo(s) | Cambio aplicado |
|---|---|---|
| I1, I2 | `tasks.md` T003–T006, `contracts/demo-instance.md`, `plan.md`, `quickstart.md`, `spec.md` | `--validate` es estrictamente read-only. Se añadió `--init-marker` como primera escritura, después de validar y antes de Alembic. La preparación acepta la base 007 creada por Alembic y rechaza raíces ajenas. |
| C1 | `tasks.md` T009, `spec.md` FR-004/SC-003, mapa | El recorrido reinicia/reabre la instancia y verifica documentos, conversación, instantáneas, informes/PDF, contactos, reglas, eventos y evaluaciones. SC-003 mapea a T006 + T009. |
| C2 | `tasks.md` T011, mapa | Se añadieron comandos de `test_ai_settings_routes.py`, `test_ai_usage_routes.py`, `test_ai_usage_queries.py` y `test_provider_usage_persistence.py`; se exige una aserción de «Claude — Anthropic» en el test existente si falta; se verifican los seis campos, estados no disponibles y ausencia de claves. |
| I3, D1 | `tasks.md` T014, T017–T020, T022, T026; `plan.md` | La matriz pasa a T019; la exportación y revisión visual definitivas pasan a T020, después de la matriz; T018 registra B3 sin presentar un PDF final; T022 enlaza el PDF final; T026 compara el hash del PDF regenerado con el revisado. |
| C3 | `tasks.md` mapa de cobertura | Añadidas filas FR-042 (T003/T004/T006/T022), FR-043 (T003/T006) y FR-044 (T015/T017/T020); SC-005/SC-008 ajustados. |
| U1 | `tasks.md` T019 | La matriz se lee de `docs/referencias/02-Rubrica_PAIII_2026.xlsx`, hoja `Rubrica`; se conserva «Resultado aprendizaje», se citan los descriptores de nivel como referencia y no se afirma nivel 4. |
| A1, A2 | `tasks.md` T017 | Se eliminó el umbral de páginas. Se comprueban contenido, encabezados, referencias de imagen, preflight de Chrome, al menos una imagen/diagrama y texto visible; el conteo de imágenes se compara con las referencias `![...]`. |
| I4 | `handoff-007.md` | Se retiró la instrucción de generar tareas; el siguiente paso es revisar este análisis y validar con `/speckit.analyze`, luego implementar con aprobación. |
| I5 | `tasks.md` T001 | Se exige que `demo-007/` se ignore y que `storage/` **siga** ignorado; no se modifica la línea de `storage/`. |
| I6 | `tasks.md` T017 | Depende de T014; T020 depende de T016 y T019. |
| L1 | `plan.md` | La nota indica que `tasks.md` ya existe y no se regenera en el plan. |

## 4. Comprobaciones documentales realizadas

- Lectura de los artefactos y del código reutilizado; sin ejecutar código de producto.
- `.gitignore` contiene `storage/` en la línea 19; T001 ahora lo respeta.
- La rúbrica original existe y se leyó en modo solo lectura: hoja `Rubrica`, resultados R.6.1, R.6.2,
  RA1, RA2, R.7.1 y R.7.2.
- Las pruebas de IA/consumo y de garantías citadas existen.
- Se verificó que el mapa de cobertura incluye FR-042–FR-044 y que el grafo de tareas no tiene ciclos
  (comprobación documental, no una nueva ejecución de `/speckit.analyze`).

## 5. Verificaciones que solo pueden ejecutarse en la implementación

- `make demo-007-prepare` dos veces, `make demo-007`, `make guide-pdf`.
- Recorrido integrado con Ollama/Qdrant y transporte simulado.
- Persistencia real tras reinicio y revisión visual del PDF.
- `make check`, `pre-commit`, migraciones sin cambios.
- Pruebas externas reales: **no ejecutadas**.

## 6. Estado

Todos los hallazgos HIGH y MEDIUM de este informe quedaron corregidos documentalmente. No se declara
que `/speckit.analyze` se haya reejecutado; la validación final queda para el siguiente paso.

## 7. Validación final (2026-11-24)

**Modo**: solo lectura. Este informe se produjo en la conversación anterior siguiendo
`/speckit.analyze`; no se repitió el comando en esta edición. Se conserva aquí como antecedente y se
acompañan las correcciones aplicadas.

### 7.1 Artefactos revisados

`spec.md`, `plan.md`, `tasks.md`, `research.md`, `data-model.md`, `contracts/demo-instance.md`,
`quickstart.md`, checklist, constitución, `AGENTS.md`, `.gitignore`, la rúbrica original
`docs/referencias/02-Rubrica_PAIII_2026.xlsx`, las pruebas existentes de IA/consumo y de garantías, y
el código reutilizado (`seed/demo.py`, `documents/service.py`, `corpus/ingest.py`,
`ai_config/service.py`, `retrieval/collections.py`, `config.py`, `Makefile`).

### 7.2 Hallazgos anteriores

Todos los hallazgos I1, I2, C1, C2, I3, D1, C3, U1, A1, A2, I4, I5, I6 y L1 del informe original
quedaron resueltos en los artefactos corregidos. La validación final confirmó la secuencia
`--validate` → `--init-marker` → Alembic → preparación, la persistencia completa en T009, la
comprobación de IA/consumo en T011, la matriz desde la rúbrica original, la cobertura FR-042–FR-044 y
el handoff sin regeneración de tareas.

### 7.3 Hallazgos nuevos

| ID | Categoría | Severidad | Ubicación | Hallazgo | Corrección |
|---|---|---|---|---|---|
| N1 | Inconsistencia | **HIGH** | `tasks.md` T026 y T020 | T026 exigía igualdad de hash entre dos PDF regenerados. Chrome puede cambiar metadatos de creación; la igualdad binaria no está garantizada y produciría un fallo falso. | El hash identifica el PDF final revisado. Si no se regenera, se verifica el hash y que la guía no cambió; si se regenera, se verifica el nuevo artefacto y se actualiza hash/evidencia. Sin normalización de metadatos. |
| N2 | Inconsistencia | MEDIUM | `tasks.md` T005 | No prohibía un `mkdir -p` previo; el target existente lo usa y sería una escritura antes de validar. | Añadir «sin `mkdir` previo; la raíz la crea `--init-marker` tras validar» y comprobarlo con `make -n`. |
| N3 | Inconsistencia | LOW | `tasks.md` B3 | El goal y el Independent Test de B3 implicaban el PDF final, que pertenece a B4. | Renombrar a «Guía base, arquitectura y herramienta de PDF» y aclarar que el PDF final es T020. |
| N4 | Duplicación | LOW | `tasks.md` T011 | Dos viñetas `Evidencia:` consecutivas. | Consolidar en una. |
| N5 | Cobertura | LOW | `tasks.md` mapa | FR-035–FR-040 se mapeaban a «T001–T026», una referencia no accionable. | Enumerar tareas concretas por restricción. |
| N6 | Ambigüedad | LOW | `tasks.md` T019 | «zip/XML o visor de hojas» dejaba abierta la herramienta. | Fijar un comando local de solo lectura (`zipfile`/`xml.etree`) y registrar hoja/celdas. |

No hubo hallazgos CRITICAL ni conflictos con la constitución.

### 7.4 Cobertura y métricas

- FR: 44/44 con al menos una tarea; SC: 9/9. SC-003 = T006 + T009; SC-008 = T011 + T014 + T019.
- Tareas: 26, sin ciclos ni referencias faltantes.
- Hallazgos finales: 1 HIGH (N1), 1 MEDIUM (N2), 4 LOW (N3–N6).
- Constitución: sin violaciones; 003 suspendida, sin P1–P4, sin canales nuevos, sin envíos reales.

### 7.5 Dictamen

B1–B4 son implementables. B4 no debía cerrarse con la redacción anterior de T026; la corrección de N1
es documental y mínima. No hay bloqueo de alcance, arquitectura ni constitución.

## 8. Correcciones aplicadas a N1–N6

| Hallazgo | Archivos | Cambio |
|---|---|---|
| N1 | `tasks.md` T020/T022/T026; `plan.md`; `quickstart.md`; `contracts/demo-instance.md`; checklist | El SHA-256 identifica el PDF final revisado y se registra también el de la guía usada. T026 verifica ambos hashes; si regenera, verifica el nuevo PDF y actualiza ambos hashes/evidencia. Se eliminó la igualdad binaria. |
| N2 | `tasks.md` T005; `plan.md` | Se prohíbe `mkdir` antes de `--validate`; `--init-marker` crea la raíz. La comprobación usa `make -n`. |
| N3 | `tasks.md` B3 | Encabezado, goal e Independent Test limitados a guía base, arquitectura y herramienta; PDF final en B4. |
| N4 | `tasks.md` T011 | Una sola viñeta de evidencia consolidada. |
| N5 | `tasks.md` mapa de cobertura | FR-035–FR-040 mapeados a T014/T019/T023, T014/T021/T023, T014/T021/T023, T014/T019/T022, T003/T008/T014/T022 y T006/T009/T011/T017/T022 respectivamente. |
| N6 | `tasks.md` T019 | Lectura de la rúbrica con `zipfile`/`xml.etree` de solo lectura, registrando hoja y celdas; sin dependencia nueva. |

## 9. Verificación realizada y pendientes

**Verificado realmente**: lectura de artefactos, `.gitignore` (storage/), existencia de la rúbrica y
de las pruebas citadas, mapa FR/SC, dependencias sin ciclos, coherencia B3/B4 y ausencia de las
redacciones obsoletas de T026 y T005.
**No ejecutado**: pruebas, migraciones, preparación de instancia, exportación de guía, llamadas
pagadas o envíos reales.

**Comprobaciones previstas para la implementación**: secuencia de preparación en raíz temporal,
rechazo de `storage/`/bases ajenas con archivos/datos, Ollama + modelo local + `stub` persistidos,
persistencia completa tras reinicio, panel de IA, recorrido con importaciones #1/#2/#3 y reglas R1/R2,
PDF final con contenido/imágenes/diagrama y revisión visual, `make check`, `pre-commit` y migraciones
sin cambios.

**Estado**: N1–N6 corregidos documentalmente. No se declara reejecutado `/speckit.analyze`; la
validación final de coherencia queda para el siguiente paso.
