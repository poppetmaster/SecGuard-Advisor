# 007 — Último resultado (implementación completada)

**Fecha**: 2026-11-24  
**Estado**: T001–T026 (B1–B4) completadas y verificadas localmente. 007 cerrada. Envío real de Telegram
y llamadas pagadas **no ejecutados**. 003 permanece suspendida.

## 1. Resultado

- Instancia persistente `demo-007/` con `SECGUARD_INSTANCE_ID=demo007`, Ollama local y Telegram `stub`.
- Preparación idempotente: caso general, dos documentos ficticios, contacto verificado y corpus público;
  segunda ejecución sin duplicados.
- Recorrido integrado: cita y memoria, importaciones #1/#2/#3, `findings_query`, informe y PDF, envío
  manual, reglas R1/R2, omisión por falta de coincidencias, historial y persistencia tras reinicio.
- Guía de estudio y demo actualizada, arquitectura estática y PDF local.
- Matriz de rúbrica y pruebas externas documentadas; estas últimas no ejecutadas.

## 2. Verificación observada

| Comprobación | Resultado |
|---|---|
| `make check` | **900 passed, 48 deselected** |
| `tests/unit/test_demo_007_seed.py` | **5 passed** |
| `tests/acceptance/test_007_demo_journey.py` | **1 passed** (202.84 s, automatizado) |
| `tests/integration/test_guide_pdf.py` | **2 passed** |
| Garantías + panel de IA (T011) | **50 passed** |
| Integraciones 007 + 006 + B | **5 passed** (201.98 s) |
| `pre-commit run --all-files` | verde |
| `alembic heads` | `c9d0e1f2a3b4`; sin migraciones nuevas |

## 3. Guía y PDF

- Guía: `docs/presentacion/Guia_Estudio_y_Demo_SecGuard_Advisor.md`.
- PDF: `docs/presentacion/Guia_Estudio_y_Demo_SecGuard_Advisor.pdf` (9 páginas, 10 imágenes).
- Diagrama: `docs/presentacion/imagenes/14-arquitectura.svg` y `.png`.
- SHA-256 del PDF revisado: `ebba4050a03141ab861f7679374eefdd969647601e058100e3a7dba178db1d50`.
- SHA-256 de la guía usada: `2223a2914988fb9974cf07668c1e8700c29369f071a632e5991145fa7c155ab3`.
- Revisión visual: páginas 1, 7 (arquitectura) y 8 (matriz).

## 4. Evidencia

- `docs/evidencia/007-aceptacion-integrada-demo/README.md`
- `docs/evidencia/007-aceptacion-integrada-demo/matriz-rubrica.md`
- `docs/evidencia/007-aceptacion-integrada-demo/pruebas-externas.md`
- `docs/evidencia/007-aceptacion-integrada-demo/capturas/` (9 capturas)
- `docs/evidencia/007-aceptacion-integrada-demo/pdf-pagina-*.png`
- `docs/planificacion/007-analisis.md`

## 5. Commits locales

- `9b0a5af` — correcciones documentales N1–N6.
- `f18d9eb` — instancia, recorrido, capturas, guía, PDF y pruebas.
- Commit de cierre de B4 que contiene este documento (ver `git log -1`).

Sin push ni publicación.

## 6. Pendientes reales

- Envío real de Telegram: no verificado.
- Proveedores reales de IA: no ejecutados; presupuesto no aprobado.
- Ensayo humano cronometrado: recomendado y no bloqueante; no ejecutado.
- SC-001/SC-003 de 001 y SC-010 de 006: pendientes y no bloqueantes.
- Revisión en navegadores distintos de Chrome local.
- 003 suspendida; sin P1–P4 ni canales nuevos.

## 7. Cierre

**007 se considera cerrada localmente** con las limitaciones declaradas. No se inicia otra
funcionalidad. La siguiente revisión puede partir de `docs/planificacion/handoff-007.md` y de la
evidencia enlazada.
