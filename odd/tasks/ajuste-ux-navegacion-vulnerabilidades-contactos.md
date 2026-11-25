# ODD — Mejora integrada de navegación, vulnerabilidades y destinatarios

Objetivo: menú jerárquico con acordeones accesibles, destinatarios por caso sin cargar todo el
directorio, tarjetas y tabla de vulnerabilidades legibles, presentación clara de registros por aclarar
y limpieza de textos.
Rama: `main` local. Entrega: commits locales por unidad, sin push. Runner: `uv run pytest` + `make check`
+ `make assets` + Playwright con Chrome local.
Estado: en curso.

## Specs

### S1 — Navegación jerárquica con acordeones

Estructura exacta del menú:

```text
Casos
  Listado de casos
  Nuevo caso

Caso actual: [nombre del caso]
  Resumen
  Documentos
  Consulta documental
  Vulnerabilidades
    Registros y carga
    Informe ejecutivo
    Informes y notificaciones
    Reglas automáticas
  Destinatarios

Administración
  Configuración de IA
  Uso y comparativos de IA
  Contactos y canales
```

- «Administración» DEBE aparecer al final.
- El bloque del caso actual SOLO aparece cuando existe un caso en contexto.
- «Registros y carga» abre la sección existente de vulnerabilidades: filtros, registros, botón de carga
  e historial de importaciones.
- No se duplican enlaces ni se agregan pantallas vacías.
- Acordeones accesibles con `<button>` reales, `aria-expanded` y `aria-controls`.
- Al entrar por URL directa o recargar, se abren automáticamente los antecesores de la opción activa.
- Se resalta únicamente el enlace correspondiente con `aria-current="page"`.
- «Informes y notificaciones» DEBE incluir sus páginas de detalle y de preparación de envío, y
  distinguirse de las rutas del informe ejecutivo para no dejar dos opciones activas.
- Los botones de acordeón no navegan.
- Se conserva el drawer móvil, el foco, `Escape`, el retorno de foco y la navegación por teclado.
- Se mantienen el caso y los parámetros pertinentes al navegar.
- No se renderiza una lista de todos los casos dentro del menú.

### S2 — Contactos y destinatarios por caso

`Administración → Contactos y canales`:

- Se conservan registro, verificación mediante código, consentimiento y activación.
- Se elimina el despliegue de todos los casos por contacto.
- «Ver vinculaciones» es una vista bajo demanda, con búsqueda y paginación real en servidor, que
  muestra solo las vinculaciones existentes.
- Se evitan consultas que carguen todos los casos por cada contacto.

`Caso actual → Destinatarios`:

- Busca contactos existentes y autoriza o retira su vinculación exclusivamente al caso actual.
- Muestra estado, consentimiento, activación y motivo de no elegibilidad.
- Usa búsqueda y paginación en servidor; no carga todo el directorio.
- Conserva íntegramente las vinculaciones ya guardadas y no autoriza casos futuros automáticamente.
- Los formularios reflejan el estado persistido, incluidas las casillas desmarcadas.
- Envíos manuales y reglas automáticas siguen mostrando solo contactos elegibles y autorizados para
  ese caso.
- No se cambia la verificación por código ni se debilitan sus controles.

### S3 — Tarjetas de vulnerabilidades

- Reutilizan el lenguaje visual y los componentes del informe ejecutivo: jerarquía tipográfica,
  espaciado, colores, iconos y bordes.
- Presentación consistente de total, estados, severidades, explotabilidad, malware y coincidencia de
  ambos indicadores.
- Se mantienen los cálculos existentes; no se recalculan métricas en JavaScript.
- Cada cifra indica si corresponde al total de la instantánea o al resultado de los filtros activos.
- No se mezclan cifras filtradas y globales sin rotular su alcance.
- Los indicadores distinguen positivo, negativo/no informado e indeterminado; un vacío no se convierte
  en negativo.

### S4 — Tabla de vulnerabilidades

- Contenedor con altura máxima y desplazamiento vertical y horizontal.
- Encabezados fijos durante el desplazamiento vertical.
- La página completa no se desborda horizontalmente.
- Columnas con anchuras legibles, alineación y densidad consistentes.
- Textos largos con acceso accesible al contenido completo.
- Se conserva la paginación existente; si falta y hace falta para limitar filas, se implementa
  paginación en servidor.
- El límite del detalle de `findings_query` no se confunde con la paginación de la tabla.
- Filtros, instantánea seleccionada y parámetros se conservan al paginar, recargar y volver de un
  detalle.
- Se muestra la cantidad total de coincidencias y el rango de filas visibles.
- Se conserva el aislamiento entre casos y la selección histórica.
- No se añade otra biblioteca de tablas ni un framework de frontend.

### S5 — Registros con información por aclarar

- Título: «Registros con información por aclarar».
- Explicación: «Incluye registros con estado desconocido o con información de explotabilidad o malware
  indeterminada. No significa que las vulnerabilidades estén sin verificar ni que exista malware
  confirmado.»
- Se muestran por separado: estado desconocido, explotabilidad indeterminada, malware indeterminado y
  total de registros afectados contando cada registro una sola vez.
- Se aclara que las categorías pueden coincidir y no deben sumarse.
- Las cantidades se calculan sobre el alcance indicado en pantalla, respetando los filtros.
- No se hardcodea 654 ni valores del CSV de referencia.
- `status_group=manual_review` filtra estados desconocidos; los indicadores indeterminados tienen sus
  propios filtros y el primero no incluye automáticamente todos los indicadores indeterminados.

### S6 — Limpieza de textos

- Se retira de la interfaz del informe ejecutivo: «La vista web y el PDF consumen el mismo dataset
  calculado en SQLite».
- Esa explicación técnica se conserva en documentación interna.
- Se retira la insignia global «Escenario educativo» de la cabecera y no se repite como etiqueta
  decorativa.
- Para datos ficticios se conserva la identificación breve y contextual «Datos de demostración».
- Se conserva la procedencia real de importaciones Qualys y documentos.
- No se cambian silenciosamente títulos, descripciones ni contenido registrado por el usuario.
- La retirada de etiquetas no presenta datos ficticios como reales.

### S7 — Validación

- Selección activa y apertura de acordeones en todas las secciones, incluidas URLs directas y páginas
  de detalle.
- Destinatarios: búsqueda, paginación, autorización y retirada preservando contactos y permisos.
- Contacto no elegible: motivo visible y exclusión del envío.
- Tabla con volumen suficiente para comprobar ambos desplazamientos, encabezados fijos, paginación y
  conservación de filtros e instantánea.
- Métricas y unión de registros por aclarar sin duplicar conteos.
- Estados vacíos y errores.
- Persistencia de formularios e indicadores tras reemplazos HTMX.
- Regresión del flujo de carga, informe y preparación de envío.
- Playwright en Chrome real: escritorio 1440 px y móvil 390/320 px; acordeones, menú móvil, teclado y
  foco; ausencia de desbordamiento horizontal; consola y recursos locales; capturas de navegación,
  vulnerabilidades, tabla desplazada y destinatarios.
- Almacenamiento de prueba separado y datos ficticios. No se modifica `storage/`, `demo-007` ni
  contactos reales. Sin envíos, códigos ni documentos a Telegram. Sin leer ni exponer claves. Sin CSV
  privados, bases ni identificadores reales en Git.
- Se ejecutan los controles de calidad aplicables y se recompilan los recursos CSS. Todo fallo
  atribuible a este cambio se corrige antes de finalizar.

### S8 — Entrega y evidencia

- Documentación actualizada sin declarar funciones o pruebas no ejecutadas.
- Si cambia una decisión de arquitectura o proceso, se registra conforme a la constitución.
- Informe consolidado en
  `docs/planificacion/ajuste-ux-navegacion-vulnerabilidades-contactos.md` con: problemas resueltos,
  árbol final del menú, rutas y archivos modificados, comportamiento de filtros/paginación/métricas,
  pruebas y resultados observados, ubicación de capturas, pendientes y limitaciones, e instrucción de
  reinicio conservando el almacenamiento actual.
- Resumen breve en consola y evidencia suficiente en archivos.
- Sin push, sin publicación, sin avanzar a otra funcionalidad.

## Tasks

| ID | Spec | Ruta | Estado | Evidencia / commit |
|---|---|---|---|---|
| T1 | S1, S6 (insignia) | Delegada — escritor U1 | **hecha** | `test_navigation.py` 24 passed; lote de contrato 73 passed; `node --check` exit 0. RED: 8 fallos de árbol, 2 del bug de sección. Sin commit todavía |
| T2 | S2 | Delegada — escritor U2 | **hecha** (con seguimiento) | 15 pruebas nuevas en verde; páginas acotadas (índice 2 sentencias, destinatarios 4). Conflicto de pruebas migrado por el padre. Seguimiento: redirección 303 al enviar desde Destinatarios |
| T3 | S3, S4, S5 | Delegada — escritor U3 | **hecha** | 21 pruebas propias en verde; lote de 8 archivos 36 passed; `wide=True` aplicado. RED: 12 fallos. Unión probada con fila sintética 1/1/1 → total 1 |
| T4 | S6 | Inline | **hecha** | Casos e informe 19 passed; frase retirada; etiquetas «Datos de demostración»; insignia de cabecera en T1 |
| T5 | S7 | Inline | **hecha** | `make assets` exit 0 (Tailwind 4.3.5, 110 ms); CSS regenerado y versionado |
| T6 | S7 | Delegada — Playwright | **hecha** | 1 passed 21.12 s; repetición del responsable 20.88 s; 8 capturas en `docs/evidencia/ajuste-ux/` |
| T7 | S7 | Inline | **hecha** | `make check` 947 passed / 49 deselected; suites de navegador 13 passed; pre-commit verde |
| T8 | S8 | Inline | **hecha** | Informe en `docs/planificacion/ajuste-ux-navegacion-vulnerabilidades-contactos.md`; AGENTS/README actualizados; 4 commits locales |

Contratos fijados para las rutas nuevas (T2), que T1 enlaza desde el menú:

- `GET /cases/{case_id}/destinations?q=&page=&only=` → sección `destinations`.
- `GET /settings/contacts/{contact_id}/links?q=&page=` → vista «Ver vinculaciones».
- `POST /cases/{case_id}/contacts/{contact_id}` se conserva tal cual para autorizar y retirar.
- `PER_PAGE` de destinatarios y de vinculaciones: 20.

Evidencia de ruteo: S1 y S2 son independientes de S3–S5 por superficie de archivos; T4 no comparte
archivos con T1–T3 (solo `reports/index.html`, `reports/print.html` y `cases/*`, que ningún escritor
toca). Los tres escritores se lanzan juntos con superficies disjuntas declaradas y el padre conserva
git. `reports/view.html` queda en la superficie de T3 únicamente por el import del macro compartido.

## Log

### L1 — Solicitud original (2026-11-25)

> Implementa una mejora integrada de navegación y presentación en SecGuard Advisor, incluyendo la
> gestión de destinatarios por caso.
>
> Trabaja sobre el repositorio actual. Lee AGENTS.md, la constitución y los componentes existentes que
> afectan este ajuste. Reutiliza FastAPI, Jinja2, HTMX, Tailwind, Flowbite gratuito y la biblioteca de
> gráficas instalada.
>
> Realiza la implementación y su validación en este mismo trabajo. No reinicies el proceso completo de
> planificación de funcionalidades. Conserva los datos existentes, las autorizaciones, los contratos de
> envío y los cálculos de vulnerabilidades.
>
> 1. NAVEGACIÓN JERÁRQUICA CON ACORDEONES …
> 2. CONTACTOS Y DESTINATARIOS POR CASO …
> 3. TARJETAS DE VULNERABILIDADES …
> 4. TABLA DE VULNERABILIDADES …
> 5. EXPLICACIÓN DE REGISTROS CON DATOS POR REVISAR …
> 6. LIMPIEZA DE TEXTOS …
> 7. VALIDACIÓN …
> 8. ENTREGA Y EVIDENCIA …

Los requisitos completos están transcritos en `## Specs` (S1–S8) sin pérdida de condiciones; no se
añadieron requisitos que la solicitud no pidiera.

### L2 — Corrección de instrucción a U1 (2026-11-25)

El brief de T1 decía que «Vulnerabilidades» era un grupo con un único hijo, mientras S1 lista cuatro
hojas dentro del grupo: Registros y carga, Informe ejecutivo, Informes y notificaciones y Reglas
automáticas. El escritor siguió S1, que es la fuente autoritativa. Sin cambio de alcance.

### L3 — Ajuste a U3 (2026-11-25)

Se añadió a T3 el requisito de marcar `wide=True` en el contexto de la sección de vulnerabilidades para
que la tabla use el contenedor ancho (`base.html:79`), sin tocar otras rutas.

### L4 — Conflicto entre S2 y dos pruebas heredadas (2026-11-25)

S2 elimina el despliegue de todos los casos por contacto en `/settings/contacts`. Dos pruebas escritas
en la sesión anterior (`test_case_authorization_saved_and_withdrawn` y
`test_authorized_links_are_rendered_per_contact`) localizaban esos formularios en el índice y fallaban
con `substring not found`. El padre las migró a `/cases/{case_id}/destinations` (estado persistido de la
casilla y aislamiento entre contactos con `q=`); no se restauró la UI eliminada ni se debilitó la
cobertura. Archivo del padre: `tests/contract/test_contact_activation_routes.py` (**8 passed**).

### L5 — Seguimiento a U2 (2026-11-25)

El POST de vinculación devolvía el cuerpo del índice de contactos al enviar desde Destinatarios. Se
pidió un `next=destinations` opcional que responde 303 preservando `q/only/page`, sin cambiar la
respuesta 200 cuando el campo falta (pruebas existentes).

### L6 — Integración observada (2026-11-25)

- `make assets` regeneró `src/secguard_advisor/web/static/css/app.css` con las utilidades nuevas
  (`max-h-[32rem]`, `min-w-[72rem]`, `min-w-40/64`, `max-w-40/64`) y retiró la regla de la insignia.
- `make check`: **947 passed, 49 deselected** (antes 912; +35 de contrato).
- Suites de navegador existentes: 11 passed y 1 failed atribuible a este cambio
  (`test_contact_activation_browser.py` seguía buscando los formularios de caso en el índice de
  contactos). Migrada a `/cases/{id}/destinations`; ahora **1 passed**.
- Las capturas versionadas de 006 se regeneraron al correr esas suites y se restauraron con
  `git checkout -- docs/evidencia`. No se reescribió evidencia de incrementos anteriores.

### L7 — Cierre (2026-11-25)

- `make assets` exit 0; `make check` **947 passed, 49 deselected**; `pre-commit --all-files` verde.
- Suites de navegador afectadas: **13 passed** (incluye `test_ux_browser.py`, 21 s).
- Informe consolidado con árbol, rutas, métricas, resultados, capturas, límites y reinicio.
- Sin cambios de esquema ni de arquitectura; la constitución no se modifica y el informe lo justifica.

### L8 — Corrección tras revisión del usuario (2026-11-25)

Reportes del usuario: tabla mal visualizada, menú sin comportamiento de acordeón y bloque ámbar
percibido como alerta masiva. Reproducción en Chrome real con 60 filas ficticias:
- tabla con filas de 89 px por envoltura de texto y sin `colgroup`; texto completo solo en `title`;
- acordeones funcionando uno a uno pero **sin exclusividad entre hermanos**;
- bloque de 734 px, ámbar, 4 tarjetas grandes, 0 despliegues y 0 enlaces.

Descartado con evidencia: JS no cargado, ids duplicados, `aria-controls` roto, estilos que anulan
`hidden`, controladores duplicados y Flowbite conectado.

Corregido: bloque «Información disponible del reporte» por motivo persistido con `details` y enlaces a
filtros (nuevo filtro de servidor `reason`, conservando instantánea, filtros y paginación); tabla con
`colgroup`, `table-fixed`, 70vh, encabezado fijo, filas compactas y `details` accesible; menú con
exclusividad de hermanos y sin cerrar antecesores.

Resultados: `make check` **950 passed, 50 deselected**; suites de navegador afectadas **12 passed**;
`test_ux_browser.py` **1 passed**; `make assets` y pre-commit verdes. Informe: sección 9 de
`docs/planificacion/ajuste-ux-navegacion-vulnerabilidades-contactos.md`.
