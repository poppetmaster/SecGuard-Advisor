# Seguridad y privacidad — 006 Corte C

**Fecha**: 2026-11-24  
**Revisión**: local, sobre el código y las pruebas ejecutadas. No es una auditoría externa ni una
certificación. No se usaron tokens ni destinos reales.

## Checklist

| Control | Comprobación | Resultado | Evidencia |
|---|---|---|---|
| Token de Telegram fuera de SQLite, UI, capturas, logs y Git | `TELEGRAM_BOT_TOKEN` solo en `Settings`/`.env`; `RealTelegramTransport` lo lee de `SecretStr`; las plantillas y el historial no lo reciben | PASS | `tests/unit/test_telegram_transport.py`; `git grep TELEGRAM_BOT_TOKEN` solo en `.env.example` y configuración |
| `chat_id` no completo en UI, historial, manifiesto ni evidencia | Se usa `mask_chat_id` (`••••1234`); las capturas y pruebas no contienen el chat completo | PASS | `test_rule_routes`, `test_rules_browser` (`123456789` ausente), `test_delivery_privacy` |
| Sin IP, nombres internos, Results ni título del caso en el contenido saliente | La política de regla fuerza `allow_ip=false`, `allow_internal_names=false`, `include_results=false`, `include_case_title=false`; el dataset persistido los excluye | PASS | `test_content_policy_forces_safe_values`, `test_report_privacy`, PDF con «Caso reservado» |
| Contenido aprobado verificable antes de enviar | Manifiesto por conjunto y por destinatario; hash de dataset, texto, PDF, política y destinatarios | PASS | `test_report_manifest`, `test_delivery_scopes`, `test_rule_revalidation` |
| Integridad del PDF | SHA-256 contra el manifiesto antes de iniciar; se envían los mismos bytes validados | PASS | `test_delivery_pdf_integrity`, `test_rule_revalidation` |
| Autorización previa sin confirmación ficticia | Eventos automáticos con `rule_id`/`rule_version`; la revalidación exige regla activa y hash vigente | PASS | `test_rule_executor`, `test_rule_revalidation` |
| Cambios de regla exigen reactivación | Nueva versión `draft`; la anterior `superseded`; activación valida destinatarios, autor y hash | PASS | `test_notification_rules` |
| Errores sin secretos | Códigos seguros; sin token, cabeceras, cuerpo del PDF ni chat completo | PASS | `notifications/errors.py`; `test_delivery_privacy` |
| LangSmith solo metadatos acotados | Sin cambios en este corte; se conserva la política de 001–005 | PASS (heredado) | `tests/unit/test_confirm_trace.py`, `tests/unit/test_secret_redaction.py` y configuración de trazas |
| Aislamiento por caso | Rutas resuelven el alcance del caso; recursos de otro caso responden 404 | PASS | `tests/contract/test_report_isolation.py`, `test_rule_route_unknown_case_is_not_found` |
| Sin envíos reales ni llamadas pagadas | Todo el corte usa `StubTelegramTransport`, datos ficticios y almacenamiento temporal | PASS | `docs/evidencia/006-corte-c/README.md` |
| Sin P1–P4 ni reapertura de 003 | Búsqueda de `P1`–`P4` solo en textos que aclaran que no se usan; `Fixed` separado como antecedente | PASS | Búsqueda documentada en el README del corte |
| Token y códigos de verificación nunca en claro | Desafío con `code_sha256`, expiración y bloqueo persistidos | PASS | `test_contact_verification`, `test_contact_verification_routes` |

## Notas

- La revisión es estática y por pruebas locales; no sustituye una auditoría ni una aprobación
  académica.
- El contenido saliente se limita a la instantánea confirmada del caso y a la política forzada. No se
  envían datos de Qualys a proveedores externos de IA: `ai_if_budget` reutiliza los controles de 005
  y, sin autorización, cae a informe factual.
- No se registran en la evidencia tokens, `chat_id` completos, preguntas del caso, prompts, filas
  crudas ni rutas locales.
