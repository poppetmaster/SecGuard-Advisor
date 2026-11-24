# Evidencia — Correcciones del Corte C (006)

**Fecha**: 2026-11-24  
**Alcance**: dos defectos funcionales del Corte C. No se inició 007 ni se retomó 003.  
**Datos**: almacenamiento temporal, datos ficticios y `StubTelegramTransport`. No se enviaron mensajes
reales, no se consumieron APIs pagadas y no se modificó `storage/` ni `storage/demo`.

## 1. Fallo 1 — reglas sin coincidencias

**Causa.** `execute_evaluation` aplicaba los filtros al informe, pero no comprobaba si la instantánea
confirmada tenía registros coincidentes. Una regla con `qid=999999999` generaba informe, PDF y envío
aunque el dataset tuviera cero filas.

**Corrección.**
- `reports/metrics.matching_records` cuenta en SQLite las filas de la instantánea confirmada con los
  filtros exactos de la regla, reutilizando `_filters`/`_count`. No une CVEs ni multiplica filas.
- `execute_evaluation` ejecuta ese conteo antes de `create_report_version`. Si es cero, la evaluación
  queda `skipped` con `reason_code=no_matching_records`; no se crea versión, artefactos, síntesis ni
  `notification_event`, y no se llama al transporte.
- La interfaz muestra «Sin registros que cumplan las condiciones». El mensaje no afirma ausencia de
  vulnerabilidades.
- Con coincidencias se conserva el flujo y los conteos: `qid=900001` cuenta 2 filas del CSV aunque una
  tenga varios CVE.

**Comprobación.**
- `tests/unit/test_rule_no_matches.py`: regla sin coincidencias → `skipped`, 0 versiones, 0 eventos, 0
  llamadas; regla coincidente → entrega normal con conteo 2 sin multiplicar por CVE.
- `tests/contract/test_rule_routes.py::test_process_action_is_scoped_and_reports_no_matching_records`
  verifica el mensaje en la página.

## 2. Fallo 2 — recuperación operativa y acotada

**Causa.** `recover_stale_claims` devolvía a `pending` cualquier reclamación vencida sin registrar
recuperaciones, por lo que una misma evaluación podía recuperarse indefinidamente. Además, solo se
procesaba al confirmar una importación; una reclamación no vencida al arrancar podía quedar `claimed`
para siempre.

**Corrección.**
- Nueva columna `notification_rule_evaluations.recovery_attempts` (migración `c9d0e1f2a3b4`).
  - Primera reclamación vencida: `pending`, `recovery_attempts=1`, `claimed_at=NULL`.
  - Segunda: `failed`, `error_code=recovery_exhausted`, `finished_at`; requiere revisión.
- `recover_stale_claims(factory, case_id=...)` devuelve `RecoverySummary(recovered, exhausted)` y no
  toca componentes: nunca restablece ni reenvía `requested`, `uncertain` o `accepted`.
- `POST /cases/{case_id}/notification-rules/process` recupera las reclamaciones vencidas de ese caso y
  procesa solo sus evaluaciones `pending`, sin exigir otra importación. Responde `200` con un mensaje
  que distingue pendientes, ejecución vigente, recuperación agotada y entrega incierta. Un `GET` nunca
  procesa ni envía.
- Exclusión entre ejecutores: `execute_evaluation` solo continúa si gana el reclamo atómico
  `pending → claimed`; una evaluación ya `claimed` no se apropia. Las reclamaciones vencidas vuelven a
  `pending` solo por la recuperación explícita (arranque o acción operativa).
- Se reutilizan `generation_key`, `report_version_id` y los eventos existentes; el reclamo atómico por
  componente se conserva.

**Comprobación.**
- `tests/unit/test_rule_recovery_operational.py`: primera recuperación permitida y segunda agotada
  persistidas entre sesiones; reclamación no vencida intacta y recuperada después; recuperación con
  resumen aceptado y PDF incierto sin reenvío; dos ejecutores → una versión, un evento y dos llamadas;
  reclamo adicional rechazado.
- `tests/contract/test_rule_routes.py`: acción operativa acotada a un caso, otro caso queda `pending`,
  `GET` sin efectos, y mensajes «Ejecución vigente», «Reclamación vencida», «Recuperación agotada» y
  «Entrega incierta».
- Navegador: `tests/acceptance/test_rules_browser.py` pulsa «Procesar evaluaciones pendientes» y
  verifica el mensaje y la explicación de la recuperación única.

## 3. Migración

`alembic/versions/c9d0e1f2a3b4_add_evaluation_recovery_attempts.py` añade `recovery_attempts` con
`server_default='0'` y `CHECK (recovery_attempts >= 0)`. Upgrade y downgrade verificados sobre base
temporal en `tests/unit/test_notification_rules_migration.py`.

## 4. Comandos y resultados observados

```bash
uv run pytest tests/unit/test_rule_no_matches.py tests/unit/test_rule_recovery_operational.py \
  tests/contract/test_rule_routes.py tests/unit/test_rule_evaluation.py \
  tests/unit/test_notification_rules_migration.py -q
uv run pytest tests/acceptance/test_report_notifications_journey.py \
  tests/acceptance/test_rules_browser.py -q
make check
uv run pre-commit run --all-files
```

| Comprobación | Resultado |
|---|---|
| Pruebas focalizadas de las correcciones | **21 passed** |
| Recorrido integrado + navegador de reglas | **2 passed** |
| `make check` | **895 passed, 45 deselected** |
| `pre-commit run --all-files` | Todos los hooks en verde |
| Migración `c9d0e1f2a3b4` | upgrade/downgrade en base temporal |

## 5. Captura

- `docs/evidencia/006-corte-c/rules-process-desktop.png`: acción «Procesar evaluaciones pendientes» y
  mensaje observado («No había evaluaciones pendientes ni reclamaciones vencidas»).

## 6. Cómo procesar pendientes después de un reinicio

1. Abrir **Reglas automáticas** del caso.
2. Pulsar **Procesar evaluaciones pendientes**.
3. La acción recupera una vez las reclamaciones vencidas de ese caso y procesa sus evaluaciones
   pendientes. Si una evaluación se interrumpe otra vez, queda fallida y pide revisión; no hay
   reintento ciego ni reenvío de componentes aceptados, solicitados o inciertos.
4. Un GET no procesa nada: es necesario el POST explícito.

## 7. Límites

- Sin envío real de Telegram ni llamadas pagadas.
- La conciliación explícita de un resultado incierto sigue sin interfaz; el reintento ordinario la
  rechaza.
- SC-010 (recorrido manual cronometrado), SC-001/SC-003 de 001 y navegadores distintos de Chrome
  siguen pendientes.
