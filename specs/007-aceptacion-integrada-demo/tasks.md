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

- [X] T001 [P] [US1] Añadir `demo-007/` a `.gitignore`.
  - Depende de: nada.
  - Comprobación: `git check-ignore demo-007/x` devuelve la ruta y `git check-ignore storage/x` sigue devolviendo la ruta; no se modifica la línea `storage/`.
  - Evidencia: diff de `.gitignore`.

- [X] T002 [P] [US1] Añadir `markdown-it-py` al grupo `dev` de `pyproject.toml` y actualizar `uv.lock`
      con `uv lock`.
  - Depende de: nada.
  - Comprobación: `uv sync --locked` y `uv run python -c "import markdown_it"` funcionan; no se agrega
    como dependencia de runtime.
  - Evidencia: diff de `pyproject.toml` y `uv.lock`.

- [X] T003 [US1] Implementar `src/secguard_advisor/seed/demo_007.py` con tres funciones separadas:
      `validate_root` (solo lectura), `init_marker` (primera escritura, tras validar) y
      `prepare_demo_007` (datos).
  - Depende de: nada.
  - Reglas concretas:
    - `validate_root` resuelve la ruta real y **rechaza** `storage/`, cualquier descendiente de
      `storage/`, `storage/demo`, una raíz no vacía sin marcador 007 válido y un marcador con otro
      `instance_id`. No crea directorios ni archivos.
    - `init_marker` valida primero y, solo entonces, crea la raíz y `instance.json` con
      `feature="007"`, `instance_id`, `created_at` y `schema_revision`. Si el marcador ya existe y es
      válido, no escribe. Es la **primera** escritura permitida y ocurre antes de Alembic.
    - `prepare_demo_007` revalida, exige el marcador y acepta una base 007 creada por Alembic; no
      rechaza la base recién migrada. Rechaza raíces ajenas sin escribir.
    - El contacto se aprovisiona **solo** si `instance_id` empieza con `demo007` (incluye sufijos de
      prueba) y `telegram_transport == "stub"`; nunca desde formularios ni instancias normales.
    - Persiste la configuración de IA de la instancia con el servicio existente: proveedor `ollama`,
      modelo local vigente (`qwen3.5:9b`) y límites no secretos. No hereda DeepSeek/Anthropic ni
      modifica la configuración de otras instancias.
    - Reutiliza `seed_demo`, `ingest_document` (scope `case:<id>`, origen `case_evidence`),
      `create_contact`, `set_consent`, `set_active`, `authorize_case` y `save_configuration`.
  - Comprobación: `validate_root` no escribe; `init_marker` escribe el marcador solo tras validar; una
    raíz temporal con base 007 y marcador es aceptada por `prepare_demo_007`; una raíz ajena no se
    toca.
  - Evidencia: revisión de código y pruebas de T006.

- [X] T004 [US1] Implementar `scripts/prepare_demo_007.py` con `--validate`, `--init-marker`,
      preparación y `--status`.
  - Depende de: T003.
  - Reglas concretas:
    - `--validate` es estrictamente de solo lectura: valida raíz e identidad, informa si la raíz es
      nueva o existente y no ejecuta Alembic, no crea base, no crea directorios ni marcador.
    - `--init-marker` valida primero y, solo si la raíz está autorizada, crea el marcador; no-op con
      marcador válido; nunca escribe en `storage/`, sus descendientes ni raíces ajenas.
    - La preparación valida, exige el marcador, ejecuta seed/documentos/contacto/corpus y acepta la
      base creada por Alembic. No vuelve a inicializar el marcador.
    - `--status` es solo lectura: ruta, `instance_id`, marcador y conteos; no prepara ni envía.
    - Códigos: 0 correcto; 2 falta esquema/corpus; 3 lock ocupado; 4 raíz o marcador inválidos.
  - Comprobación: `--validate` sobre una raíz nueva o sobre `storage/demo` simulada no crea archivos;
    `--init-marker` escribe solo tras validar; tras simular una base creada por Alembic, la
    preparación la acepta.
  - Evidencia: salida de comandos y pruebas de T006.

- [X] T005 [US1] Añadir `demo-007-prepare`, `demo-007` y `demo-007-status` a `Makefile`.
  - Depende de: T004.
  - Reglas concretas:
    - Orden obligatorio: `--validate` (solo lectura) → `--init-marker` (primera escritura) →
      `alembic upgrade head` → preparación completa.
    - **Sin `mkdir -p` previo**: la raíz la crea `--init-marker` después de validar. No debe existir
      ninguna escritura antes de `--validate`.
    - Variables explícitas en cada comando:
      `SECGUARD_STORAGE_DIR="$(CURDIR)/demo-007"`,
      `SECGUARD_INSTANCE_ID=demo007`,
      `SECGUARD_TELEGRAM_TRANSPORT=stub`,
      `SECGUARD_GENERATION_PROVIDER=ollama`,
      `SECGUARD_GENERATION_MODEL=qwen3.5:9b`.
    - `demo-007` arranca en `127.0.0.1:8001`; no reutiliza el puerto de `make demo`.
    - `demo-007-status` no escribe ni envía.
  - Comprobación: `make -n demo-007-prepare` muestra `--validate` antes de cualquier creación, no
    contiene `mkdir` previo, respeta el orden y las variables, y no referencia `storage/demo`.
  - Evidencia: diff de `Makefile`.

- [X] T006 [US1] Escribir `tests/unit/test_demo_007_seed.py`.
  - Depende de: T003, T004.
  - Cobertura:
    - idempotencia: dos preparaciones con los mismos conteos y sin duplicados;
    - `--validate` de solo lectura: no crea directorios, marcador ni base;
    - `--init-marker`: escribe solo tras validar; no-op con marcador válido; rechaza raíz ajena;
    - secuencia de raíz nueva: `--validate` → `--init-marker` → base simulada de Alembic → preparación
      aceptada (no se rechaza la base recién creada);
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

- [X] T007 [US1] Registrar B1 en Git con un commit local, sin push.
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

- [X] T008 [P] [US1] Añadir los CSV ficticios de coincidencia y no coincidencia y documentarlos en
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

- [X] T009 [US1] Escribir `tests/acceptance/test_007_demo_journey.py` (marcado `integration`).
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
       duplicados;
    10. **reinicio/persistencia**: cerrar la app/engine, reabrir la misma raíz y verificar que
        persisten caso, documentos y fragmentos, conversación (mensajes/checkpoints), importaciones
        confirmadas, versiones de informe y PDF, contactos, reglas, eventos y evaluaciones, con los
        mismos identificadores y conteos.
  - Reglas: sin llamadas pagadas ni envíos reales; no se modifica el comportamiento del producto; se
    registra la duración del test como **automatizada**.
  - Comprobación: el test pasa con Ollama/Qdrant locales; versiones, eventos e intentos no se duplican;
    el caso de IA no se mezcla; SC-003 queda acreditado por T006 + T009.
  - Evidencia: salida de pytest y duración automatizada.

- [X] T010 [US1] Añadir `scripts/capture_demo_007.py` y capturar la evidencia visual.
  - Depende de: T009.
  - Cobertura: caso, documentos, cita, seguimiento, vista previa del CSV, tabla de vulnerabilidades,
    informe, página del PDF, historial manual, reglas activa/omitida y evaluaciones.
  - Reglas: Playwright local contra la instancia de prueba; sin códigos, tokens ni chats completos;
    rutas relativas en la guía y capturas en `docs/evidencia/007-aceptacion-integrada-demo/capturas/`.
  - Comprobación: cada PNG existe, tiene tamaño > 0 y no contiene texto secreto.
  - Evidencia: capturas y revisión visual breve.

- [X] T011 [P] [US2] Ejecutar y registrar las garantías y las comprobaciones de interfaz de IA con
      cobertura existente (también cubre US3).
  - Depende de: T006 (instancia lista); no depende de B2.
  - Comandos de garantías:
    - `uv run pytest tests/integration/test_qdrant_availability.py -q`
    - `uv run pytest tests/unit/test_rule_no_matches.py -q`
    - `uv run pytest tests/unit/test_delivery_recovery.py tests/unit/test_rule_revalidation.py -q`
    - `uv run pytest tests/unit/test_rule_recovery_operational.py tests/unit/test_cross_mode_delivery.py -q`
    - `uv run pytest tests/contract/test_report_isolation.py -q`
  - Comandos de interfaz de IA (US3):
    - `uv run pytest tests/contract/test_ai_settings_routes.py tests/contract/test_ai_usage_routes.py -q`
    - `uv run pytest tests/unit/test_ai_usage_queries.py tests/unit/test_provider_usage_persistence.py -q`
    - Si el test existente de configuración no afirma «Claude — Anthropic», agregar **una** aserción en
      `tests/contract/test_ai_settings_routes.py`; no crear un archivo nuevo.
  - Reglas: no detener el Qdrant compartido; no usar formularios para provocar fallos; el resultado
    incierto se simula con el transporte doble; un GET de `/settings/ai` o `/settings/ai/usage` no
    invoca modelos.
  - Comprobación: se ven Ollama, DeepSeek y Claude; el panel muestra proveedor, modelo, solicitudes,
    tokens, latencia y costo cuando hay evidencia, y marca lo no disponible; no aparece ninguna clave;
    todas las pruebas pasan y se registra el resultado.
  - Evidencia: salidas de pytest, captura de las dos páginas de IA si se agrega al recorrido y
    consolidación en T022.

- [X] T012 [US1] Registrar B2 en Git con un commit local, sin push.
  - Depende de: T008–T011.
  - Comprobación: commit con CSV, test de recorrido, script de captura y capturas; sin artefactos
    temporales ni `storage/`.
  - Evidencia: hash del commit local.

**Checkpoint B2**: recorrido completo reproducible y garantías demostradas sin duplicados.

---

## Fase B3 — Guía base, arquitectura y herramienta de PDF (US4)

**Goal**: guía base actualizada con arquitectura real, imágenes relativas y guiones; diagrama como
imagen, no Mermaid; herramienta de exportación lista. El PDF final se exporta y revisa en B4.

**Independent Test**: `make guide-pdf` genera un PDF temporal con todas las imágenes cargadas y el
diagrama legible; la guía no contiene Mermaid. El PDF definitivo se genera después de la matriz (T020).

- [X] T013 [P] [US4] Crear `docs/presentacion/imagenes/14-arquitectura.svg` y su PNG
      `14-arquitectura.png` con `scripts/render_architecture.py` (Chrome local, 2x).
  - Depende de: nada.
  - Contenido: navegador/HTMX, FastAPI/Jinja, SQLite, Qdrant, Ollama (`qwen3.5:9b` y
    `embeddinggemma`), LangGraph, `findings_query`, notificaciones/reglas/eventos y evidencia/LangSmith
    opcional; fondo claro para impresión.
  - Comprobación: PNG existe, dimensiones legibles, sin fondo oscuro; revisión visual.
  - Evidencia: SVG, PNG y nota de revisión.

- [X] T014 [US4] Actualizar `docs/presentacion/Guia_Estudio_y_Demo_SecGuard_Advisor.md`
      (contenido general, sin la matriz de rúbrica; la matriz se agrega en T019).
  - Depende de: T008, T013.
  - Contenido mínimo:
    - estado real de 001–006 y de 007;
    - instancia `demo-007`, comandos y puerto 8001;
    - recorrido de 15 minutos con las importaciones/reglas de T008;
    - guion de 60 segundos;
    - arquitectura con `imagenes/14-arquitectura.png` (sin Mermaid);
    - problema, datos, evidencia y costos;
    - evidencia parcial de 005 (Ollama 6/10, DeepSeek 6/9, Anthropic 4/9; S08 bloqueado) y pruebas
      externas nuevas no ejecutadas;
    - límites y pendientes reales.
  - Comprobación: no queda bloque ```mermaid```; todas las imágenes son relativas y existen; las
    secciones de 60 s/15 min están presentes. La matriz no se exige en esta tarea.
  - Evidencia: diff y lista de imágenes resueltas.

- [X] T015 [US4] Implementar `scripts/render_guide.py`.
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

- [X] T016 [US4] Añadir `guide-pdf` al `Makefile`.
  - Depende de: T015.
  - Comprobación: `make -n guide-pdf` muestra el comando; la ejecución definitiva se hace en T020.
  - Evidencia: diff de `Makefile`.

- [X] T017 [US4] Escribir `tests/integration/test_guide_pdf.py` (marcado `integration`).
  - Depende de: T014, T015.
  - Cobertura:
    - genera el PDF en `tmp_path` con el script;
    - pypdf: el PDF tiene contenido y encabezados clave (60 segundos, 15 minutos, Arquitectura); no
      se impone un número mínimo de páginas;
    - todas las referencias `![...]` del Markdown existen y la preflight de Chrome reporta
      `img.complete && img.naturalWidth > 0` para todas;
    - el PDF contiene al menos una imagen/diagrama renderizado y texto visible;
    - una copia del Markdown con una imagen inexistente falla con código 2.
  - Comprobación: pasa con Chrome local; falla si se rompe una imagen o falta contenido.
  - Evidencia: salida de pytest y PDF de prueba.

- [X] T018 [US4] Registrar B3 en Git con un commit local, sin push.
  - Depende de: T013–T017.
  - Comprobación: commit con guía (sin matriz), SVG/PNG, script, target y prueba; sin artefactos
    temporales ni un PDF presentado como final.
  - Evidencia: hash del commit local.

**Checkpoint B3**: guía base, diagrama y herramienta de PDF listos; la exportación definitiva queda
para B4, después de la matriz.

---

## Fase B4 — Matriz de rúbrica y cierre documental (US4, US5)

**Goal**: matriz de correspondencia con evidencia y límites, pruebas externas separadas, PDF final
revisado y cierre documental verificable.

**Independent Test**: cada fila de la matriz declara comprobado/parcial/pendiente/futuro con evidencia;
las pruebas externas están documentadas y no ejecutadas; el PDF final se genera y revisa después de la
última edición de la guía.

- [X] T019 [US4] Añadir la matriz de rúbrica a la guía y a
      `docs/evidencia/007-aceptacion-integrada-demo/matriz-rubrica.md`.
  - Depende de: T012, T014, T018.
  - Fuente normativa: `docs/referencias/02-Rubrica_PAIII_2026.xlsx`, hoja `Rubrica`; usar
    `docs/planificacion/00-contexto-inicial.md` solo como apoyo. Leer la hoja con un comando local de
    solo lectura (`python -c` con `zipfile`/`xml.etree` sobre el xlsx) y dejar constancia de la hoja y
    las celdas leídas; no se agrega una dependencia nueva. Conservar la columna «Resultado
    aprendizaje».
  - Filas mínimas: R.6.1 (Cr1–Cr4), R.6.2 (Cr5–Cr8), RA1, RA2, R.7.1 (Cr1–Cr3) y R.7.2 (Cr4–Cr6).
  - Cada fila: resultado de aprendizaje, qué exige, evidencia 007, estado
    (comprobado/parcial/pendiente/futuro) y límite. Los descriptores de nivel de la rúbrica se citan
    como referencia; no se afirma haber alcanzado el nivel 4.
  - Comprobación: los identificadores y textos de resultado de aprendizaje coinciden con la hoja
    `Rubrica`; ninguna fila afirma aprobación académica; las no ejecutadas se marcan pendientes.
  - Evidencia: tabla revisada y nota de la fuente.

- [X] T020 [US4] Exportar el PDF definitivo y revisar visualmente después de la matriz.
  - Depende de: T016, T019.
  - Comandos: `make guide-pdf`; comprobar la preflight de imágenes y el PDF generado.
  - Revisión: páginas 1, la de arquitectura y la de la matriz; confirmar imágenes y diagrama legibles,
    sin texto cortado ni páginas vacías. Registrar el hash del PDF final.
  - Comprobación: el PDF contiene la matriz y el diagrama; se registra el SHA-256 del PDF como
    identidad del artefacto final efectivamente revisado (no como promesa de reproducibilidad binaria)
    y el SHA-256 de la guía Markdown usada. No se acepta como evidencia un PDF anterior a T019.
  - Evidencia: `docs/evidencia/007-aceptacion-integrada-demo/pdf-pagina-1.png`,
    `pdf-pagina-arquitectura.png`, `pdf-pagina-matriz.png`, hash del PDF y hash de la guía.

- [X] T021 [P] [US5] Crear `docs/evidencia/007-aceptacion-integrada-demo/pruebas-externas.md`.
  - Depende de: nada.
  - Contenido:
    - IA real: autorización explícita por corrida, presupuesto aprobado, proveedor/modelo, contenido
      público o ficticio, campos de evidencia y criterio de no-fallback.
    - Telegram real: token fuera del repositorio, chat de prueba acordado, autorización explícita y
      evidencia de un solo envío.
    - Estado: **no ejecutadas**; las claves no autorizan.
  - Comprobación: separa local/real y no declara ninguna ejecución.
  - Evidencia: documento.

- [X] T022 [US1] Crear `docs/evidencia/007-aceptacion-integrada-demo/README.md`.
  - Depende de: T009, T011, T019, T020, T021.
  - Contenido: comandos, resultados observados, identidad de instancia, método de aislamiento con
    rutas temporales y comprobaciones de archivos/datos (sin `git status`), capturas, duración
    automatizada y humana (si existe, etiquetada), límites y pendientes. Enlaza el PDF final revisado
    en T020 y registra el SHA-256 del PDF y de la guía usada; si se regenera, actualiza ambos hashes
    y la evidencia.
  - Comprobación: distingue ejecutado de previsto; sin secretos; enlaces válidos.
  - Evidencia: documento.

- [X] T023 [US4] Actualizar `README.md` y `AGENTS.md` con la instancia de demo, `make demo-007*`,
      `make guide-pdf` y el estado real de 007.
  - Depende de: T022.
  - Comprobación: no se declara envío real ni llamada pagada; se describen límites y comandos.
  - Evidencia: diff.

- [X] T024 [US4] Evaluar y, si corresponde, actualizar `.specify/memory/constitution.md`.
  - Depende de: T023.
  - Regla: añadir una fila de **Parámetro** por la dependencia de desarrollo `markdown-it-py` y el
    mecanismo de instancia de demostración, sin cambiar principios ni versión. Si se concluye que no
    es normativo, registrar la decisión en el handoff.
  - Comprobación: la fila no altera principios; no se inventan aprobaciones del equipo.
  - Evidencia: diff o decisión registrada.

- [X] T025 [US4] Actualizar `docs/planificacion/007-ultimo-resultado.md` y
      `docs/planificacion/handoff-007.md` con los resultados observados.
  - Depende de: T022–T024.
  - Contenido: bloques, tareas, dependencias, comandos, resultados, capturas, pendientes reales,
    siguiente comando. Diferencia ejecutado de previsto.
  - Comprobación: sin resultados inventados; sin marcar aprobaciones.
  - Evidencia: documentos finales.

- [X] T026 [US4] Verificación final y commit local de B4, sin push.
  - Depende de: T018, T020, T025.
  - Comandos:
    - `make check`
    - `uv run pytest` de las integraciones afectadas (recorrido, PDF de guía, reglas/entrega citadas)
    - verificar que el SHA-256 de la guía coincide con el registrado en T020 y que el SHA-256 del PDF
      existente coincide con el suyo; si nada cambió, no es necesario regenerarlo
    - si se regenera el PDF, tratarlo como artefacto nuevo: repetir contenido, imágenes y revisión
      visual (si cambió la guía) y actualizar hash y evidencia antes del commit
    - `uv run pre-commit run --all-files`
    - `uv run alembic heads` (sin migraciones nuevas)
  - Comprobación: todo verde; el PDF final revisado es el artefacto identificado por el hash
    registrado; si hubo regeneración, la nueva evidencia cubre el nuevo PDF. No se exige igualdad
    binaria entre dos renderizados independientes. `storage/`/`storage/demo` sin cambios verificados
    por archivos/datos; cero llamadas pagadas y cero envíos reales.
  - Evidencia: salidas, hash del artefacto revisado (y nuevo hash si se regeneró) y commit local.

**Checkpoint B4**: 007 cerrada documentalmente, con matriz, PDF final revisado y pendientes reales.

---

## Ejecución observada (2026-11-24)

| Bloque | Tareas | Resultado observado | Evidencia |
|---|---|---|---|
| B1 | T001–T007 | Instancia real preparada y segunda ejecución idempotente; unit `test_demo_007_seed.py` **5 passed**; guardas y contacto verificados | `docs/evidencia/007-aceptacion-integrada-demo/README.md`; commit `f18d9eb` |
| B2 | T008–T012 | Recorrido `test_007_demo_journey.py` **1 passed (202.84 s, automatizado)**; garantías y panel de IA **50 passed**; 9 capturas | `capturas/`; commit `f18d9eb` |
| B3 | T013–T018 | Diagrama SVG/PNG; guía de 9 páginas con 10 imágenes; PDF **2 passed**; revisión visual de páginas 1, 7 y 8 | PDF SHA-256 `ebba4050…`; guía SHA-256 `2223a291…`; commit `f18d9eb` |
| B4 | T019–T026 | Matriz desde la rúbrica original; pruebas externas no ejecutadas; `make check` **900 passed, 48 deselected**; pre-commit verde; sin migraciones nuevas | Este commit de cierre; `docs/evidencia/007-aceptacion-integrada-demo/` |

- No se ejecutaron envíos reales de Telegram ni llamadas pagadas.
- La duración del recorrido es automatizada; el ensayo humano es recomendado y no bloqueante.
- `demo-007/` permanece fuera de Git; `storage/` y `storage/demo` no se modificaron.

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
B3: T013 → T014 → T017 → T018
    T013 → T015 → T016
    T015 → T017
B4: T019 (T012, T014, T018) → T020 (T016, T019)
    T020 → T022; T021 → T022
    T022 → T023 → T024 → T025 → T026
    T018, T020, T025 → T026
```

- **B1** bloquea B2, B3 y B4.
- **B2** y **B3** pueden avanzar en paralelo tras B1; T008/T013 no comparten archivos.
- **B4** depende de la evidencia de B2 y de la guía de B3.
- No hay ciclos: cada tarea depende solo de tareas anteriores en el orden indicado.

### Parallel Opportunities

- T001 y T002 (archivos distintos).
- T008 y T013 (CSV vs diagrama).
- T011 puede ejecutarse junto con T008/T009 (solo lee y ejecuta pruebas existentes).
- T019 (matriz) y T021 (pruebas externas) pueden ir en paralelo tras T018/T012; T020 depende de T019.
- Dentro de B1, T001/T002 pueden ir en paralelo con T003; T004–T006 son secuenciales.

## Coverage of Requirements and Success Criteria

| Requisito / criterio | Tareas |
|---|---|
| FR-001–FR-005 (instancia, datos, persistencia) | T003–T006, T022 |
| FR-006–FR-015 (recorrido) | T008–T010 |
| FR-016–FR-019 (generador y consumo) | T003 (IA persistida), T011 (interfaz), T014, T019 |
| FR-020–FR-026 (garantías) | T009, T011 |
| FR-027–FR-031 (guía, PDF, evidencia) | T013–T020, T022 |
| FR-032–FR-034 (pruebas externas) | T021 |
| FR-035 (003 suspendida, sin P1–P4) | T014, T019, T023 |
| FR-036 (sin correo, WhatsApp ni canales nuevos) | T014, T021, T023 |
| FR-037 (sin Qualys privado a servicios externos) | T014, T021, T023 |
| FR-038 (validaciones humanas de 001 no bloqueantes) | T014, T019, T022 |
| FR-039 (reutilizar informes, gráficas, contactos, reglas y panel) | T003, T008, T014, T022 |
| FR-040 (sin pruebas ni funciones redundantes) | T006, T009, T011, T017, T022 |
| FR-041 (preparación/recorrido/fallos separados) | T003–T005, T011 |
| FR-042 (aislamiento sin `git status`) | T003, T004, T006, T022 |
| FR-043 (contacto solo 007 + stub) | T003, T006 |
| FR-044 (imágenes cargadas y PDF visible) | T015, T017, T020 |
| SC-001 (duración etiquetada) | T009, T022 |
| SC-002 (cero cambios en otras bases) | T006, T022 |
| SC-003 (persistencia completa) | T006, T009 |
| SC-004 (garantías) | T009, T011 |
| SC-005 (guía y PDF final) | T013–T020, T022 |
| SC-006 (matriz) | T019 |
| SC-007 (externas no ejecutadas) | T021 |
| SC-008 (panel de uso) | T011, T014, T019 |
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
- Total: **26 tareas** (T001–T026) en **4 bloques**; T018–T020 reordenadas para que el PDF final siga a la matriz.
