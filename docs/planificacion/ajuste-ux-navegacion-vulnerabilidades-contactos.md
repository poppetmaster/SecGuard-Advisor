# Ajuste UX — navegación, vulnerabilidades y destinatarios

**Fecha**: 2026-11-25
**Alcance**: S1–S8 de
`odd/tasks/ajuste-ux-navegacion-vulnerabilidades-contactos.md`.
**Datos**: ficticios y almacenamiento temporal de pytest. Sin envíos, sin códigos, sin llamadas pagadas y
sin leer claves. `storage/`, `demo-007` y los contactos reales no se modificaron.

## 1. Problemas resueltos

| Problema | Estado |
|---|---|
| Menú plano sin jerarquía, sin acordeones y con «Administración» en medio | Árbol de tres grupos con Administración al final y acordeones accesibles |
| «Informe ejecutivo» quedaba activo en las páginas de notificaciones porque cuatro rutas usaban `section="reports"` | Esas rutas usan `section="notifications"`; el detalle y la preparación de envío resaltan «Informes y notificaciones» |
| `Contactos y canales` desplegaba **todos** los casos por contacto, con una consulta por contacto y la lista completa de casos cargada | Se eliminó el despliegue; conteo de vinculaciones en una sola consulta agrupada y vista «Ver vinculaciones» bajo demanda |
| No existía forma de gestionar destinatarios por caso desde el caso | Nueva sección `Destinatarios` con búsqueda y paginación en servidor, autorización y retiro solo para el caso actual |
| Tarjetas de vulnerabilidades con lenguaje distinto al informe y sin alcance declarado | Tarjetas con el macro compartido `metric_card` y alcance explícito |
| Tabla sin altura máxima, sin encabezado fijo, sin paginación y con aviso ambiguo de filas limitadas | Contenedor con desplazamiento, `thead` fijo, paginación en servidor y rango de filas visible |
| Advertencia ambigua «N registros requieren revisión de estado o indicadores» | Bloque «Registros con información por aclarar» con cuatro cifras separadas y total sin duplicar |
| Frase técnica del dataset en la interfaz del informe e insignia global «Escenario educativo» | Frase retirada de la UI, insignia eliminada y etiqueta contextual «Datos de demostración» |

## 2. Árbol final del menú

```text
Casos
  Listado de casos
  Nuevo caso

Caso actual: <título del caso>        (solo dentro de un caso)
  Resumen
  Documentos
  Consulta documental
  Vulnerabilidades
    Registros y carga
    Informe ejecutivo
    Informes y notificaciones
    Reglas automáticas
  Destinatarios

Administración                        (siempre al final)
  Configuración de IA
  Uso y comparativos de IA
  Contactos y canales
```

- Cada grupo es un `<button type="button">` con `aria-expanded` y `aria-controls`; el panel tiene el id
  referenciado. Los botones no navegan ni envían formularios.
- El servidor abre los antecesores de la sección activa; `navigation.js` aplica ese estado a los paneles
  y alterna al pulsar. Sin JavaScript todos los paneles quedan visibles y navegables.
- Los ids de panel llevan prefijo (`nav-…` / `mobile-nav-…`) porque el menú se renderiza dos veces: barra
  lateral y drawer móvil.
- El bloque del caso no lista otros casos; el título se trunca con `title` completo.
- Drawer móvil intacto: `#nav-toggle`, foco al abrir, `Escape`, retorno de foco, trampa de Tab y cierre
  en `pageshow`.

## 3. Rutas y archivos

Rutas nuevas:

| Ruta | Método | Qué hace |
|---|---|---|
| `/cases/{case_id}/destinations` | GET | Destinatarios del caso: búsqueda por alias o chat, filtro `only=authorized\|pending`, paginación de 20 |
| `/settings/contacts/{contact_id}/links` | GET | Vinculaciones persistidas del contacto, búsqueda por título del caso y paginación de 20 |

Rutas modificadas: `POST /cases/{case_id}/contacts/{contact_id}` acepta `next=destinations` opcional y
responde 303 conservando la query; sin ese campo mantiene la respuesta 200 anterior. Las cuatro llamadas
de `routes/notifications.py` pasan de `section="reports"` a `section="notifications"`.

Archivos:

- Navegación: `web/navigation.py` (sin cambios de contrato), `templates/components/navigation.html`,
  `templates/base.html`, `web/static/js/navigation.js`, `web/routes/notifications.py`.
- Contactos y destinatarios: `web/routes/contacts.py`, `notifications/contacts.py`,
  `templates/contacts/index.html`, `templates/contacts/links.html`,
  `templates/destinations/index.html`.
- Vulnerabilidades: `web/routes/vulnerabilities.py`, `vulnerabilities/queries.py`,
  `templates/vulnerabilities/_summary.html`, `_table.html`, `_panel.html`,
  `templates/components/metric_card.html`, `templates/reports/_cards.html` y el import de
  `templates/reports/view.html`.
- Textos: `templates/reports/index.html`, `templates/reports/print.html`,
  `templates/cases/detail.html`, `templates/cases/list.html`.
- Estilos: `web/static/css/app.css` regenerado con `make assets`.
- Pruebas: `tests/contract/test_navigation.py`, `test_contacts_index.py`, `test_destinations.py`,
  `test_vulnerabilities_routes.py`, `test_vulnerability_table.py`,
  `test_contact_activation_routes.py`, `test_case_detail.py`, `test_cases_routes.py`,
  `tests/acceptance/test_contact_activation_browser.py`, `tests/acceptance/test_ux_browser.py`.
- Documentación: `AGENTS.md`, `README.md`, `odd/tasks/…-contactos.md` y este informe.

Sin cambios de esquema, sin migraciones nuevas (`alembic heads` no se alteró).

## 4. Filtros, paginación y métricas

- **Alcance explícito.** Cada tarjeta declara «Filtros activos» o «Instantánea completa». En la vista de
  consulta con filtros aplicados se rotula «Filtros activos»; sin filtros, «Instantánea completa». La
  tarjeta de repeticiones y manifiesto se rotula «Instantánea completa, sin filtros aplicados» porque sus
  cifras son de registro completo.
- **Tres estados de indicadores.** Positivo, negativo/no informado e indeterminado se renderizan siempre,
  con ceros explícitos; una celda vacía del CSV se normaliza a indeterminado, nunca a negativo.
- **Paginación de tabla.** `PER_PAGE = 50`, parámetro `page` fuera de los filtros de hallazgos,
  `offset` keyword-only con default 0 en `imported_result`/`_items`. Los conteos se calculan sobre el
  conjunto filtrado completo, no sobre la página. Los enlaces conservan `import_id`, todos los filtros y
  `page`. Se muestra «Mostrando filas X–Y de Z coincidencias».
- **Límite de herramienta intacto.** `findings_query` mantiene `DEFAULT_LIMIT=20` y `MAX_LIMIT=100`; su
  límite de detalle no se usa como paginación de tabla.
- **Registros por aclarar.** Cuatro cifras: estado desconocido, explotabilidad indeterminada, malware
  indeterminado y total afectado. El total es `manual_review_rows`, el OR existente sobre las tres
  condiciones, así que cada registro cuenta una vez. Las categorías pueden coincidir y no se suman.
  `status_group=manual_review` sigue filtrando solo estados desconocidos; los indicadores conservan sus
  filtros propios.
- **Búsqueda y paginación de contactos.** Índice de contactos con 2 sentencias SQL (conteo agrupado) y
  destinatarios con 4, sin consultas dentro de bucles; la vista de vinculaciones usa búsqueda y
  `LIMIT/OFFSET` en SQL.
- **Aislamiento.** Filtros, instantánea seleccionada e historial siguen por caso; autorizar en un caso no
  crea vínculos en otros y no se autorizan casos futuros.

## 5. Pruebas y resultados observados

| Comprobación | Resultado |
|---|---|
| `make check` | **947 passed, 49 deselected** en 36.28 s |
| `make assets` | exit 0; Tailwind 4.3.5, CSS regenerado |
| `tests/contract/test_navigation.py` | 24 passed |
| `tests/contract/test_contacts_index.py` + `test_destinations.py` | 16 passed |
| `tests/contract/test_contact_activation_routes.py` | 8 passed (migradas a Destinatarios) |
| `tests/contract/test_vulnerabilities_routes.py` + `test_vulnerability_table.py` | 21 passed |
| Lote de vulnerabilidades (8 archivos) | 36 passed |
| `tests/acceptance/test_ux_browser.py` | 1 passed en 21.12 s (escritor) y 20.88 s (repetición del responsable) |
| Suites de navegador afectadas (8 archivos) | **13 passed** en 47.81 s |
| `uv run pre-commit run --all-files` | verde |

Cobertura destacada de `test_ux_browser.py`: árbol y orden de grupos; acordeón sin navegación con
`aria-expanded` y `aria-controls`; teclado `Enter`/`Espacio` con foco retenido; cuatro rutas con la
opción activa correcta; antecesores abiertos en visita directa; drawer 390 y 320 con foco, `Escape` y
retorno; ausencia de desborde horizontal de página; tabla con desplazamiento interno real y `thead` fijo;
paginación 50/10 con filtro conservado tras paginar y recargar; destinatarios con 303, casilla persistida
y aislamiento entre casos; cifras 4/4/4/9 sobre 60 registros; consola sin errores, sin `pageerror` y
todas las peticiones a `127.0.0.1`; textos retirados y «Datos de demostración» presente.

RED observado antes de implementar: 8 fallos de árbol y etiquetas, 2 fallos del bug de sección, 12 fallos
de tarjetas/tabla/panel y 14 fallos de las rutas nuevas de contactos.

**Interpretación de `aria-current`:** por página hay 3 apariciones: dos son el mismo enlace activo en los
dos renderizados del menú (barra lateral y drawer, preexistentes) y una es el `<span>` final de la ruta de
navegación, donde el atributo es semántica estándar de migas. La prueba exige exactamente un enlace activo
por renderizado del menú, con el rótulo esperado, y ningún tercer enlace. No se retiró el atributo del
pan de migas porque no es una opción de menú.

## 6. Capturas

`docs/evidencia/ajuste-ux/`:

- `01-navegacion-escritorio.png` — árbol completo a 1440, Administración al final.
- `02-acordeon-vulnerabilidades.png` — grupo colapsado sin cambiar de URL.
- `03-vulnerabilidades-tarjetas.png` — tarjetas con alcance y bloque «Registros con información por aclarar».
- `04-tabla-desplazada.png` — desplazamiento vertical y horizontal con encabezado fijo.
- `05-destinatarios.png` — un contacto autorizado y otro no elegible con su motivo.
- `06-navegacion-movil-390.png` y `07-navegacion-movil-320.png` — drawer abierto.
- `08-tabla-movil-390.png` — tabla desplazada sin desborde de página.

## 7. Pendientes y limitaciones reales

- Validación solo en Chrome local (`channel="chrome"`). No se probaron Safari, Firefox ni Edge.
- No se ejecutaron envíos reales de Telegram, códigos ni llamadas a proveedores pagados.
- `eligible_contacts()` sigue resolviendo el vínculo por contacto en la ruta de entrega (comportamiento
  previo, no tocado); las páginas nuevas no lo invocan por fila.
- El escaneo de accesibilidad es manual y por aserciones: no se ejecutó un auditor automatizado (axe ni
  similar).
- La regla `include_aliases` de las reglas automáticas conserva el patrón `checked` fijo con
  `Form("on")`; queda fuera de este alcance y sin prueba que lo cubra.
- Las capturas versionadas de 006 se regeneraron al correr sus suites y se restauraron; siguen mostrando
  la interfaz anterior y no se reescribieron.
- Sin cambios de arquitectura ni de proceso: no se modificó la constitución. El macro compartido y la
  paginación en servidor son convenciones de interfaz dentro de los principios existentes (Tailwind y
  Flowbite locales, Jinja2 y HTMX, sin CDN ni framework nuevo).

## 8. Reinicio conservando el almacenamiento actual

```bash
make install                            # solo si cambió el entorno
make qdrant-up                          # servidor documental local
uv run alembic upgrade head             # no hay migraciones nuevas en este ajuste
make assets                             # solo si se editan plantillas o CSS
SECGUARD_REVIEWER_NAME="Nombre" make dev # reutiliza storage/ tal como está
```

Para la instancia de demostración, sin tocar `storage/`:

```bash
make demo-007-prepare    # idempotente; valida antes de escribir
make demo-007            # http://127.0.0.1:8001
make demo-007-status     # solo lectura
```

Detener el servidor conserva los datos. Este ajuste no borra ni migra registros: casos, documentos,
importaciones, instantáneas, informes, contactos, vínculos, reglas, eventos y evaluaciones permanecen.
