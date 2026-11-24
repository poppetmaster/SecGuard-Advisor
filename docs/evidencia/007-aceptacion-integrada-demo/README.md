# Evidencia — 007 Aceptación integrada y preparación de la demostración

**Fecha**: 2026-11-24  
**Alcance**: T001–T026 (B1–B4). Instancia `demo-007`, recorrido integrado, evidencia, guía, PDF y
matriz de rúbrica.  
**Datos**: públicos o ficticios; `StubTelegramTransport`; sin llamadas pagadas ni envíos reales.

## 1. Instancia y preparación (B1)

- Raíz: `demo-007/` (ignorada por Git); `SECGUARD_INSTANCE_ID=demo007`.
- Secuencia ejecutada: `--validate` (solo lectura) → `--init-marker` → `alembic upgrade head` →
  preparación.
- Marcador: `demo-007/instance.json` con `feature=007`, `instance_id=demo007` y
  `schema_revision=c9d0e1f2a3b4`.
- Caso general: `Operaciones de ciberseguridad (demostración)`, id `63683363d9ef444789ad0f4a258e8f69`.
- Contacto ficticio: `Operaciones (demo)`, id `f6b714830cd2499d8f6a5872268fa044`, verificado,
  consentido, activo y vinculado.
- Preparación real: 2 documentos del caso, 195 fragmentos totales y 4 fuentes públicas; sin fuentes
  fallidas.
- Segunda ejecución: `duplicate/0` para las 4 fuentes y mismos conteos; no duplicó casos, documentos,
  contacto ni vínculos.
- Estado (`make demo-007-status`): casos 2, documentos 6, versiones 6, importaciones 0, informes 0,
  contactos 1, reglas 0, eventos 0, evaluaciones 0.
- Aislamiento: `tests/unit/test_demo_007_seed.py` usa rutas temporales y comprobaciones de archivos y
  datos; no se usa `git status` como prueba. Rechaza `storage/`, sus descendientes, raíces no
  marcadas y marcadores ajenos. El contacto solo se aprovisiona con instancia 007 y `stub`.

## 2. Recorrido integrado (B2)

`tests/acceptance/test_007_demo_journey.py` (integration) sobre una instancia temporal:

1. caso y documentos;
2. pregunta con cita y seguimiento con memoria;
3. importación #1 `hallazgos-demo-ficticios.csv`, `findings_query`, informe y PDF;
4. envío manual con el contacto preparado;
5. regla R1 (`qid=900001`) + importación #2 `...-coincidente.csv` → envío automático aceptado;
6. regla R2 (`qid=999999999`) + importación #3 `...-sin-coincidencia.csv` → evaluación omitida con
   `no_matching_records`, sin eventos nuevos ni llamadas;
7. historial, procesamiento de pendientes sin duplicados;
8. reinicio/reopen y persistencia de caso, documentos y fragmentos, conversación, importaciones,
   versiones/PDF, contactos, reglas, eventos y evaluaciones.

Resultado observado: **1 passed en 202.84 s**. La duración es **automatizada**; no se presenta como
ensayo humano. Capturas en `capturas/`.

Garantías reutilizadas: **50 passed** con Qdrant caído, sin coincidencias, revocación, resultado
incierto, pendientes, aislamiento y panel de IA/consumo. Sin detener servicios compartidos.

## 3. Guía y PDF (B3)

- Guía: `docs/presentacion/Guia_Estudio_y_Demo_SecGuard_Advisor.md`.
- PDF: `docs/presentacion/Guia_Estudio_y_Demo_SecGuard_Advisor.pdf`.
- Arquitectura: `docs/presentacion/imagenes/14-arquitectura.svg` y `.png`.
- Exportación: `scripts/render_guide.py`, imágenes en `data:` URI, preflight de Chrome
  (`img.complete && img.naturalWidth > 0`) y `render_pdf` local.
- Resultado: **9 páginas**, **10 imágenes** cargadas, sin umbral artificial de páginas.
- SHA-256 del PDF revisado: `ebba4050a03141ab861f7679374eefdd969647601e058100e3a7dba178db1d50`.
- SHA-256 de la guía usada: `2223a2914988fb9974cf07668c1e8700c29369f071a632e5991145fa7c155ab3`.
- Revisión visual: páginas 1, 7 (arquitectura) y 8 (matriz); ver `pdf-pagina-1.png`,
  `pdf-pagina-arquitectura.png` y `pdf-pagina-matriz.png`. El diagrama y las tablas se ven legibles.
- `tests/integration/test_guide_pdf.py`: **2 passed** (PDF con contenido/imágenes y rechazo de imagen
  faltante).
- El hash identifica el PDF revisado; no se exige igualdad binaria entre renderizados. Si se regenera,
  se verifica el nuevo PDF y se actualizan ambos hashes y la evidencia.

## 4. Matriz, externas y cierre (B4)

- `matriz-rubrica.md`: fuente `02-Rubrica_PAIII_2026.xlsx`, hoja `Rubrica`, filas 12–66; estados
  comprobado/parcial/futuro y límites; sin declarar nivel alcanzado.
- `pruebas-externas.md`: requisitos de autorización, presupuesto y destinatario para IA real y
  Telegram real; **no ejecutadas**.
- La evidencia histórica de 005 se conserva como parcial (Ollama 6/10, DeepSeek 6/9, Anthropic 4/9;
  S08 bloqueado en externos).

## 5. Verificación general

| Comprobación | Resultado |
|---|---|
| `make check` | **900 passed, 48 deselected** |
| `uv run pytest tests/unit/test_demo_007_seed.py -q` | **5 passed** |
| Recorrido 007 | **1 passed** (202.84 s, automatizado) |
| PDF de guía | **2 passed** |
| Garantías + panel IA | **50 passed** |
| Integraciones 007 + 006 + B | **5 passed** (201.98 s) |
| `uv run pre-commit run --all-files` | verde |
| `uv run alembic heads` | `c9d0e1f2a3b4` (sin migraciones nuevas) |

## 6. Comandos

```bash
make corpus
make qdrant-up
make demo-007-prepare
make demo-007          # http://127.0.0.1:8001
make demo-007-status
make guide-pdf
```

## 7. Commits

- `9b0a5af` — correcciones documentales N1–N6 del análisis.
- `f18d9eb` — instancia, recorrido, capturas, guía, PDF y pruebas.
- Commit de cierre que contiene este documento (B4): ver `git log -1`.

## 8. Limitaciones y pendientes

- Envío real de Telegram no verificado.
- Sin llamadas pagadas ni presupuesto API aprobado.
- Ensayo humano cronometrado no ejecutado; SC-001/SC-003 de 001 y SC-010 de 006 siguen pendientes y no
  bloquean 007.
- Revisión en navegadores distintos de Chrome local.
- 003 suspendida; sin P1–P4 ni canales nuevos.
- `demo-007/` no se versiona; `storage/` y `storage/demo` no se modificaron.
