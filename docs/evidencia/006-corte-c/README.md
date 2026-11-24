# Evidencia — 006 Corte C: reglas automáticas y cierre

**Fecha**: 2026-11-24  
**Alcance**: T057–T081. Reglas versionadas por caso, evaluación durable tras confirmar una
importación, generación con `generation_key`, revalidación por componente, cruce de modos y cierre
documental. No se inició 007 ni se retomó 003.  
**Transporte**: exclusivamente `StubTelegramTransport`; datos ficticios y almacenamiento temporal.
No se usaron tokens ni destinos reales, no hubo mensajes externos y no se modificó `storage/` ni
`storage/demo`.

## 1. Qué se implementó

### Reglas y formulario

- `notification_rules` versionada por caso (`draft`, `active`, `disabled`, `superseded`) con
  `trigger_type=qualys_import_confirmed`, `conditions_json`, `content_policy_json`,
  `synthesis_policy`, `author_declared` y `content_sha256`.
- `notification_rule_contacts` conserva los destinatarios de cada versión y no vuelve a pedir sus
  datos: se eligen desde **Contactos y canales**.
- Una regla nueva queda **desactivada**. La activación es una autorización previa explícita y exige
  destinatarios verificados, activos, con consentimiento y vínculo, más un responsable declarado.
- Cambiar destinatarios, condiciones o contenido crea una **versión nueva** y marca la anterior como
  `superseded`; la nueva vuelve a `draft` y exige reactivación. Desactivar bloquea nuevas entregas y
  omite las evaluaciones pendientes con `rule_disabled`.
- La política de contenido fuerza `allow_ip=false`, `allow_internal_names=false`,
  `include_results=false` e `include_case_title=false`; solo `detail_level` e `include_aliases` son
  configurables.
- Formulario con Flowbite local en `/cases/{id}/notification-rules`, integrado en «Caso abierto»,
  con caso, destinatarios enmascarados, disparador, condiciones, contenido autorizado,
  `synthesis_policy`, responsable, versión, estado y fechas. Indicadores de carga y mensajes
  comprensibles.

### Disparador y evaluación durable

- `notification_rule_evaluations` es un outbox: la confirmación de una importación crea una fila por
  regla activa **en la misma transacción**. Vista previa, staging, rechazo y cancelación no crean
  evaluaciones; un rollback no deja huérfanas.
- `Unique(rule_id, import_id)` evita reevaluar la misma importación; reimportar el mismo archivo no
  duplica.
- `generation_key = auto:<evaluation.id>` (único). Los estados son `pending`, `claimed`, `done`,
  `skipped`, `failed`; una reclamación vencida (>120 s) vuelve a `pending` una vez.

### Generación y entrega

- Se reutiliza `create_report_version` con el dataset canónico, tarjetas, gráficas y PDF. La web y el
  PDF consumen la misma versión persistida.
- La versión se crea o recupera por `generation_key`: si el proceso cae antes de guardar
  `report_version_id`, el reintento recupera la misma versión; si cae después, reutiliza versión y
  eventos. Nunca se crea otra versión para eludir la idempotencia.
- Los eventos se crean con `mode=automatic`, `rule_id` y `rule_version`; la autorización es la regla
  activa, sin confirmación manual ficticia.
- El ejecutor del Corte B se reutiliza con reclamo atómico por componente. Antes del resumen y del
  PDF se revalidan regla activa y versión vigente, hash de contenido, destinatario incluido,
  verificación, consentimiento, vínculo, manifiesto del destinatario e integridad del PDF. Si cambia
  una autorización, se conserva lo aceptado y lo pendiente queda `skipped` con motivo.
- Manual y automático comparten `SHA-256(caso:versión:contacto)`; no se reenvían componentes
  aceptados, solicitados o inciertos. Un timeout incierto no se reintenta automáticamente.
- Las llamadas al transporte ocurren fuera de transacciones SQLite de escritura.

### Síntesis

- `factual_only` no llama a ningún proveedor (probado con un generador que falla si se invoca).
- `ai_if_budget` reutiliza los controles de 005; sin autorización externa devuelve informe factual y
  no llama al proveedor. No se habilitó gasto recurrente ni se hicieron llamadas pagadas.

### Interfaz

- Reglas activas/desactivadas, condiciones, destinatarios enmascarados, versión, evaluaciones y
  resultados por componente. «Aceptado por Telegram» no se presenta como entregado ni leído.
- Navegación de escritorio y móvil conservada.

## 2. Migración

`alembic/versions/b8c9d0e1f2a3_add_notification_rules.py` crea `notification_rules`,
`notification_rule_contacts` y `notification_rule_evaluations` con sus restricciones
(`Unique(case_id, version)`, `Unique(rule_id, import_id)`, `generation_key` único, FK a
`report_versions`). Upgrade y downgrade verificados sobre base temporal en
`tests/unit/test_notification_rules_migration.py`.

## 3. Comandos y resultados observados

```bash
uv run pytest tests/unit/test_notification_rules_migration.py \
  tests/unit/test_notification_rules.py tests/unit/test_rule_evaluation.py \
  tests/integration/test_import_rule_enqueue.py tests/unit/test_rule_executor.py \
  tests/unit/test_rule_recovery.py tests/unit/test_rule_generation_crash.py \
  tests/unit/test_rule_revalidation.py tests/unit/test_cross_mode_delivery.py \
  tests/unit/test_automatic_synthesis_policy.py tests/contract/test_rule_routes.py \
  tests/acceptance/test_006_regression.py -q
uv run pytest tests/acceptance/test_report_notifications_journey.py \
  tests/acceptance/test_rules_browser.py tests/acceptance/test_manual_notification_browser.py \
  tests/acceptance/test_report_browser.py tests/integration/test_report_pdf.py -q
make check
uv run pre-commit run --all-files
```

| Comprobación | Resultado |
|---|---|
| Pruebas del Corte C (unit, contrato, encolado y regresión) | **44 passed** |
| Recorrido integrado + navegador de reglas + A + B + PDF | **7 passed** |
| `make check` | **886 passed, 45 deselected** |
| `pre-commit run --all-files` | Todos los hooks en verde |
| Migración `b8c9d0e1f2a3` | upgrade/downgrade en almacenamiento temporal |

## 4. Capturas

- `rules-desktop.png`: formulario de regla, versión activa y estados.
- `rules-mobile.png`: la misma página en móvil.
- `automatic-history-desktop.png`: historial con modo «Automático», regla aplicada y aceptación del
  proveedor.

## 5. Fallos corregidos durante la implementación

1. La clasificación final de la evaluación solo miraba `event.status`; un evento `partial` con el PDF
   incierto se registraba como `delivery_partial`. Se corrigió para inspeccionar los componentes y
   registrar `delivery_uncertain`.
2. Si una regla se desactivaba durante la ejecución, la evaluación en curso podía sobrescribir
   `skipped` con `done`. Ahora la evaluación respeta el estado `skipped` y, si todos los eventos
   quedaron omitidos, registra el motivo real en lugar de un resultado parcial ficticio.
3. Los filtros con severidad fuera de 1–5 o enums desconocidos se rechazan con `422`; no se aceptan
   claves de prioridad P1–P4.
4. El autor de activación puede reutilizar el responsable declarado al crear la regla, pero la
   activación sigue exigiendo un valor no vacío.

## 5.1 Verificación de P1–P4 y de `Fixed` (T079)

```bash
grep -rEn "\bP[1-4]\b" src/secguard_advisor/reports src/secguard_advisor/notifications \
  src/secguard_advisor/web/templates/notifications src/secguard_advisor/web/templates/reports
```

Resultado observado: solo aparecen textos que aclaran que **no** se usan prioridades P1–P4
(`reports/synthesis.py`, `notifications/rules.py`, `notifications/_rule_form.html`,
`reports/print.html`). No hay campos, etiquetas ni cálculos funcionales de prioridad. `Fixed` se
mantiene separado de los pendientes como antecedente histórico (`tests/unit/test_report_metrics.py`,
plantillas de informe y tarjeta «Fixed (antecedente histórico)» del PDF).

## 6. Decisiones

- La ejecución automática corre después del commit de confirmación, en la misma solicitud, para que
  el estado quede persistido y recuperable. Una reclamación vencida vuelve a `pending`, pero no se
  reejecuta sola al arrancar.
- La política de contenido del Corte C nunca habilita IP, nombres internos, Results ni el título del
  caso; se aplica al dataset persistido y, por lo tanto, al manifiesto.
- `reason_code` de la evaluación registra también el resultado acotado de la entrega
  (`delivery_partial`, `delivery_uncertain`); los estados por componente siguen siendo la evidencia
  principal.

## 6.1 Correcciones posteriores (2026-11-24)

Dos defectos se corrigieron después: reglas sin coincidencias (ahora `skipped` con
`no_matching_records`, sin generación ni envío) y recuperación acotada con acción operativa
«Procesar evaluaciones pendientes». La evidencia vigente está en
`docs/evidencia/006-correcciones-corte-c/`; la tabla de resultados de este documento corresponde al
corte original.

## 7. Límites y pendientes reales

- Sin envío real de Telegram: no se usó token ni destino reales.
- No se ejecutaron llamadas pagadas ni se habilitó gasto recurrente.
- La conciliación explícita de un resultado incierto sigue sin interfaz; el reintento ordinario la
  rechaza.
- SC-001 (recorrido humano cronometrado) y SC-003 (diez revisiones semánticas) de 001 siguen sin
  ejecutarse y no se presentan como aprobadas.
- La revisión en navegadores distintos de Chrome local sigue pendiente.
