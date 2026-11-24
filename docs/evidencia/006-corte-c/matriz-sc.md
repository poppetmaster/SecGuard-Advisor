# Matriz de criterios de aceptación — 006

**Fecha**: 2026-11-24  
**Alcance**: SC-001 a SC-012 de `specs/006-informe-ejecutivo-telegram/spec.md`. Cada fila indica el
escenario, la comprobación ejecutada y su resultado observado. Lo no ejecutado se declara pendiente;
no se infiere aprobación.

| SC | Escenario | Comprobación ejecutada | Resultado | Evidencia |
|---|---|---|---|---|
| SC-001 | Concordancia de cifras, filtros, instantánea, títulos y texto entre web y PDF para una versión | `tests/contract/test_report_concordance.py`, `tests/integration/test_report_pdf.py` | PASS (Corte A) | Salida de `make check` y PDF de muestra del Corte A |
| SC-002 | PDF ejecutivo de 2–3 páginas sin cortes y legible | `tests/integration/test_report_pdf.py` (pypdf: páginas, texto, objetos) y `pdf-automatico.pdf` del Corte C | PASS estructural; inspección visual del PDF del Corte A | `pdf-automatico.pdf`, `pdf-page-1.png` |
| SC-003 | Cero informes/envíos desde staging, rechazo, cancelación o vista previa | `tests/integration/test_import_rule_enqueue.py`, `tests/contract/test_rule_routes.py` | PASS: 0 evaluaciones y 0 llamadas | `staging`, `cancel`, `GET` sin efectos |
| SC-004 | Bloqueo antes de cualquier solicitud a contactos no verificados, sin consentimiento, desactivados o no vinculados | `tests/unit/test_rule_revalidation.py`, `tests/unit/test_delivery_scopes.py`, `tests/unit/test_delivery_recovery.py` | PASS: 0 llamadas, motivo seguro | `consent_missing`, `case_not_authorized`, `contact_unverified` |
| SC-005 | Doble clic, recarga, reimportación, repetición o cruce manual/automático producen como máximo un envío aceptado por versión/destinatario | `tests/integration/test_import_rule_enqueue.py`, `tests/unit/test_cross_mode_delivery.py`, `tests/unit/test_delivery_idempotency.py`, `tests/unit/test_rule_recovery.py` | PASS: 1 evento, 1 envío | Conteo de eventos, componentes e intentos |
| SC-006 | Todo envío automático registra regla, versión, autor, destinatarios y contenido; no se presenta como revisión humana | `tests/unit/test_rule_executor.py`, `tests/acceptance/test_rules_browser.py` | PASS: `mode=automatic`, `rule_id`, `rule_version`, UI «Automático» | `automatic-history-desktop.png` |
| SC-007 | Tras importar otro CSV, los informes históricos conservan instantánea, cifras, texto y PDF | `tests/unit/test_report_service.py`, `tests/unit/test_report_dataset.py` (Corte A) | PASS (Corte A, sin cambios en C) | Suite de `make check` |
| SC-008 | Informe y mensaje sin IP, nombres internos, Results ni secretos por defecto; contenido verificable antes de enviar | `tests/unit/test_report_privacy.py`, `tests/unit/test_delivery_privacy.py`, `tests/unit/test_notification_rules.py` | PASS: política forzada; manifiesto con destinatarios enmascarados | `test_content_policy_forces_safe_values` |
| SC-009 | Si la síntesis falla, se conserva el informe factual con cifras, gráficas y limitaciones | `tests/unit/test_automatic_synthesis_policy.py`, `tests/unit/test_report_synthesis.py` | PASS: `not_requested` / `unavailable`, sin llamada al proveedor | Generador que falla si se invoca |
| SC-010 | Una persona completa el recorrido manual en menos de 3 minutos | Validación humana cronometrada | **PENDIENTE** (recomendada, no bloqueante) | No ejecutada |
| SC-011 | Todo envío verifica versión, texto, hash del PDF, política y destinatarios; una discrepancia produce cero envíos | `tests/unit/test_rule_revalidation.py`, `tests/unit/test_delivery_pdf_integrity.py`, `tests/unit/test_delivery_scopes.py` | PASS: `manifest_mismatch`, `pdf_integrity_mismatch`, 0 llamadas | PDF alterado/ausente y manifiesto manipulado |
| SC-012 | Un contacto no verificado recibe el código; solo se guarda el hash, expira y limita intentos; nunca código en claro ni token | `tests/unit/test_contact_verification.py`, `tests/contract/test_contact_verification_routes.py` | PASS | Intentos persistidos, bloqueo y expiración |

## Pendientes declarados

- **SC-010**: recorrido manual cronometrado por una persona. Sigue sin ejecutarse desde 001; no se
  presenta como aprobado.
- **SC-003 de 001** (diez revisiones semánticas de citas): no ejecutada y no bloqueante.
- Envío real de Telegram y llamadas pagadas: fuera de este corte; toda la verificación usa
  `StubTelegramTransport` y datos ficticios.
- Revisión en navegadores distintos de Chrome local: pendiente.
