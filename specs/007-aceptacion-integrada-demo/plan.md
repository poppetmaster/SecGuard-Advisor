# Implementation Plan: Aceptación integrada y preparación de la demostración

**Branch**: `main` | **Date**: 2026-11-24 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/007-aceptacion-integrada-demo/spec.md`

## Summary

007 no agrega producto: prepara una instancia de demostración aislada y persistente, demuestra el
recorrido completo de 001–006 y actualiza la guía y la matriz de sustentación. La instancia usa
`SECGUARD_STORAGE_DIR=demo-007` y `SECGUARD_INSTANCE_ID=demo007`, con Qdrant namespaced y transporte
de Telegram simulado. La preparación reutiliza `seed_demo`, `ingest_document`,
`ingest_public_corpus_locked` y los servicios de contactos; el recorrido usa las rutas existentes. La
guía se exporta a PDF con `markdown-it-py` (dependencia de desarrollo) y el `render_pdf` local ya usado
por los informes, con un diagrama de arquitectura estático en PNG.

## Technical Context

**Language/Version**: Python 3.14.6, gestionado con `uv`; Node 26.11.1 para recursos ya existentes.

**Primary Dependencies**: FastAPI, Jinja2, HTMX, SQLAlchemy, Alembic, LangChain/LangGraph,
`qdrant-client==1.20.0`, Playwright/Chrome, pypdf y Ruff/pytest. Nueva dependencia **solo de
desarrollo**: `markdown-it-py` para la guía.

**Storage**: SQLite por instancia (`demo-007/secguard.sqlite3`), checkpoints y reportes en la misma
raíz; Qdrant local compartido con colecciones `secguard__demo007__...`; corpus público en
`data/corpus` solo lectura.

**Testing**: pytest (unit, contract, acceptance), Ruff, pre-commit, `make check`; integraciones con
Ollama/Qdrant y Chrome marcadas `integration`.

**Target Platform**: estación de trabajo local (macOS/Linux), un proceso y un worker.

**Project Type**: aplicación web existente + utilidades locales de preparación y documentación.

**Performance Goals**: el recorrido de 15 minutos es un objetivo de presentación; el ensayo humano es
recomendado y no bloqueante. La preparación apunta a menos de 2 minutos en local. Las duraciones
automatizadas y humanas se registran por separado.

**Constraints**: sin llamadas pagadas ni envíos reales; sin detener servicios compartidos; sin
modificar `storage/` ni `storage/demo`; datos públicos o ficticios; 003 suspendida; sin P1–P4 ni
canales nuevos; claves fuera del repositorio.

**Scale/Scope**: una instancia de demo, dos casos (general y de IA), dos documentos ficticios
generales, corpus público verificado, un CSV de cinco filas, un contacto ficticio y una regla con y sin
coincidencias.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principio / restricción | Evaluación | Evidencia |
|---|---|---|
| I. Propósito y alcance | PASS | Demostración y documentación; no remediación ni certificación |
| II–III. Tecnología y monolito modular | PASS | Sin tecnología de runtime nueva; `markdown-it-py` es dependencia de desarrollo |
| IV. Determinismo y acotación | PASS | Preparación idempotente; sin llamadas pagadas ni bucles abiertos |
| V. Estado y procedencia | PASS | SQLite fuente de verdad; Qdrant derivado y namespaced por instancia |
| VI. Privacidad y datos | PASS | Documentos y CSV ficticios; corpus público; sin Qualys privado |
| VII. Evidencia y reproducibilidad | PASS | Comandos, capturas, resultados y límites en `docs/evidencia/007-...` |
| VIII. Revisión humana | PASS | No se automatiza aprobación; citas y revisión siguen igual |
| IX. Pruebas | PASS | Se reutilizan 001–006; se agrega solo preparación, recorrido y PDF |
| X. Límites declarados | PASS | Guía y matriz distinguen comprobado, pendiente y futuro |
| XI. Secretos y trazas | PASS | Claves en `.env`; sin tokens en UI, SQLite ni evidencia |
| XII. Alcance | PASS | 003 suspendida; sin P1–P4 |
| XIII. Frontera de datos | PASS | Sin datos privados a proveedores externos |
| XIV. Acción externa | PASS | Telegram solo con transporte simulado; pruebas reales documentadas y no ejecutadas |
| Prohibiciones | PASS | Sin CDN, sin canales nuevos, sin fallback automático, sin nuevas prioridades |

**Post-diseño**: se re-evaluó tras Phase 1; no hay tablas nuevas, endpoints nuevos ni cambios de
arquitectura. El plan sigue conforme.

## Project Structure

### Documentation (this feature)

```text
specs/007-aceptacion-integrada-demo/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── contracts/
│   └── demo-instance.md
├── quickstart.md
└── checklists/
    └── requirements.md
```

`tasks.md` ya existe; este plan no lo regenera.

### Source Code (repository root)

```text
demo-007/                         # instancia de demo, ignorada por Git (creada en ejecución)
docs/presentacion/
├── Guia_Estudio_y_Demo_SecGuard_Advisor.md
├── Guia_Estudio_y_Demo_SecGuard_Advisor.pdf
├── imagenes/                     # capturas existentes + 14-arquitectura.svg/png + capturas 006/007
└── insumos-demo/                 # documentos ficticios y CSV ya existentes
docs/evidencia/007-aceptacion-integrada-demo/
├── README.md
├── pruebas-externas.md
└── capturas/
scripts/
├── prepare_demo_007.py           # CLI delgado de preparación
├── render_guide.py               # Markdown → HTML → PDF local
└── render_architecture.py        # SVG → PNG del diagrama (si se separa)
src/secguard_advisor/seed/
└── demo_007.py                   # caso general, documentos, contacto y corpus (idempotente)
tests/unit/test_demo_007_seed.py
tests/acceptance/test_007_demo_journey.py
tests/integration/test_guide_pdf.py
Makefile                          # demo-007-prepare, demo-007, demo-007-status, guide-pdf
.gitignore                        # demo-007/
pyproject.toml                    # markdown-it-py en el grupo dev
```

**Structure Decision**: se mantiene el monolito modular. La preparación vive en `seed/` y `scripts/`;
la guía en `docs/presentacion/`; la evidencia en `docs/evidencia/007-...`. No se agregan rutas web ni
tablas.

## Decisiones resueltas por esta planificación

| ID | Decisión | Resultado |
|---|---|---|
| D-01 | Raíz e identificador de la instancia | `demo-007/` + `SECGUARD_INSTANCE_ID=demo007`; marcador `instance.json`; `demo-007/` en `.gitignore` |
| D-02 | Exportación de la guía | `markdown-it-py` (dev) + `scripts/render_guide.py` + `render_pdf` con Chrome local |
| D-03 | Documentos y CSV | Dos documentos generales de `insumos-demo`, corpus público verificado y `hallazgos-demo-ficticios.csv` |
| D-04 | Proveedor y presupuesto para prueba real de IA | Pendiente de autorización; no se ejecuta |
| D-05 | Chat de Telegram de prueba | Pendiente de autorización; no se ejecuta |
| D-06 | Video del guion de 60 s | Opcional; no bloquea la entrega |

## Bloques de trabajo

Cuatro bloques con resultado visible y comprobación concreta; no se fragmentan ajustes menores.

### B1 — Instancia de demostración y preparación reproducible

**Resultado**
- `src/secguard_advisor/seed/demo_007.py` y `scripts/prepare_demo_007.py` con `--validate` (solo
  lectura) e `--init-marker` (primera escritura, antes de Alembic). El target no crea la raíz con
  `mkdir` antes de validar.
- `demo-007-prepare`, `demo-007`, `demo-007-status` en el Makefile; `demo-007/` en `.gitignore`.
- Marcador `instance.json`; guardas contra `storage/`, sus descendientes y bases ajenas; la base 007
  creada por Alembic se acepta.
- Caso general, documentos ficticios, contacto verificado y corpus público.

**Comprobaciones**
- `tests/unit/test_demo_007_seed.py`: idempotencia, separación de casos, contacto elegible, marcador y
  persistencia tras reabrir la base.
- La validación de raíz y marcador ocurre antes de Alembic, de crear la base o de escribir; rechaza
  `storage/`, sus descendientes y bases ajenas.
- El aislamiento se comprueba con rutas temporales y comparación de archivos/tamaños/hashes, **no** con
  `git status`. `demo-007/` no se versiona.
- Ejecutar la preparación dos veces: mismos conteos, sin duplicados.

### B2 — Recorrido integrado y evidencia

**Resultado**
- `tests/acceptance/test_007_demo_journey.py` sobre una instancia temporal (marcador `integration`).
- Capturas del recorrido y duración automatizada registrada.
- Reutilización de las pruebas de Qdrant caído, sin coincidencias, revocación, incierto y pendientes.

**Comprobaciones**
- El recorrido cubre caso, documento, cita, memoria, CSV, `findings_query`, informe/PDF, envío manual,
  regla coincidente y no coincidente, historial y procesamiento de pendientes.
- Sin duplicados de versión, evento o evaluación.
- La duración del test se registra como **automatizada**; el ensayo humano queda como recomendado.

### B3 — Guía base, arquitectura y herramienta de PDF

**Resultado**
- Guía actualizada (sin la matriz de rúbrica) con arquitectura implementada, 60 s, 15 min,
  datos/evidencia/costos y límites.
- `docs/presentacion/imagenes/14-arquitectura.svg` y `.png` (fondo claro) en lugar del bloque Mermaid.
- `scripts/render_guide.py`, `make guide-pdf` y `markdown-it-py` en `dev`.

**Comprobaciones**
- Todas las imágenes referenciadas existen y son relativas.
- `tests/integration/test_guide_pdf.py`: PDF generado, contenido, imagen/diagrama y encabezados clave;
  una imagen rota hace fallar la exportación. Sin umbral artificial de páginas.
- La preflight de Chrome confirma que todas las imágenes cargaron antes de imprimir.
- El PDF definitivo se genera después de la matriz (B4), no aquí.

### B4 — Matriz, PDF final, pruebas externas y cierre documental

**Resultado**
- Matriz breve de problema, datos, evidencia, costos y rúbrica en la guía y en la evidencia, leída de
  la rúbrica original disponible.
- PDF definitivo regenerado y revisado **después** de la matriz y de la última edición de la guía.
- `docs/evidencia/007-aceptacion-integrada-demo/README.md` con comandos, resultados, capturas y límites.
- `pruebas-externas.md` con requisitos de autorización, presupuesto y destinatario.
- `007-ultimo-resultado.md` y `handoff-007.md` actualizados.

**Comprobaciones**
- Cada fila de la matriz declara comprobado, parcial, pendiente o futuro con evidencia o límite.
- El PDF final contiene la matriz y el diagrama; se revisa visualmente y se registran los SHA-256 del
  artefacto revisado y de la guía usada. Si se regenera, se verifica el nuevo PDF y se actualizan
  ambos hashes y la evidencia; no se exige igualdad binaria entre renderizados independientes.
- 0 llamadas pagadas y 0 envíos reales; declarado explícitamente.
- `make check`, `pre-commit` y PDF en verde; migraciones sin cambios.

## Estrategia de pruebas

| Tipo | Archivo | Alcance |
|---|---|---|
| Nueva unidad | `tests/unit/test_demo_007_seed.py` | Preparación idempotente, aislamiento, contacto, persistencia |
| Nueva aceptación | `tests/acceptance/test_007_demo_journey.py` | Recorrido integrado sobre instancia temporal (integration) |
| Nueva integración | `tests/integration/test_guide_pdf.py` | Exportación de guía con imágenes (integration) |
| Reutilizadas | `test_qdrant_availability`, `test_rule_no_matches`, `test_delivery_recovery`, `test_rule_revalidation`, `test_rule_recovery_operational`, `test_cross_mode_delivery`, `test_report_isolation` | Garantías de fallo, sin repetir suites completas |

No se duplican pruebas de 001–006. `make check` sigue siendo la verificación rápida; las integraciones
se ejecutan aparte.

## Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Ollama o Qdrant no disponibles durante la preparación | Falla con mensaje claro; el recorrido es integration y no bloquea `make check` |
| Ruta equivocada y escritura en `storage/` | Guardas por ruta resuelta y marcador de instancia |
| Corpus ausente | La preparación sale con código 2 e indica `make corpus`; no descarga sola |
| Contacto sin código visible | Se aprovisiona en la preparación; no se exponen códigos ni se agrega UI insegura |
| PDF sin diagrama | Diagrama estático PNG/SVG y validación de imágenes en el script |
| Medición humana presentada como automática | Registro separado y etiquetado |
| Duplicados por repetir preparación/recorrido | Idempotencia por título, hash, chat y claves existentes |

## Fuera de alcance

- Cambios de producto, tablas, migraciones, rutas o canales.
- Pruebas reales con proveedores o Telegram, aunque existan claves.
- 003, P1–P4, correo, WhatsApp, nuevos proveedores.
- Publicación del repositorio o del PDF fuera del equipo.
- Declarar aprobación académica.

## Criterios de salida de la implementación (para tasks)

1. `make demo-007-prepare` es idempotente y no toca otras bases.
2. El recorrido integrado pasa sobre una instancia temporal y no duplica entregas.
3. La guía exporta a PDF con imágenes y diagrama legibles.
4. La matriz y las pruebas externas distinguen comprobado, pendiente y futuro.
5. `make check`, `pre-commit` y las integraciones afectadas en verde; sin envíos reales.
