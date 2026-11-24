# Tasks: 007 — Aceptación integrada y preparación de la demostración

**Input**: `specs/007-aceptacion-integrada-demo/` — spec, plan, research, data-model, contrato de
instancia, quickstart y checklist.

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/demo-instance.md,
quickstart.md.

**Tests**: sí, solo la cobertura nueva indicada en el plan (preparación, recorrido integrado y PDF de
la guía). No se repiten las suites de 001–006.

**Organización**: cuatro bloques revisables B1–B4, alineados con el plan. Cada tarea indica archivo o
comando, dependencias, comprobación y evidencia esperada.

## Format: `[ID] [P?] [Story] Descripción`

- **[P]**: puede ejecutarse en paralelo (archivos distintos, sin dependencias incompletas).
- **[Story]**: US1 (recorrido/instancia), US2 (garantías), US4 (materiales), US5 (pruebas externas).
- Todas las tareas empiezan sin marcar. No se marca `[X]` hasta observar su comprobación.

---

## Fase B1 — Instancia y preparación reproducible (US1)

**Goal**: una instancia `demo-007/` aislada, persistente e idempotente, con caso general, documentos
ficticios, contacto aprovisionado y corpus público, sin tocar otras bases ni heredar proveedores
externos.

**Independent Test**: preparar dos veces una raíz temporal y comprobar mismos conteos, cero escrituras
en `storage/`/`storage/demo` y persistencia tras reabrir la base.

- [ ] T001 [P] [US1] Añadir `demo-007/` a `.gitignore`.
  - Depende de: nada.
  - Comprobación: `git check-ignore demo-007/x` devuelve la ruta; el patrón no ignora `storage/`.
  - Evidencia: diff de `.gitignore`.

- [ ] T002 [P] [US1] Añadir `markdown-it-py` al grupo `dev` de `pyproject.toml` y actualizar `uv.lock`
      con `uv lock`.
  - Depende de: nada.
  - Comprobación: `uv sync --locked` y `uv run python -c "import markdown_it"` funcionan; no se agrega
    como dependencia de runtime.
  - Evidencia: diff de `pyproject.toml` y `uv.lock`.

- [ ] T003 [US1] Implementar `src/secguard_advisor/seed/demo_007.py`:
      constantes (`DEMO_007_CASE_TITLE`, `DEMO_007_CONTACT_CHAT_ID=700000001`, instancia `demo007`),
      guarda de raíz antes de cualquier escritura, marcador `instance.json`, caso general, documentos
      ficticios y contacto aprovisionado.
  - Depende de: nada.
  - Reglas concretas:
    - La guarda resuelve la ruta real y **rechaza** `storage/`, cualquier descendiente de `storage/`,
      `storage/demo` y una raíz no vacía sin marcador 007 válido. Se ejecuta antes de Alembic, de
      crear la base o de escribir datos.
    - El marcador se escribe al inicio con `feature="007"`, `instance_id`, `created_at` y
      `schema_revision`; si existe con otro `instance_id`, falla.
    - El contacto se aprovisiona **solo** si `instance_id` empieza con `demo007` (incluye sufijos de
      prueba) y `telegram_transport == "stub"`; nunca desde formularios ni instancias normales.
    - Persiste la configuración de IA de la instancia con el servicio existente: proveedor `ollama`,
      modelo local vigente (`qwen3.5:9b`) y límites no secretos. No hereda DeepSeek/Anthropic ni
      modifica la configuración de otras instancias.
    - Reutiliza `seed_demo`, `ingest_document` (scope `case:<id>`, origen `case_evidence`),
      `create_contact`, `set_consent`, `set_active`, `authorize_case` y `save_configuration`.
  - Comprobación: una raíz temporal produce marcador, caso, dos documentos y contacto elegible; la
    guarda rechaza `storage/demo` y una raíz ajena sin escribir.
  - Evidencia: revisión de código y pruebas de T006.

- [ ] T004 [US1] Implementar `scripts/prepare_demo_007.py` con `--validate`, modo normal y `--status`.
  - Depende de: T003.
  - Reglas concretas:
    - `--validate` solo valida raíz y marcador; no ejecuta Alembic, no crea base ni escribe.
    - El modo normal valida, escribe el marcador si la raíz es nueva, migra/seed/ingesta y resume.
    - `--status` es solo lectura: ruta, `instance_id`, marcador y conteos; no prepara ni envía.
    - Códigos: 0 correcto; 2 falta esquema/corpus; 3 lock ocupado; 4 raíz o marcador inválidos.
  - Comprobación: `--validate` sobre una ruta `storage/demo` simulada en `tmp_path` sale 4 y no crea
    archivos; sobre una raíz temporal nueva sale 0 y solo escribe el marcador.
  - Evidencia: salida de comandos y pruebas de T006.

- [ ] T005 [US1] Añadir `demo-007-prepare`, `demo-007` y `demo-007-status` a `Makefile`.
  - Depende de: T004.
  - Reglas concretas:
    - Orden obligatorio: `--validate` → `alembic upgrade head` → preparación completa.
    - Variables explícitas en cada comando:
      `SECGUARD_STORAGE_DIR="$(CURDIR)/demo-007"`,
      `SECGUARD_INSTANCE_ID=demo007`,
      `SECGUARD_TELEGRAM_TRANSPORT=stub`,
      `SECGUARD_GENERATION_PROVIDER=ollama`,
      `SECGUARD_GENERATION_MODEL=qwen3.5:9b`.
    - `demo-007` arranca en `127.0.0.1:8001`; no reutiliza el puerto de `make demo`.
    - `demo-007-status` no escribe ni envía.
  - Comprobación: `make -n demo-007-prepare` muestra el orden y las variables; ninguna referencia a
    `storage/demo`.
  - Evidencia: diff de `Makefile`.

- [ ] T006 [US1] Escribir `tests/unit/test_demo_007_seed.py`.
  - Depende de: T003, T004.
  - Cobertura:
    - idempotencia: dos preparaciones con los mismos conteos y sin duplicados;
    - guarda: rechaza `storage/`, sus descendientes y una base ajena sin marcador; no crea archivos en
      esas rutas (verificación con rutas temporales, tamaños/hashes y listado de archivos; no `git
      status`);
    - contacto: elegible y vinculado; no se aprovisiona con transporte `real` ni con instancia ajena;
    - IA: la configuración resuelta es Ollama + modelo local, sin proveedor externo heredado; otra
      instancia temporal conserva su configuración;
    - persistencia: reabrir el engine conserva caso, documentos, contacto y marcador;
    - aislamiento: los casos general y de IA no comparten documentos ni vínculos.
  - Comprobación: el test falla antes de T003/T004 y pasa después; sin Ollama ni Qdrant reales (dobles
    de embedder/index).
  - Evidencia: salida de pytest.

- [ ] T007 [US1] Registrar B1 en Git con un commit local, sin push.
  - Depende de: T001–T006.
  - Comprobación: `git add` de los archivos de B1 y commit convencional; `git status` limpio para esos
    archivos; no se publica.
  - Evidencia: hash del commit local y resumen de archivos.

**Checkpoint B1**: la instancia se prepara dos veces sin duplicados y sin tocar otras bases.

---

## Fase B2 — Recorrido integrado y evidencia (US1, US2)

**Goal**: recorrer 001–006 sobre la instancia, con importaciones y reglas concretas, capturas y
duración automatizada; demostrar las garantías con pruebas aisladas.

**Independent Test**: el recorrido pasa de punta a punta sobre una instancia temporal y no duplica
versiones, eventos ni evaluaciones.

- [ ] T008 [P] [US1] Añadir los CSV ficticios de coincidencia y no coincidencia y documentarlos en
      `docs/presentacion/insumos-demo/README.md`.
  - Depende de: nada.
  - Archivos:
    - `docs/presentacion/insumos-demo/hallazgos-demo-ficticios-coincidente.csv`: cabecera Qualys,
      incluye QID 900001, hash distinto al CSV base.
    - `docs/presentacion/insumos-demo/hallazgos-demo-ficticios-sin-coincidencia.csv`: cabecera Qualys,
      no incluye QID 999999999, hash distinto a los anteriores.
  - Reglas del recorrido (documentadas en el README):
    1. **Importación #1** `hallazgos-demo-ficticios.csv` → informe y **envío manual**; también alimenta
       `findings_query`.
    2. **Regla R1** `qid=900001` activa → **Importación #2**
       `hallazgos-demo-ficticios-coincidente.csv` → **envío automático**.
    3. **Regla R2** `qid=999999999` activa (sustituye a R1) → **Importación #3**
       `hallazgos-demo-ficticios-sin-coincidencia.csv` → evaluación **omitida** con
       `no_matching_records`, sin informe ni envío; se conserva la evidencia.
  - Comprobación: el servicio de importación acepta los tres CSV con 0 filas inválidas; los tres hashes
    son distintos; QID esperados presentes/ausentes.
  - Evidencia: salida del servicio y enlaces a los CSV.

- [ ] T009 [US1] Escribir `tests/acceptance/test_007_demo_journey.py` (marcado `integration`).
  - Depende de: T003–T006, T008.
  - Cobertura del recorrido, con importaciones y reglas de T008:
    1. prepara una instancia temporal con `instance_id` de prueba `demo007-<sufijo>` y
       `SECGUARD_TELEGRAM_TRANSPORT=stub`;
    2. caso general y documentos disponibles;
    3. pregunta con cita verificable y seguimiento con memoria;
    4. importación #1 y consulta con `findings_query`;
    5. informe ejecutivo con tarjetas, gráficas y PDF;
    6. confirmación y **envío manual** con el contacto aprovisionado;
    7. regla R1 + importación #2 → **envío automático** aceptado;
    8. regla R2 + importación #3 → evaluación **omitida** con `no_matching_records`, sin eventos ni
       llamadas, y evidencia conservada;
    9. historial, y **Procesar evaluaciones pendientes** sin pendientes → mensaje informativo y cero
       duplicados.
  - Reglas: sin llamadas pagadas ni envíos reales; no se modifica el comportamiento del producto; se
    registra la duración del test como **automatizada**.
  - Comprobación: el test pasa con Ollama/Qdrant locales; versiones, eventos e intentos no se duplican;
    el caso de IA no se mezcla.
  - Evidencia: salida de pytest y duración automatizada.

- [ ] T010 [US1] Añadir `scripts/capture_demo_007.py` y capturar la evidencia visual.
  - Depende de: T009.
  - Cobertura: caso, documentos, cita, seguimiento, vista previa del CSV, tabla de vulnerabilidades,
    informe, página del PDF, historial manual, reglas activa/omitida y evaluaciones.
  - Reglas: Playwright local contra la instancia de prueba; sin códigos, tokens ni chats completos;
    rutas relativas en la guía y capturas en `docs/evidencia/007-aceptacion-integrada-demo/capturas/`.
  - Comprobación: cada PNG existe, tiene tamaño > 0 y no contiene texto secreto.
  - Evidencia: capturas y revisión visual breve.

- [ ] T011 [P] [US2] Ejecutar y registrar las garantías con las pruebas existentes.
  - Depende de: T006 (instancia lista); no depende de B2.
  - Comandos:
    - `uv run pytest tests/integration/test_qdrant_availability.py -q`
    - `uv run pytest tests/unit/test_rule_no_matches.py -q`
    - `uv run pytest tests/unit/test_delivery_recovery.py tests/unit/test_rule_revalidation.py -q`
    - `uv run pytest tests/unit/test_rule_recovery_operational.py tests/unit/test_cross_mode_delivery.py -q`
    - `uv run pytest tests/contract/test_report_isolation.py -q`
  - Reglas: no detener el Qdrant compartido; no usar formularios para provocar fallos; el resultado
    incierto se simula con el transporte doble.
  - Comprobación: todas pasan; se registra el comando y el resultado.
  - Evidencia: salida de pytest (se consolida en T022).

- [ ] T012 [US1] Registrar B2 en Git con un commit local, sin push.
  - Depende de: T008–T011.
  - Comprobación: commit con CSV, test de recorrido, script de captura y capturas; sin artefactos
    temporales ni `storage/`.
  - Evidencia: hash del commit local.

**Checkpoint B2**: recorrido completo reproducible y garantías demostradas sin duplicados.

---

## Fase B3 — Guía, arquitectura y PDF (US4)

**Goal**: guía actualizada con arquitectura real, imágenes relativas, guiones y PDF legible; diagrama
como imagen, no Mermaid.

**Independent Test**: `make guide-pdf` genera un PDF con todas las imágenes cargadas y el diagrama
legible; la guía no contiene Mermaid.

- [ ] T013 [P] [US4] Crear `docs/presentacion/imagenes/14-arquitectura.svg` y su PNG
      `14-arquitectura.png` con `scripts/render_architecture.py` (Chrome local, 2x).
  - Depende de: nada.
  - Contenido: navegador/HTMX, FastAPI/Jinja, SQLite, Qdrant, Ollama (`qwen3.5:9b` y
    `embeddinggemma`), LangGraph, `findings_query`, notificaciones/reglas/eventos y evidencia/LangSmith
    opcional; fondo claro para impresión.
  - Comprobación: PNG existe, dimensiones legibles, sin fondo oscuro; revisión visual.
  - Evidencia: SVG, PNG y nota de revisión.

- [ ] T014 [US4] Actualizar `docs/presentacion/Guia_Estudio_y_Demo_SecGuard_Advisor.md`.
  - Depende de: T008, T013.
  - Contenido mínimo:
    - estado real de 001–006 y de 007;
    - instancia `demo-007`, comandos y puerto 8001;
    - recorrido de 15 minutos con las importaciones/reglas de T008;
    - guion de 60 segundos;
    - arquitectura con `imagenes/14-arquitectura.png` (sin Mermaid);
    - problema, datos, evidencia, costos y matriz de rúbrica;
    - evidencia parcial de 005 (Ollama 6/10, DeepSeek 6/9, Anthropic 4/9; S08 bloqueado) y pruebas
      externas nuevas no ejecutadas;
    - límites y pendientes reales.
  - Comprobación: no queda bloque ```mermaid```; todas las imágenes son relativas y existen; las
    secciones 60 s/15 min y rúbrica están presentes.
  - Evidencia: diff y lista de imágenes resueltas.

- [ ] T015 [US4] Implementar `scripts/render_guide.py`.
  - Depende de: T002, T013.
  - Reglas concretas:
    - `markdown-it-py` con tablas, bloques cercados y HTML permitido.
    - Resolver cada imagen del Markdown contra el directorio de la guía; si falta, salir con 2.
    - **No suponer que `file://` basta**: incrustar cada imagen como `data:` URI (base64) o servirla
      con una base válida, y hacer una preflight con Playwright que exija
      `img.complete && img.naturalWidth > 0` para todas las imágenes.
    - Usar `render_pdf` (Chrome local) con CSS A4, saltos de página y ancho máximo de imagen.
    - Salida: `docs/presentacion/Guia_Estudio_y_Demo_SecGuard_Advisor.pdf`; código 3 si falta
      Chrome/Playwright.
  - Comprobación: un Markdown de prueba con una imagen rota falla con 2; el real genera PDF y la
    preflight reporta 0 imágenes sin cargar.
  - Evidencia: salida del script y PDF.

- [ ] T016 [US4] Añadir `guide-pdf` al `Makefile`.
  - Depende de: T015.
  - Comprobación: `make guide-pdf` genera el PDF; `make -n guide-pdf` muestra el comando.
  - Evidencia: diff de `Makefile` y PDF.

- [ ] T017 [US4] Escribir `tests/integration/test_guide_pdf.py` (marcado `integration`).
  - Depende de: T015.
  - Cobertura:
    - genera el PDF en `tmp_path` con el script;
    - pypdf: páginas > 10, texto con encabezados clave (60 segundos, 15 minutos, Arquitectura,
      Rúbrica);
    - imágenes del PDF: cuenta XObjects/imágenes y exige un mínimo coherente con la guía;
    - una copia del Markdown con una imagen inexistente falla con código 2;
    - la preflight de Chrome reporta todas las imágenes cargadas.
  - Comprobación: pasa con Chrome local; falla si se rompe una imagen.
  - Evidencia: salida de pytest y PDF de prueba.

- [ ] T018 [US4] Revisar visualmente el PDF generado.
  - Depende de: T016.
  - Comprobación: abrir páginas 1, la de arquitectura y la final; confirmar imágenes y diagrama
    legibles, sin texto cortado.
  - Evidencia: `docs/evidencia/007-aceptacion-integrada-demo/pdf-pagina-1.png`,
    `pdf-pagina-arquitectura.png` y nota de revisión.

- [ ] T019 [US4] Registrar B3 en Git con un commit local, sin push.
  - Depende de: T013–T018.
  - Comprobación: commit con guía, SVG/PNG, script, target y PDF; sin artefactos temporales.
  - Evidencia: hash del commit local.

**Checkpoint B3**: guía y PDF revisados, con imágenes y diagrama visibles.

---

## Fase B4 — Matriz de rúbrica y cierre documental (US4, US5)

**Goal**: matriz de correspondencia con evidencia y límites, pruebas externas separadas y cierre
documental verificable.

**Independent Test**: cada fila de la matriz declara comprobado/parcial/pendiente/futuro con evidencia;
las pruebas externas están documentadas y no ejecutadas.

- [ ] T020 [US4] Añadir la matriz de rúbrica a la guía y a
      `docs/evidencia/007-aceptacion-integrada-demo/matriz-rubrica.md`.
  - Depende de: T014, T012.
  - Filas mínimas: R.6.1 Cr1–Cr4, R.6.2 Cr5–Cr8, RA1/RA2, R.7.1 Cr1–Cr3 y R.7.2 Cr4–Cr6 (de
    `docs/planificacion/00-contexto-inicial.md`).
  - Cada fila: qué exige, evidencia 007, estado (comprobado/parcial/pendiente/futuro) y límite.
  - Comprobación: ninguna fila afirma aprobación académica; las no ejecutadas se marcan pendientes.
  - Evidencia: tabla revisada.

- [ ] T021 [P] [US5] Crear `docs/evidencia/007-aceptacion-integrada-demo/pruebas-externas.md`.
  - Depende de: nada.
  - Contenido:
    - IA real: autorización explícita por corrida, presupuesto aprobado, proveedor/modelo, contenido
      público o ficticio, campos de evidencia y criterio de no-fallback.
    - Telegram real: token fuera del repositorio, chat de prueba acordado, autorización explícita y
      evidencia de un solo envío.
    - Estado: **no ejecutadas**; las claves no autorizan.
  - Comprobación: separa local/real y no declara ninguna ejecución.
  - Evidencia: documento.

- [ ] T022 [US1] Crear `docs/evidencia/007-aceptacion-integrada-demo/README.md`.
  - Depende de: T009, T011, T018, T020, T021.
  - Contenido: comandos, resultados observados, identidad de instancia, método de aislamiento con
    rutas temporales y comprobaciones de archivos/datos (sin `git status`), capturas, duración
    automatizada y humana (si existe, etiquetada), límites y pendientes.
  - Comprobación: distingue ejecutado de previsto; sin secretos; enlaces válidos.
  - Evidencia: documento.

- [ ] T023 [US4] Actualizar `README.md` y `AGENTS.md` con la instancia de demo, `make demo-007*`,
      `make guide-pdf` y el estado real de 007.
  - Depende de: T022.
  - Comprobación: no se declara envío real ni llamada pagada; se describen límites y comandos.
  - Evidencia: diff.

- [ ] T024 [US4] Evaluar y, si corresponde, actualizar `.specify/memory/constitution.md`.
  - Depende de: T023.
  - Regla: añadir una fila de **Parámetro** por la dependencia de desarrollo `markdown-it-py` y el
    mecanismo de instancia de demostración, sin cambiar principios ni versión. Si se concluye que no
    es normativo, registrar la decisión en el handoff.
  - Comprobación: la fila no altera principios; no se inventan aprobaciones del equipo.
  - Evidencia: diff o decisión registrada.

- [ ] T025 [US4] Actualizar `docs/planificacion/007-ultimo-resultado.md` y
      `docs/planificacion/handoff-007.md` con los resultados observados.
  - Depende de: T022–T024.
  - Contenido: bloques, tareas, dependencias, comandos, resultados, capturas, pendientes reales,
    siguiente comando. Diferencia ejecutado de previsto.
  - Comprobación: sin resultados inventados; sin marcar aprobaciones.
  - Evidencia: documentos finales.

- [ ] T026 [US4] Verificación final y commit local de B4, sin push.
  - Depende de: T019, T025.
  - Comandos:
    - `make check`
    - `uv run pytest` de las integraciones afectadas (recorrido, PDF de guía, reglas/entrega citadas)
    - `make guide-pdf`
    - `uv run pre-commit run --all-files`
    - `uv run alembic heads` (sin migraciones nuevas)
  - Comprobación: todo verde; `storage/`/`storage/demo` sin cambios verificados por archivos/datos;
    cero llamadas pagadas y cero envíos reales.
  - Evidencia: salidas y hash del commit local.

**Checkpoint B4**: 007 cerrada documentalmente, con evidencia y pendientes reales.

---

## Test Ownership

| Archivo de prueba | Dueño | Alcance |
|---|---|---|
| `tests/unit/test_demo_007_seed.py` | T006 | Preparación, guardas, contacto, IA y persistencia |
| `tests/acceptance/test_007_demo_journey.py` | T009 | Recorrido integrado sobre instancia temporal |
| `tests/integration/test_guide_pdf.py` | T017 | Exportación de la guía, imágenes y PDF |
| Suites existentes | sin cambios | Qdrant caído, sin coincidencias, revocación, incierto, pendientes, aislamiento |

No se crean otros archivos de prueba. Las suites de 001–006 se reutilizan.

## Dependencies & Execution Order

```text
B1: T001/T002/T003 → T004 → T005 → T006 → T007
B2: T008 → T009 → T010 → T012
    T011 (independiente tras T006) → T012
B3: T013 → T014 → T019
    T013 → T015 → T016 → T018 → T019
    T015 → T017 → T019
B4: T020 (tras T012/T014) ┐
    T021 (independiente)  ├→ T022 → T023 → T024 → T025 → T026 (tras T019)
```

- **B1** bloquea B2, B3 y B4.
- **B2** y **B3** pueden avanzar en paralelo tras B1; T008/T013 no comparten archivos.
- **B4** depende de la evidencia de B2 y de la guía de B3.
- No hay ciclos: cada tarea depende solo de tareas anteriores en el orden indicado.

### Parallel Opportunities

- T001 y T002 (archivos distintos).
- T008 y T013 (CSV vs diagrama).
- T011 puede ejecutarse junto con T008/T009 (solo lee y ejecuta pruebas existentes).
- T020 y T021 (documentos distintos) tras T012.
- Dentro de B1, T001/T002 pueden ir en paralelo con T003; T004–T006 son secuenciales.

## Coverage of Requirements and Success Criteria

| Requisito / criterio | Tareas |
|---|---|
| FR-001–FR-005 (instancia, datos, persistencia) | T003–T006, T022 |
| FR-006–FR-015 (recorrido) | T008–T010 |
| FR-016–FR-019 (generador y consumo) | T003 (IA persistida), T014, T020 |
| FR-020–FR-026 (garantías) | T011, T009 |
| FR-027–FR-031 (guía, PDF, evidencia) | T013–T018, T022 |
| FR-032–FR-034 (pruebas externas) | T021 |
| FR-035–FR-040 (restricciones) | T001–T026 (reglas y comprobaciones) |
| FR-041 (preparación/recorrido/fallos separados) | T003–T005, T011 |
| SC-001 (duración etiquetada) | T009, T022 |
| SC-002 (cero cambios en otras bases) | T006, T022 |
| SC-003 (persistencia) | T006 |
| SC-004 (garantías) | T011, T009 |
| SC-005 (guía y PDF) | T013–T018 |
| SC-006 (matriz) | T020 |
| SC-007 (externas no ejecutadas) | T021 |
| SC-008 (panel de uso) | T014, T020 |
| SC-009 (preparación sin duplicados) | T006 |

## Implementation Strategy

1. **B1 primero**: sin instancia no hay recorrido.
2. **B2 y B3 en paralelo** tras B1; B2 produce evidencia, B3 produce la guía.
3. **B4 al final**: matriz, pruebas externas y cierre con resultados observados.
4. No se amplía el alcance ni se agregan funciones de producto, tablas, migraciones o canales.

## Format Validation

- Todas las tareas usan `- [ ] TNNN` con ID único y sin marcar.
- Las tareas de historia llevan `[US1]`, `[US2]`, `[US4]` o `[US5]`.
- `[P]` solo aparece donde los archivos y las dependencias lo permiten.
- Cada tarea declara archivo o comando, dependencia, comprobación y evidencia.
- Referencias verificadas: rutas de `plan.md`, `research.md`, `contracts/` y `quickstart.md`; sin
  ciclos.
- Total: **26 tareas** (T001–T026) en **4 bloques**.
