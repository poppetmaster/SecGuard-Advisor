# Handoff — 007 Aceptación integrada y preparación de la demostración

**Fecha**: 2026-11-24  
**Estado**: especificación, checklist, plan y `tasks.md` completos. No hay código implementado.  
**Siguiente comando**: `/speckit.analyze` para 007.

## 1. Artefactos

| Artefacto | Ruta |
|---|---|
| Especificación | `specs/007-aceptacion-integrada-demo/spec.md` |
| Checklist | `specs/007-aceptacion-integrada-demo/checklists/requirements.md` |
| Plan | `specs/007-aceptacion-integrada-demo/plan.md` |
| Investigación | `specs/007-aceptacion-integrada-demo/research.md` |
| Modelo de datos | `specs/007-aceptacion-integrada-demo/data-model.md` |
| Contrato de instancia y guía | `specs/007-aceptacion-integrada-demo/contracts/demo-instance.md` |
| Quickstart | `specs/007-aceptacion-integrada-demo/quickstart.md` |
| Último resultado | `docs/planificacion/007-ultimo-resultado.md` |
| Tareas | `specs/007-aceptacion-integrada-demo/tasks.md` |
| Handoff | `docs/planificacion/handoff-007.md` |

## 2. Decisiones del plan

- **Instancia**: `demo-007/` con `SECGUARD_INSTANCE_ID=demo007`, marcador `instance.json`, Qdrant
  namespaced y transporte simulado. `demo-007/` se ignora en Git. Guardas contra `storage/` y
  `storage/demo`.
- **Preparación**: `src/secguard_advisor/seed/demo_007.py` + `scripts/prepare_demo_007.py`; reutiliza
  `seed_demo`, `ingest_document`, `ingest_public_corpus_locked` y contactos. El CSV se importa en el
  recorrido, no en la preparación.
- **Contacto**: se aprovisiona verificado y consentido en la base ficticia; no se muestran códigos ni
  se agrega un mecanismo inseguro al producto.
- **Guía a PDF**: `markdown-it-py` (dev) + `scripts/render_guide.py` + `render_pdf` con Chrome local.
- **Diagrama**: SVG/PNG estático `docs/presentacion/imagenes/14-arquitectura.{svg,png}`; se elimina el
  bloque Mermaid de la guía. No se supone renderizado Mermaid.
- **Fallos**: pruebas técnicas con probes/clientes aislados; no se detiene Qdrant compartido ni se
  agregan controles de producto.
- **Sin tablas ni migraciones nuevas**.

## 3. Bloques y tareas

| Bloque | Tareas | Resultado |
|---|---|---|
| B1 | T001–T007 | Instancia `demo-007`, seed idempotente, contacto, guardas, Makefile, `.gitignore` |
| B2 | T008–T012 | Recorrido integrado, capturas y duración automatizada; pruebas de fallo reutilizadas |
| B3 | T013–T019 | Guía actualizada, diagrama estático, script de PDF y `make guide-pdf` |
| B4 | T020–T026 | Matriz de rúbrica, pruebas externas, evidencia y cierre documental |

Total: **26 tareas**. B1 bloquea B2/B3/B4; B2 y B3 son paralelos tras B1; B4 depende de ambos. Sin
ciclos.

Precisiones incorporadas en las tareas: validación de raíz/marcador antes de Alembic y sin `git status`
como prueba; Ollama + modelo local + Telegram `stub` persistidos; importaciones #1/#2/#3 y reglas
R1/R2 concretas; contacto solo en 007+stub; preflight de imágenes en Chrome; duración y evidencia 005
separadas.

## 4. Pruebas previstas

- Nueva unidad: `tests/unit/test_demo_007_seed.py` (idempotencia, aislamiento, contacto, persistencia).
- Nueva aceptación: `tests/acceptance/test_007_demo_journey.py` (integration).
- Nueva integración: `tests/integration/test_guide_pdf.py` (integration).
- Reutilizadas: Qdrant caído, sin coincidencias, revocación, incierto y pendientes, aislamiento.
- `make check`, `pre-commit` y migraciones sin cambios.

## 5. Precisiones que no deben perderse

- El recorrido de 15 minutos es un objetivo de presentación; el ensayo humano es recomendado y **no**
  bloqueante. Registrar duraciones humanas y automatizadas por separado.
- Conservar la evidencia de proveedores de 005 (Ollama 6/10, DeepSeek 6/9, Anthropic 4/9; S08
  bloqueado en externos) como parcial; no afirmar que nunca se probaron proveedores.
- Preparación por comandos, recorrido por interfaz y pruebas de fallo son cosas distintas.
- 003 suspendida; sin P1–P4, canales nuevos, proveedores nuevos ni cambios de arquitectura.
- Claves fuera del repositorio; sin llamadas pagadas ni envíos reales.

## 6. Verificaciones ejecutadas en esta fase

- Corpus manifiesto/originales presentes; insumos e imágenes presentes.
- Node disponible; Playwright importable; `check_pdf_runtime.py` → `PDF runtime OK (chrome, 9130
  bytes)`.
- Qdrant `/readyz` responde 200.
- `markdown-it-py` no instalado (se agrega en la implementación); `pandoc` no disponible.

No se ejecutaron preparación, recorrido, exportación de guía, pruebas nuevas ni `make check`.

En la generación de tareas se verificaron cobertura FR/SC, referencias a archivos existentes y
ausencia de ciclos en el grafo de dependencias; no se marcó ninguna tarea como completada.

## 7. Pruebas externas (documentadas, no ejecutadas)

- **IA real**: autorización por corrida, presupuesto aprobado, contenido público o ficticio, registro
  de proveedor/modelo/tokens/latencia/costo.
- **Telegram real**: token fuera del repositorio, chat de prueba acordado, autorización explícita.
- La existencia de claves no autoriza nada. Documento previsto:
  `docs/evidencia/007-aceptacion-integrada-demo/pruebas-externas.md`.

## 8. Cómo continuar

1. Ejecutar `/speckit.tasks` para generar `tasks.md`.
2. Implementar B1–B4 respetando el plan.
3. No repetir suites de 001–006; agregar solo la cobertura indicada.
4. Cerrar con `make check`, `pre-commit`, exportación de guía y evidencia en
   `docs/evidencia/007-aceptacion-integrada-demo/`.
