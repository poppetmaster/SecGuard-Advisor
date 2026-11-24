# Data Model — 007 Aceptación integrada y preparación de la demostración

**Fecha**: 2026-11-24  
**Decisión de esquema**: **no se crean tablas ni migraciones**. 007 reutiliza el esquema de 001, 002,
004, 005 y 006. El único artefacto persistente nuevo es un archivo marcador de instancia fuera de
SQLite.

## 1. Instancia de demostración

| Elemento | Tipo | Regla |
|---|---|---|
| Raíz `demo-007/` | directorio | Ignorado por Git; contiene SQLite, checkpoints, originales y reportes de la demo |
| `demo-007/instance.json` | archivo JSON | Marcador de identidad; se valida antes de escribir |
| `SECGUARD_INSTANCE_ID` | configuración | `demo007`; namespaces de Qdrant y lock de instancia |

### `instance.json`

```json
{
  "feature": "007",
  "instance_id": "demo007",
  "created_at": "2026-11-24T00:00:00+00:00",
  "schema_revision": "<alembic head>",
  "storage_dir": "demo-007"
}
```

Reglas:

- Si el archivo existe con otro `instance_id`, la preparación falla con un mensaje claro.
- Si la raíz resuelta es `storage/` o `storage/demo`, la preparación falla y no escribe.
- El marcador no contiene secretos ni rutas absolutas de la máquina.

## 2. Datos de demostración reutilizados

| Entidad existente | Uso en 007 | Idempotencia |
|---|---|---|
| `cases` | Caso general ficticio y caso de IA del seed | Búsqueda por título fijo |
| `documents`, `document_versions`, `document_chunks` | Dos documentos ficticios generales + corpus público | `ingest_document` deduplica por `scope_key + sha256` |
| `qualys_imports`, `qualys_vulnerabilities`, `qualys_vulnerability_cves` | CSV ficticio importado durante el recorrido | Servicio de importación existente; el CSV no se pre-importa |
| `report_versions`, `report_artifacts` | Informe ejecutivo y PDF | `create_report_version` y `generation_key` existentes |
| `contact_channels`, `contact_case_links` | Contacto ficticio verificado y vinculado | Búsqueda por `(channel, chat_id)` |
| `report_confirmations` | Confirmación manual | Confirmación existente; se invalida si cambia el contenido |
| `notification_events`, `notification_components`, `notification_attempts` | Envío manual y automático simulado | `idempotency_key` por caso/versión/contacto |
| `notification_rules`, `notification_rule_contacts`, `notification_rule_evaluations` | Regla con y sin coincidencias | `Unique(rule_id, import_id)` y `generation_key` |

## 3. Entidades del recorrido

| Entidad | Campos de negocio | Reglas |
|---|---|---|
| Caso general | título, descripción, alcance, activos, aviso sintético | Ficticio; visible como escenario educativo |
| Documento de caso | título, versión, fragmentos, origen | Markdown ficticio; disponible en RAG |
| Pregunta con cita | pregunta, respuesta, citas, fragmentos | La cita se valida contra el turno |
| Seguimiento con memoria | pregunta, historial del caso | Usa `messages` y checkpoints reconciliados |
| Importación Qualys | archivo, hash, filas válidas, secuencia | Confirmada antes de consultar |
| Respuesta de `findings_query` | conteos, filtros, snapshot | No multiplica por CVE; no usa el modelo para sumar |
| Informe ejecutivo | versión, dataset, tarjetas, gráficas, PDF | Inmutable por versión |
| Notificación manual | confirmación, manifiesto, destinos | Transporte simulado; sin códigos visibles |
| Regla automática | versión, condiciones, destinatarios, política | Coincidente envía; no coincidente omite |
| Evaluación | estado, motivo, versión retenida | Recuperación única; sin duplicados |
| Historial/evidencia | eventos, componentes, ejecuciones | Estados persistidos y auditables |

## 4. Estados relevantes

- **Evaluación**: `pending`, `claimed`, `done`, `skipped`, `failed` (incluye
  `no_matching_records`, `recovery_exhausted`, `delivery_uncertain`).
- **Evento**: `prepared`, `queued`, `sending`, `accepted`, `partial`, `failed`, `uncertain`, `skipped`.
- **Componente**: `prepared`, `requested`, `accepted`, `failed`, `uncertain`, `skipped`.

007 no agrega transiciones: solo las demuestra.

## 5. Restricciones de datos

- El CSV y los documentos de la demo son ficticios; el corpus es público y verificado.
- No se copian datos privados de Qualys ni sus derivados.
- La base de demostración no comparte `storage/` ni `storage/demo`.
- Los chat ids de la demo son ficticios y se muestran enmascarados en la interfaz.
- No hay tablas nuevas; cualquier cambio de esquema queda fuera de 007.
