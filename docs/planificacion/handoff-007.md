# Handoff — 007 Aceptación integrada y preparación de la demostración

**Fecha**: 2026-11-24  
**Estado**: T001–T026 (B1–B4) completadas. 007 cerrada localmente. Envío real de Telegram y llamadas
pagadas no ejecutados.  
**Siguiente paso**: revisar este handoff y la evidencia; no hay continuación de 007 ni inicio de 008.

## 1. Artefactos

| Artefacto | Ruta |
|---|---|
| Especificación, plan y tareas | `specs/007-aceptacion-integrada-demo/` |
| Análisis y correcciones | `docs/planificacion/007-analisis.md` |
| Último resultado | `docs/planificacion/007-ultimo-resultado.md` |
| Evidencia | `docs/evidencia/007-aceptacion-integrada-demo/README.md` |
| Matriz de rúbrica | `docs/evidencia/007-aceptacion-integrada-demo/matriz-rubrica.md` |
| Pruebas externas | `docs/evidencia/007-aceptacion-integrada-demo/pruebas-externas.md` |
| Guía | `docs/presentacion/Guia_Estudio_y_Demo_SecGuard_Advisor.md` |
| PDF | `docs/presentacion/Guia_Estudio_y_Demo_SecGuard_Advisor.pdf` |
| Diagrama | `docs/presentacion/imagenes/14-arquitectura.svg` y `.png` |
| Capturas | `docs/evidencia/007-aceptacion-integrada-demo/capturas/` |

## 2. Comandos de la demo

```bash
make corpus
make qdrant-up
make demo-007-prepare
make demo-007          # http://127.0.0.1:8001
make demo-007-status
make guide-pdf
```

La instancia es `demo-007/` con `SECGUARD_INSTANCE_ID=demo007`, Ollama local y
`SECGUARD_TELEGRAM_TRANSPORT=stub`. `demo-007/` está ignorado por Git. No se modifican `storage/` ni
`storage/demo`.

## 3. Verificación observada

| Comprobación | Resultado |
|---|---|
| `make check` | 900 passed, 48 deselected |
| Preparación unitaria | 5 passed |
| Recorrido 007 | 1 passed (202.84 s, automatizado) |
| PDF de guía | 2 passed |
| Garantías + panel IA | 50 passed |
| Integraciones 007 + 006 + B | 5 passed (201.98 s) |
| `pre-commit` | verde |
| `alembic heads` | `c9d0e1f2a3b4`, sin migraciones nuevas |

PDF revisado: `ebba4050a03141ab861f7679374eefdd969647601e058100e3a7dba178db1d50`. Guía usada:
`2223a2914988fb9974cf07668c1e8700c29369f071a632e5991145fa7c155ab3`. El hash identifica el artefacto
revisado; una regeneración exige verificar el nuevo PDF y actualizar hash y evidencia.

## 4. Decisiones y límites

- Instancia separada y persistente; namespace Qdrant propio; contacto ficticio aprovisionado solo con
  instancia 007 y transporte simulado.
- La secuencia de preparación es validación read-only → marcador → Alembic → datos.
- El recorrido usa importaciones #1/#2/#3 y reglas R1/R2; la evaluación sin coincidencias queda
  omitida con `no_matching_records` y su evidencia se conserva.
- No se ejecutaron envíos reales, llamadas pagadas ni pruebas externas.
- Las validaciones humanas de 001 y SC-010 de 006 siguen pendientes y no bloquean 007.
- 003 permanece suspendida; sin P1–P4 ni canales nuevos.

## 5. Commits

- `9b0a5af` — correcciones documentales N1–N6.
- `f18d9eb` — instancia, recorrido, capturas, guía, PDF y pruebas.
- Commit de cierre de B4 que contiene este handoff (ver `git log -1`).

Sin push ni publicación.
