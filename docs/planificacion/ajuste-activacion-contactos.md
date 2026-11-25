# Ajuste — activación de contactos de Telegram

**Fecha**: 2026-11-25
**Alcance**: corrección mínima del formulario de estado de contactos y de los vínculos por caso.
Sin cambios de esquema, sin migraciones, sin envíos reales y sin tocar bases ajenas.

## 1. Causa

Tres defectos convivían en el mismo formulario.

1. **Opción seleccionada y deshabilitada.** En `templates/contacts/index.html` la opción
   `value="verified"` se marcaba `selected` cuando el contacto estaba verificado y además llevaba
   `disabled` siempre. El navegador no envía el valor de una opción deshabilitada, así que el campo
   `status` llegaba vacío en el POST de un contacto verificado.
2. **Valor por defecto que inventaba estado.** La ruta `POST /settings/contacts/{id}/status` declaraba
   `status: str = Form("unverified")`. Con el campo omitido, la aplicación degradaba el contacto a
   `unverified` y después `set_active` lo rechazaba con «No se activa un contacto sin verificar». El
   error era real: la restricción de activación es correcta, el estado se corrompía antes de evaluarla.
   El orden de las llamadas agravaba el diagnóstico: `set_contact_status` se ejecutaba antes de
   `set_active`, así que el mensaje culpaba a una verificación que sí existía.
3. **Vínculos por caso.** La casilla «Autorizado» se renderizaba con `checked` fijo, sin mirar el
   vínculo guardado, y la ruta usaba `authorized: str = Form("on")`. Con ese valor por defecto, un
   formulario enviado con la casilla desmarcada (campo ausente) se interpretaba como autorizado: era
   imposible retirar la autorización desde la interfaz.

Además, el selector solo marcaba `selected` en la opción «Verificado», de modo que un contacto
`revocado` o `desactivado` mostraba «Sin verificar» como estado actual: el formulario no representaba
el estado persistido.

## 2. Corrección

| Archivo | Cambio |
|---|---|
| `src/secguard_advisor/web/templates/contacts/index.html` | El selector marca `selected` en la opción que coincide con el estado actual y «Verificado» solo se deshabilita cuando el contacto no tiene verificación registrada (`contact.can_select_verified`). Texto de ayuda: «Verificado» no se otorga desde el selector |
| `src/secguard_advisor/web/templates/contacts/index.html` | La casilla «Autorizado» se marca solo si el caso está en `contact.cases`, es decir, si el vínculo persistido está autorizado |
| `src/secguard_advisor/web/routes/contacts.py` | `_contacts_view` expone `can_select_verified = contact.verified_at is not None` |
| `src/secguard_advisor/web/routes/contacts.py` | `contacts_status` recibe `status: str \| None = Form(None)` y solo aplica el estado cuando llega un valor; si se omite, conserva el persistido |
| `src/secguard_advisor/web/routes/contacts.py` | `contacts_case_link` recibe `authorized: str = Form("")`; la ausencia de la casilla ahora equivale a no autorizado |

Lo que **no** cambió:

- `set_contact_status` sigue rechazando `verified` sin `verified_at`: la verificación continúa
  dependiendo del código, aunque se fabrique el valor a mano o con `curl`.
- `set_active` sigue exigiendo `status == "verified"` y `consent_status == "granted"`.
- No se modificó el esquema ni el modelo de datos.

## 3. Pruebas de regresión

`tests/contract/test_contact_activation_routes.py` (8 pruebas, sin red externa):

| Prueba | Qué fija |
|---|---|
| `test_verified_contact_activates_and_keeps_verification` | Contacto verificado con consentimiento se activa; `status` y `verified_at` intactos |
| `test_omitted_status_keeps_persisted_verification` | POST sin `status` conserva el estado verificado y activa |
| `test_activation_rejected_without_verification` | Sin verificación: 422, `active` en falso, también con `status` omitido |
| `test_activation_rejected_without_consent` | Con verificación y consentimiento pendiente: 422 «No se activa un contacto sin consentimiento» |
| `test_selector_cannot_forge_verification` | POST `status=verified` sobre contacto sin verificar: 422 «La verificación solo la registra el desafío»; el HTML no habilita la opción |
| `test_verified_contact_renders_selectable_current_status` | El HTML de un contacto verificado trae «Verificado» seleccionado y habilitado |
| `test_case_authorization_saved_and_withdrawn` | Guardar (`authorized=on`) y retirar (campo ausente) el vínculo, con la casilla reflejando el estado |
| `test_authorized_links_are_rendered_per_contact` | Dos contactos: solo el autorizado aparece marcado |

`tests/acceptance/test_contact_activation_browser.py` (1 prueba de integración): Chrome headless sobre
uvicorn en puerto libre, `StubTelegramTransport` y almacenamiento temporal del `report_context`.
Valida en el navegador real: valor y habilitación del selector, activación con la casilla «Activo»,
ausencia de error, guardado y retiro del vínculo, persistencia tras recargar y desactivación sin
perder la verificación. Capturas: `docs/evidencia/ajuste-activacion-contactos/`.

`tests/contract/test_contact_activation_guards.py` (4 pruebas): rollback cuando se degrada el estado y
falla la activación, rechazo de estados desconocidos o mal escritos, render del estado revocado y
recorrido completo activación → vínculo → `eligible_contacts`, incluido el retiro del vínculo. La
tercera prueba fija además la decisión documentada en §5 sobre un contacto revocado con verificación
previa.

### Evidencia RED/GREEN

Las pruebas se ejecutaron contra el código original revirtiendo solo los dos archivos corregidos
(`git checkout --` y luego `git apply` del parche guardado):

| Ejecución | Resultado |
|---|---|
| Contrato sobre código original | **4 failed, 4 passed** (fallan omisión de estado, render del estado actual y los dos de vínculos) |
| Contrato con la corrección | **8 passed** |
| Navegador sobre código original | **1 failed** en `status_select.evaluate(...selectedIndex.disabled) is False` |
| Navegador con la corrección | **1 passed** |

## 4. Comandos y resultados observados

```bash
uv run ruff check tests/contract/test_contact_activation_routes.py tests/acceptance/test_contact_activation_browser.py
uv run pytest tests/contract/test_contact_activation_routes.py -q
uv run pytest tests/acceptance/test_contact_activation_browser.py -q
uv run pytest tests/contract/test_contact_verification_routes.py tests/contract/test_contact_activation_routes.py tests/contract/test_templates.py tests/acceptance/test_006_regression.py tests/acceptance/test_contact_activation_browser.py tests/acceptance/test_manual_notification_browser.py -q
make check
uv run pre-commit run --all-files
```

| Comando | Resultado |
|---|---|
| Ruff sobre las pruebas nuevas | All checks passed |
| `tests/contract/test_contact_activation_routes.py` | 8 passed |
| `tests/contract/test_contact_activation_guards.py` | 4 passed |
| `tests/acceptance/test_contact_activation_browser.py` | 1 passed |
| Suite afectada (6 archivos) | 20 passed en 14.77 s |
| `make check` | 912 passed, 49 deselected en 32.64 s |
| `pre-commit run --all-files` | verde |

## 5. Límites de la validación

- Transporte simulado (`StubTelegramTransport`) en todas las ejecuciones: no se enviaron mensajes ni
  códigos reales.
- Almacenamiento temporal de pytest; no se leyeron claves ni se abrieron bases de datos del entorno
  del usuario.
- Solo Chrome local (el `channel="chrome"` que ya usa la suite). No se validó en otros navegadores.
- `import` de reglas: la casilla `include_aliases` de `templates/notifications/_rule_form.html` se
  renderiza con `checked` fijo y la ruta usa `Form("on")`, el mismo patrón que este defecto. Se
  detectó al revisar plantillas y **no se modificó**: queda fuera del alcance pedido y no tiene
  prueba que lo cubra.
- **Decisión abierta para el responsable:** un contacto `revocado` o `desactivado` que conserva
  `verified_at` puede volver a `verified` desde el selector sin un código nuevo, porque la opción se
  habilita con la verificación registrada (el mismo criterio que aplica el servidor). Antes esto era
  imposible: la opción estaba siempre deshabilitada. Se considera reversión de un cambio manual de
  estado, no una verificación nueva, y queda fijado por prueba. Si el criterio debe ser más estricto
  —exigir código al reactivar— alcanza con habilitar la opción solo cuando
  `contact.status == "verified"`.
- `status=""` se trata como omitido y conserva el estado. El `<select>` no tiene opción vacía, así que
  ningún formulario real envía ese valor.

## 6. Observación de higiene de pruebas

`tests/acceptance/test_manual_notification_browser.py` y `tests/acceptance/test_006_regression.py`
regeneran capturas dentro de `docs/evidencia/006-corte-b/` y
`docs/evidencia/006-correcciones-corte-b/`, que están versionadas. Al ejecutar la suite afectada esas
capturas aparecieron como modificadas; se restauraron con `git checkout --` y el árbol quedó limpio.
No forma parte de este ajuste y no se cambió ese comportamiento.

## 7. Verificación independiente

Revisión independiente y de solo lectura sobre el commit `f37d6f2`, con el código base `6e02fc8` en una
copia temporal (`git archive`), `PYTHONPATH` apuntando a la copia y sin modificar el espacio de trabajo.

| Afirmación | Veredicto |
|---|---|
| C1 Activación de verificado con consentimiento conserva la verificación | PASS |
| C2 Estado omitido conserva el persistido | PASS (en el base falla: 422 y degradación a `unverified`) |
| C3 El selector representa el estado y no fabrica verificación | PASS (forjar `verified` → 422) |
| C4 Restricciones de activación preservadas | PASS (rollback deja la fila intacta) |
| C5 Vínculo refleja lo guardado y la ausencia retira la autorización | PASS |

- **Bloqueantes: ninguno.**
- Pruebas ejecutadas por el verificador: contrato `8 passed` en el candidato y `4 failed, 4 passed` en
  el base; navegador `1 passed` en el candidato y `1 failed` en el base, en la aserción de opción
  seleccionada deshabilitada; suite de 6 archivos `20 passed`; suite rápida `908 passed`.
- Sus guardas adicionales se incorporaron como `tests/contract/test_contact_activation_guards.py`
  (**4 passed**) y se ejecutaron en este espacio de trabajo antes de integrarlas.
- El verificador no ejecutó `make check` ni `pre-commit`; esta sesión sí los ejecutó y sus resultados
  son los de la tabla §4.
