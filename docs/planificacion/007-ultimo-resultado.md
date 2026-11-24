# 007 — Último resultado (tareas generadas)

**Fecha**: 2026-11-24  
**Estado**: especificación, checklist, plan, investigación, modelo de datos, contrato, quickstart y
`tasks.md` completos. **No** se implementó código, no se preparó la instancia y no se ejecutaron
pruebas de aceptación, exportación de la guía ni pruebas externas.

## 1. Objetivo

Demostrar el recorrido completo de 001–006 sobre una instancia separada y persistente, reunir
evidencia y actualizar la guía y la matriz de sustentación. 007 no agrega producto.

## 2. Artefactos de la funcionalidad

| Artefacto | Ruta | Estado |
|---|---|---|
| Especificación | `specs/007-aceptacion-integrada-demo/spec.md` | Draft, con las tres precisiones aplicadas |
| Checklist | `specs/007-aceptacion-integrada-demo/checklists/requirements.md` | 37/37 revisadas |
| Plan | `specs/007-aceptacion-integrada-demo/plan.md` | Completo |
| Investigación | `specs/007-aceptacion-integrada-demo/research.md` | 12 decisiones resueltas |
| Modelo de datos | `specs/007-aceptacion-integrada-demo/data-model.md` | Sin tablas ni migraciones nuevas |
| Contrato de instancia | `specs/007-aceptacion-integrada-demo/contracts/demo-instance.md` | Comandos, guardas y salidas |
| Quickstart | `specs/007-aceptacion-integrada-demo/quickstart.md` | Preparación, recorrido, fallos y PDF |
| Último resultado | `docs/planificacion/007-ultimo-resultado.md` | Este documento |
| Handoff | `docs/planificacion/handoff-007.md` | Redactado |
| Tareas | `specs/007-aceptacion-integrada-demo/tasks.md` | 26 tareas en 4 bloques |

## 3. Precisiones documentales resueltas

1. **Duración**: el recorrido de 15 minutos es un objetivo de presentación. El ensayo humano es
   recomendado y no bloqueante; las duraciones humanas y automatizadas se registran por separado y
   etiquetadas (SC-001).
2. **Evidencia 005**: se conserva la evaluación del 2026-11-23 (Ollama 6/10, DeepSeek 6/9,
   Anthropic 4/9; S08 bloqueado en externos) como evidencia parcial. No se afirma que nunca se
   probaron proveedores. La aceptación externa sigue pendiente y 007 no autoriza pruebas nuevas
   (FR-019, SC-008).
3. **Separación de actividades**: preparación por comandos, recorrido normal por interfaz y pruebas
   técnicas de fallo quedan separados. No se agregan controles de producto para provocar caídas o
   estados inciertos; las pruebas de indisponibilidad usan infraestructura aislada (FR-015, FR-041).

## 4. Decisiones

| ID | Decisión | Estado |
|---|---|---|
| D-01 | Instancia `demo-007/` + `SECGUARD_INSTANCE_ID=demo007` + marcador `instance.json`; `demo-007/` ignorado por Git | Resuelta en el plan |
| D-02 | Guía a PDF con `markdown-it-py` (dev) y `render_pdf` de Chrome local | Resuelta en el plan |
| D-03 | Dos documentos generales de `insumos-demo`, corpus público verificado y CSV ficticio | Resuelta en el plan |
| D-04 | Proveedor y presupuesto para prueba real de IA | Pendiente de autorización |
| D-05 | Chat de Telegram de prueba y envío real | Pendiente de autorización |
| D-06 | Video del guion de 60 s | Opcional, no bloqueante |

## 4.1 Tareas generadas

- **Total**: 26 tareas (T001–T026) en 4 bloques.
- **B1 Instancia y preparación** (US1): T001–T007.
- **B2 Recorrido integrado y evidencia** (US1/US2): T008–T012.
- **B3 Guía, arquitectura y PDF** (US4): T013–T019.
- **B4 Matriz de rúbrica y cierre** (US4/US5): T020–T026.
- **Dependencias**: B1 bloquea B2/B3/B4; B2 y B3 pueden avanzar en paralelo tras B1; B4 depende de la
  evidencia de B2 y de la guía de B3. Sin ciclos (verificado).
- **Paralelismo**: T001/T002, T008/T013, T011 junto a T008/T009, T020/T021.
- **Cobertura**: FR-001–FR-044 y SC-001–SC-009 mapeados en `tasks.md`; referencias a archivos
  existentes verificadas.
- **Precisiones incorporadas**: validación antes de Alembic, sin `git status` como prueba, Ollama y
  `stub` persistidos, importaciones/reglas concretas, contacto solo en 007+stub, carga real de imágenes
  en Chrome, duración y evidencia 005 tratadas por separado.

## 5. Bloques de trabajo propuestos

- **B1**: instancia, seed idempotente, contacto, guardas, Makefile y `.gitignore`.
- **B2**: recorrido integrado, capturas y duración automatizada; reutilización de pruebas de fallo.
- **B3**: guía, diagrama estático, script de PDF y `make guide-pdf`.
- **B4**: matriz de rúbrica, pruebas externas y cierre documental.

## 6. Verificaciones documentales ejecutadas

| Comprobación | Resultado |
|---|---|
| Corpus público: `data/corpus/manifest.json` y `originals/` | Presentes |
| Insumos ficticios (`politica-acceso-remoto-demo.md`, `procedimiento-gestion-vulnerabilidades-demo.md`, `hallazgos-demo-ficticios.csv`) | Presentes |
| Imágenes actuales de la guía | Presentes |
| `node` disponible | Sí |
| Playwright importable y Chrome operativo (`check_pdf_runtime.py`) | `PDF runtime OK (chrome, 9130 bytes)` |
| Qdrant local (`/readyz`) | Responde 200 |
| `markdown-it-py` instalado | No; se agrega como dependencia de desarrollo en la implementación |
| `pandoc` disponible | No; por eso se elige `markdown-it-py` |
| `SECGUARD_INSTANCE_ID` en `.env.example` | Documentado, vacío; la demo lo fija explícitamente |

## 7. Comprobaciones previstas (aún no ejecutadas)

- `make demo-007-prepare` dos veces con conteos idénticos.
- Recorrido integrado `tests/acceptance/test_007_demo_journey.py`.
- `tests/unit/test_demo_007_seed.py` y `tests/integration/test_guide_pdf.py`.
- Exportación `make guide-pdf` y revisión visual del PDF.
- `make check`, `pre-commit` y migraciones sin cambios.
- Pruebas externas: no se ejecutan.

## 8. Pendientes reales

- Pruebas reales con proveedores de IA: sin presupuesto ni autorización.
- Envío real de Telegram: sin token ni destinatario acordado.
- Ensayo humano cronometrado del recorrido: recomendado, no ejecutado.
- SC-001 y SC-003 de 001: no ejecutadas y no bloqueantes.
- Revisión en navegadores distintos de Chrome local.
- 003 suspendida.

## 9. Siguiente comando

`/speckit.analyze` para revisar coherencia entre especificación, plan y tareas. No implementar todavía.
