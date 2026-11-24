# 006 — Último resultado

**Fecha**: 2026-11-24 (correcciones del Corte C aplicadas)  
**Estado**: Cortes A, B y C implementados y validados localmente. T001–T081 completadas. No se
inició 007 ni se retomó 003. Envío real de Telegram, llamadas pagadas y validaciones humanas
recomendadas siguen pendientes y no se presentan como aprobados.

## 1. Corte A (T001–T034)

Informe ejecutivo inmutable desde una instantánea Qualys confirmada: dataset canónico persistido,
tarjetas, cuatro gráficas ECharts, PDF local de 2–3 páginas e historial. Síntesis opcional con
`claim_refs` y fallback factual. Evidencia: `docs/evidencia/006-corte-a/` y
`docs/evidencia/006-correcciones-corte-a/`.

## 2. Corte B (T035–T056)

Contactos con verificación por código, consentimiento, activación y vínculo por caso; manifiesto
`report-manifest-v1`; confirmación manual invalidable; resumen y PDF independientes con idempotencia
`SHA-256(caso:versión:contacto)`, reclamo atómico, timeout incierto sin reintento e integridad del
PDF. Evidencia: `docs/evidencia/006-corte-b/` y `docs/evidencia/006-correcciones-corte-b/`.

## 3. Corte C (T057–T081)

- Reglas versionadas por caso (`draft`, `active`, `disabled`, `superseded`) con disparador
  `qualys_import_confirmed`, condiciones, política de contenido, `synthesis_policy`, responsable y
  `content_sha256`. Una regla nueva queda desactivada; activar es una autorización previa explícita;
  cambiar contenido o destinatarios crea una versión nueva y exige reactivación; desactivar bloquea.
- Evaluación durable en la misma transacción de confirmación (`notification_rule_evaluations`), con
  `Unique(rule_id, import_id)` y `generation_key = auto:<evaluation.id>`. Staging, vista previa,
  rechazo y cancelación no encolan; reimportar el mismo archivo no duplica.
- Generación con `create_report_version` y recuperación por `generation_key`: si el proceso cae antes
  de guardar `report_version_id`, recupera la misma versión; si cae después, reutiliza versión y
  eventos. No se crea otra versión para eludir la idempotencia.
- Eventos `automatic` con `rule_id`/`rule_version`; revalidación por componente de regla, hash de
  contenido, destinatario, consentimiento, vínculo, manifiesto e integridad del PDF. Se conserva lo
  aceptado y se bloquea lo pendiente con motivo.
- `factual_only` no llama a IA; `ai_if_budget` reutiliza los controles de 005 y, sin autorización,
  cae a informe factual. Sin gasto recurrente ni llamadas pagadas.
- Interfaz en `/cases/{id}/notification-rules`, con formulario, versiones, estados, evaluaciones y
  destinatarios enmascarados; escritorio y móvil verificados.

Migraciones: `b8c9d0e1f2a3` (reglas y evaluaciones) y `c9d0e1f2a3b4` (`recovery_attempts`) sobre
`a7b8c9d0e1f2`. Upgrade/downgrade verificados en base temporal.

## 4. Verificación observada

| Comprobación | Resultado |
|---|---|
| `make check` | **895 passed, 45 deselected** |
| Pruebas del Corte C (unit, contrato, encolado, regresión) | **44 passed** |
| Pruebas focalizadas de las correcciones | **21 passed** |
| Recorrido integrado + navegador de reglas + A + B + PDF | **7 passed** |
| Recorrido integrado + navegador de reglas tras las correcciones | **2 passed** |
| Migración `b8c9d0e1f2a3` | upgrade/downgrade OK |
| `pre-commit run --all-files` | Todos los hooks en verde |

## 5. Evidencia del Corte C

- `docs/evidencia/006-corte-c/README.md`
- `docs/evidencia/006-corte-c/matriz-sc.md`
- `docs/evidencia/006-corte-c/seguridad.md`
- `docs/evidencia/006-corte-c/rules-desktop.png`, `rules-mobile.png`
- `docs/evidencia/006-corte-c/automatic-history-desktop.png`
- `docs/evidencia/006-corte-c/pdf-automatico.pdf` (3 páginas) y `pdf-page-1.png`

## 5.1 Correcciones posteriores (2026-11-24)

- **Reglas sin coincidencias**: antes de generar se cuentan en SQLite las filas de la instantánea
  confirmada que cumplen los filtros exactos de la regla, sin multiplicar por CVE. Si el conteo es
  cero, la evaluación queda `skipped` con `no_matching_records`, sin versión, PDF, síntesis, eventos
  ni llamadas, y la interfaz muestra «Sin registros que cumplan las condiciones». Un cero no se
  presenta como ausencia de vulnerabilidades.
- **Recuperación acotada y operativa**: `recovery_attempts` permite una sola recuperación de una
  reclamación vencida; la segunda deja `failed` con `recovery_exhausted`. La acción
  `POST /cases/{id}/notification-rules/process` recupera y procesa solo ese caso, distingue pendiente,
  ejecución vigente, recuperación agotada y entrega incierta, y no tiene efectos desde GET. Una
  evaluación reclamada por otra ejecución no se apropia; nunca se restablecen ni reenvían componentes
  `requested`, `uncertain` o `accepted`.
- Evidencia: `docs/evidencia/006-correcciones-corte-c/`.

## 6. Fallos corregidos durante el corte

- La clasificación de la evaluación ignoraba un PDF incierto dentro de un evento `partial`; ahora
  registra `delivery_uncertain`.
- Una desactivación durante la ejecución podía sobrescribir `skipped` con `done`; ahora se respeta el
  estado omitido y, si todos los eventos se omitieron, la evaluación registra el motivo real.
- Filtros inválidos (severidad fuera de 1–5 o enums desconocidos) se rechazan con `422`.

## 7. Pendientes reales

- **Envío real de Telegram**: no verificado; todo el corte usa `StubTelegramTransport` y datos
  ficticios.
- **Llamadas pagadas**: no ejecutadas ni habilitado gasto recurrente.
- **SC-010 de 006** (recorrido manual cronometrado < 3 minutos): recomendada, no ejecutada.
- **SC-001 y SC-003 de 001**: revisión humana cronometrada y diez revisiones semánticas, no
  ejecutadas; siguen siendo no bloqueantes.
- **Conciliación explícita de resultados inciertos**: el reintento ordinario la rechaza; la interfaz
  de conciliación no está implementada.
- **Navegadores distintos de Chrome local**: revisión pendiente.
- **Rendimiento formal** de informe/PDF: no medido.
- **Presupuesto API** para DeepSeek/Anthropic: no aprobado.
- 003 sigue suspendida; no se retomó.

## 8. Siguiente paso

Revisar la evidencia del Corte C y decidir el cierre de 006. No ejecutar 007 ni retomar 003.
