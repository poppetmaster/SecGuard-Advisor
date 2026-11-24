# Handoff — 006 Informe ejecutivo y notificaciones Telegram

**Fecha**: 2026-11-24  
**Estado**: Cortes A, B y C implementados y validados localmente. T001–T081 completadas. Envío real
de Telegram, llamadas pagadas y validaciones humanas recomendadas pendientes; no se presentan como
aprobados.  
**Rama de trabajo**: `main`.  
**Constitución**: 1.4.0.

## 1. Artefactos por corte

### Corte A (informe)

`src/secguard_advisor/reports/` (`canonical`, `dataset`, `metrics`, `aliasing`, `charts`, `privacy`,
`artifacts`, `render`, `synthesis`, `service`), rutas y plantillas de `reports`, migraciones
`d8e9f0a1b2c3` y `e2f3a4b5c6d7`, `scripts/render_report_charts.mjs` y
`scripts/check_pdf_runtime.py`.

### Corte B (contactos y envío manual)

`src/secguard_advisor/notifications/` (`contacts`, `verification`, `manifest`, `confirmations`,
`delivery`, `executor`, `manual`, `channels/*`), rutas `contacts` y `notifications`, plantillas
`contacts/` y `notifications/`, migración `f3a4b5c6d7e8` y `a7b8c9d0e1f2`.

### Corte C (reglas automáticas)

| Archivo / módulo | Contenido |
|---|---|
| `src/secguard_advisor/notifications/rules.py` | Reglas versionadas, activación, desactivación, huella de contenido y filtros |
| `src/secguard_advisor/notifications/evaluations.py` | Outbox durable, reclamo atómico y recuperación de reclamaciones vencidas |
| `src/secguard_advisor/notifications/executor.py` | `execute_evaluation`, `run_pending_evaluations`, revalidación automática |
| `src/secguard_advisor/notifications/delivery.py` | Eventos, manifiesto por destinatario e idempotencia compartida |
| `src/secguard_advisor/notifications/manifest.py` | Manifiesto del conjunto y manifiesto derivado por evento |
| `src/secguard_advisor/vulnerabilities/service.py` | Encolado en la misma transacción de confirmación |
| `src/secguard_advisor/web/routes/notification_rules.py` | Listado, creación, activación y desactivación |
| `src/secguard_advisor/web/templates/notifications/rules.html`, `_rule_form.html`, `_rules.html` | Interfaz de reglas |
| `alembic/versions/b8c9d0e1f2a3_add_notification_rules.py` | `notification_rules`, `notification_rule_contacts`, `notification_rule_evaluations` |
| `tests/unit/test_notification_rules*.py`, `test_rule_*.py`, `test_cross_mode_delivery.py`, `test_automatic_synthesis_policy.py` | Pruebas del Corte C |
| `tests/integration/test_import_rule_enqueue.py` | Encolado y rollback |
| `tests/contract/test_rule_routes.py` | Contrato de rutas |
| `tests/acceptance/test_report_notifications_journey.py`, `test_rules_browser.py`, `test_006_regression.py` | Recorrido, navegador y regresión |

## 2. Funcionalidad disponible

- **Reglas automáticas** en `/cases/{id}/notification-rules`, dentro de «Caso abierto». Una regla
  nueva está desactivada; activarla autoriza envíos futuros que coincidan con sus condiciones.
- Destinatarios tomados de **Administración → Contactos y canales**; condiciones y filtros sin P1–P4.
- Confirmación de importación → evaluación durable → generación del informe → envío automático por
  destinatario, con historial por componente.
- Envío manual conservado; manual y automático comparten identidad y no duplican.
- Política de síntesis `factual_only` (sin IA) o `ai_if_budget` (controles de 005).

## 3. Verificación observada

| Comprobación | Resultado |
|---|---|
| `make check` | **895 passed, 45 deselected** |
| Pruebas del Corte C | **44 passed** |
| Recorrido + navegador de reglas + A + B + PDF | **7 passed** |
| Migración `b8c9d0e1f2a3` | upgrade/downgrade OK |
| `pre-commit run --all-files` | verde |

## 4. Evidencia

- `docs/evidencia/006-corte-c/README.md`
- `docs/evidencia/006-corte-c/matriz-sc.md`
- `docs/evidencia/006-corte-c/seguridad.md`
- `docs/evidencia/006-corte-c/rules-desktop.png`, `rules-mobile.png`,
  `automatic-history-desktop.png`
- `docs/evidencia/006-corte-c/pdf-automatico.pdf` y `pdf-page-1.png`
- Cortes A y B: `docs/evidencia/006-corte-a/`, `docs/evidencia/006-correcciones-corte-a/`,
  `docs/evidencia/006-corte-b/`, `docs/evidencia/006-correcciones-corte-b/`

## 4.1 Correcciones del Corte C (2026-11-24)

- Sin coincidencias con los filtros exactos de la regla: evaluación `skipped` con
  `no_matching_records`, sin informe, PDF, síntesis, eventos ni llamadas.
- Una sola recuperación por evaluación (`recovery_attempts`); la segunda reclamación vencida queda
  `failed` con `recovery_exhausted`.
- **Procesar evaluaciones pendientes** (`POST /cases/{id}/notification-rules/process`) recupera y
  procesa solo ese caso. Después de un reinicio: abrir **Reglas automáticas**, pulsar el botón y leer
  el mensaje. Un GET no procesa.
- Detalle: `docs/evidencia/006-correcciones-corte-c/README.md`.

## 5. Cómo probarlo

1. `uv run alembic upgrade head` y `make dev`.
2. Crear un caso, confirmar una importación Qualys desde **Vulnerabilidades**.
3. Verificar un contacto en **Contactos y canales**, otorgar consentimiento, activarlo y vincularlo.
4. Abrir **Reglas automáticas**, guardar un borrador con `factual_only` y activarlo.
5. Confirmar otra importación del caso: el sistema genera el informe y lo envía al destinatario.
6. Revisar **Informes y notificaciones** (modo «Automático») y las evaluaciones en **Reglas
   automáticas**.

Sin `SECGUARD_TELEGRAM_TRANSPORT=real` y sin token, la aplicación usa el transporte doble; no se
envían mensajes reales.

## 6. Decisiones vigentes

- Una sola regla activa por caso; una versión nueva sustituye a la anterior y exige reactivación.
- La evaluación se ejecuta después del commit de confirmación; el estado durable permite recuperar
  la misma versión por `generation_key`.
- El manifiesto confirmado es del conjunto; cada evento guarda un manifiesto derivado con
  `approved_recipients_sha256`. Nunca se comparan alcances distintos.
- La política de contenido automática nunca habilita IP, nombres internos, Results ni el título del
  caso.
- `reason_code` de la evaluación registra `delivery_partial` o `delivery_uncertain`; los estados por
  componente son la evidencia de entrega.

## 7. Límites y pendientes reales

- Sin envío real de Telegram ni llamadas pagadas.
- La conciliación explícita de resultados inciertos no tiene interfaz; el reintento ordinario la
  rechaza.
- SC-010 (recorrido manual cronometrado), SC-001 y SC-003 de 001 siguen sin ejecutarse y no se
  declaran aprobadas.
- Navegadores distintos de Chrome local y rendimiento formal: pendientes.
- Presupuesto API no aprobado; 003 suspendida y no retomada.

## 8. Siguiente paso

Revisar la evidencia del Corte C y decidir el cierre de 006. No iniciar 007 ni retomar 003.
