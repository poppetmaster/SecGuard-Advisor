# Quickstart — 007 Aceptación integrada y preparación de la demostración

**Fecha**: 2026-11-24  
**Objetivo**: preparar la instancia de demostración, recorrer la aplicación y exportar la guía. No
ejecuta llamadas pagadas ni envíos reales.

## 1. Requisitos previos

```bash
make install                 # uv sync --locked + hooks + npm ci
make corpus                  # una vez; descarga y verifica el corpus público
make qdrant-up               # servidor Qdrant local
make qdrant-health           # debe responder /readyz
ollama list                  # qwen3.5:9b y embeddinggemma disponibles
```

Chrome y Node locales son necesarios para el PDF. `.env` contiene claves y endpoints; nunca se
versiona. No se necesita token de Telegram: la demo usa el transporte simulado.

## 2. Preparar la instancia de demostración

```bash
make demo-007-prepare
```

El target ejecuta, en este orden: validación de solo lectura (`--validate`), inicialización del
marcador (`--init-marker`), migraciones y preparación. Esperado:

- crea `demo-007/` (ignorado por Git) con `instance.json`, SQLite, checkpoints y reportes;
- imprime `instance_id=demo007`, la ruta, el id del caso general, el alias del contacto y los conteos;
- no modifica `storage/`, `storage/demo` ni otras bases.

Verificar:

```bash
cat demo-007/instance.json
git status --short storage/          # sin cambios
make demo-007-prepare                # segunda vez: mismos conteos, sin duplicados
make demo-007-status                 # solo lectura
```

Si falta corpus, la preparación sale con código 2 e indica `make corpus`. Si el lock de instancia está
ocupado, sale con 3. Si la ruta o el marcador no son válidos, sale con 4 y no escribe.

## 3. Arrancar la demo

```bash
make demo-007
```

Abre `http://127.0.0.1:8001`. La instancia es `demo007` y persiste entre reinicios; detener el proceso
no borra datos.

## 4. Recorrido normal por interfaz (objetivo: 15 minutos, recomendado)

| Paso | Acción | Resultado esperado |
|---|---|---|
| 1 | Abrir **Casos** y localizar «Operaciones de ciberseguridad (demostración)» | Caso general con aviso de escenario educativo |
| 2 | Abrir **Documentos** | Dos documentos ficticios disponibles y fragmentos procesados |
| 3 | **Consulta documental**: preguntar por el plazo de revisión de accesos o de remediación | Respuesta con cita literal y fragmento fuente |
| 4 | Segunda pregunta de seguimiento | Usa la memoria del caso y mantiene el hilo |
| 5 | **Vulnerabilidades**: cargar `docs/presentacion/insumos-demo/hallazgos-demo-ficticios.csv` (importación #1) | Vista previa con filas válidas y confirmación |
| 6 | Confirmar la importación | Instantánea confirmada y consultable |
| 7 | Preguntar por conteos de vulnerabilidades | Respuesta con `findings_query`, filtros y snapshot |
| 8 | **Informe ejecutivo**: generar desde la instantánea | Tarjetas, gráficas ECharts y PDF |
| 9 | **Preparar envío manual**: revisar manifiesto y confirmar | Resumen y PDF aceptados por el transporte simulado; historial |
| 10 | **Reglas automáticas**: crear y activar la regla R1 con `qid=900001` | Regla activa con destinatario preparado |
| 11 | Confirmar la importación #2 `hallazgos-demo-ficticios-coincidente.csv` | Informe y envío automático; historial en modo «Automático» |
| 12 | Crear y activar la regla R2 con `qid=999999999` (sustituye a R1) y confirmar la importación #3 `hallazgos-demo-ficticios-sin-coincidencia.csv` | Evaluación omitida con `no_matching_records`: «Sin registros que cumplan las condiciones»; sin envío y evidencia conservada |
| 13 | **Procesar evaluaciones pendientes** | Mensaje de pendientes/ejecución/recuperación; sin duplicados |

No se muestran códigos de verificación: el contacto de demostración ya está verificado y consentido
por la preparación, sobre datos ficticios.

**Medición**: si se cronometra el recorrido, registrar la duración como **humana**. La duración del
test automatizado se registra aparte como **automatizada**. El ensayo humano es recomendado y no
bloqueante.

## 5. Comprobaciones técnicas de fallo (no son pasos de la interfaz)

```bash
uv run pytest tests/integration/test_qdrant_availability.py -q
uv run pytest tests/unit/test_rule_no_matches.py -q
uv run pytest tests/unit/test_delivery_recovery.py tests/unit/test_rule_revalidation.py -q
uv run pytest tests/unit/test_rule_recovery_operational.py tests/unit/test_cross_mode_delivery.py -q
uv run pytest tests/contract/test_report_isolation.py -q
```

- Qdrant caído usa un probe/cliente aislado; no se detiene el Qdrant compartido.
- El resultado incierto se simula con el transporte doble; no hay control de producto para forzarlo.
- La revocación y la ausencia de coincidencias se comprueban en pruebas de servicio.

## 6. Aceptación integrada

```bash
uv run pytest tests/acceptance/test_007_demo_journey.py -q   # marcada integration
uv run pytest tests/unit/test_demo_007_seed.py -q
```

Esperado: recorrido completo sobre una instancia temporal, preparación idempotente, persistencia y
aislamiento; sin llamadas externas.

## 7. Exportar la guía a PDF

La exportación definitiva se hace **después** de incorporar la matriz de rúbrica y cualquier cambio de
la guía.

```bash
make guide-pdf
```

Salida: `docs/presentacion/Guia_Estudio_y_Demo_SecGuard_Advisor.pdf`.

- Todas las imágenes se resuelven como rutas relativas; si falta una, el script sale con código 2.
- El diagrama de arquitectura es `docs/presentacion/imagenes/14-arquitectura.png`; no se interpreta
  Mermaid.
- Si falta Chrome/Playwright, sale con código 3.

El script incrusta las imágenes, ejecuta una preflight de Chrome que exige `img.complete &&
img.naturalWidth > 0` y falla si falta una imagen. Verificar: abrir el PDF y comprobar que las imágenes
y el diagrama se ven legibles, y que aparecen los guiones de 60 segundos y 15 minutos. Registrar el
SHA-256 del PDF revisado y de la guía usada: identifican el artefacto final, no prometen que dos
renderizados sean binariamente iguales. Si se regenera, revisar el nuevo PDF y actualizar ambos hashes
y la evidencia.

## 8. Pruebas externas (documentadas, no ejecutadas)

- **Proveedores reales de IA**: requieren autorización explícita, presupuesto aprobado, contenido
  público o ficticio y registro de proveedor/modelo/tokens/latencia/costo.
- **Telegram real**: requiere token fuera del repositorio, chat de prueba acordado y autorización
  explícita.

La existencia de claves no autoriza ninguna ejecución. Ver
`docs/evidencia/007-aceptacion-integrada-demo/pruebas-externas.md`.

## 9. Detener y conservar

`Ctrl+C` detiene el servidor. `demo-007/` conserva caso, documentos, instantáneas, versiones, eventos y
evaluaciones. No borrar `storage/` ni `storage/demo`. Para reiniciar, `make demo-007` reutiliza la
misma instancia.
