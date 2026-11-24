# Feature Specification: Aceptación integrada y preparación de la demostración

**Feature Branch**: `main`

**Created**: 2026-11-24

**Status**: Draft

**Input**: User description: "Crea la funcionalidad 007 de SecGuard Advisor: «Aceptación integrada y preparación de la demostración»…"

## Contexto y límites de esta especificación

007 no agrega capacidades de producto: demuestra y documenta lo ya construido en 001, 002, 004, 005 y
006. La línea base es la implementación local aceptada de esos incrementos, incluidas las
correcciones finales de 006 (`c0f6a6c` y `e7afc4e`). 003 sigue suspendida y no se retoma aquí.

La demostración debe ejecutarse sobre una **instancia separada** con datos públicos o ficticios. No se
modifican `storage/`, `storage/demo` ni otras bases existentes. Las pruebas locales usan el transporte
simulado de Telegram; las pruebas reales con proveedores de IA y con un chat de Telegram de prueba se
especifican pero **no se ejecutan** en este paso.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Recorrer la demostración completa en una instancia separada (Priority: P1)

Una persona prepara una instancia de demostración claramente identificada y, siguiendo la guía, recorre
desde la interfaz: caso, documentos, consulta con cita y seguimiento con memoria, importación Qualys,
consulta de hallazgos, informe ejecutivo con PDF, notificación manual, regla automática (coincidente y
no coincidente) e historial con evidencia y recuperación de pendientes.

**Why this priority**: Es el objetivo central de 007: demostrar el recorrido completo sin depender de
pasos manuales sobre la base de datos ni de datos de una empresa real. Sin esto no hay aceptación
integrada que presentar.

**Independent Test**: Preparar la instancia desde cero con el procedimiento documentado, ejecutar el
recorrido completo en menos de 15 minutos y conservar capturas y salidas como evidencia, sin editar la
base de datos a mano.

**Acceptance Scenarios**:

1. **Given** una instancia de demostración recién preparada, **When** se ejecuta el procedimiento de
   preparación, **Then** la instancia queda lista y no se modifican `storage/`, `storage/demo` ni otras
   bases existentes.
2. **Given** la instancia preparada, **When** se recorre el guion de 15 minutos, **Then** cada paso se
   completa desde la interfaz y produce el resultado descrito en la guía.
3. **Given** la instancia detenida y vuelta a arrancar, **When** se abre el caso de demostración,
   **Then** se conservan caso, documentos, instantáneas, versiones de informe, contactos y eventos.

---

### User Story 2 - Demostrar las garantías del sistema (Priority: P2)

La persona demuestra aislamiento entre casos, persistencia tras reinicio, indisponibilidad de Qdrant,
ausencia de coincidencias en una regla, revocación de un destinatario y un resultado incierto que no se
reenvía a ciegas. También demuestra que procesar pendientes no duplica entregas.

**Why this priority**: La rúbrica exige demostrar, no solo describir. Estas garantías son las que
distinguen un prototipo confiable de una demo frágil.

**Independent Test**: Ejecutar cada escenario de garantía sobre la instancia de demostración y registrar
el resultado esperado (bloqueo, omisión, aviso o conservación de estado) en la evidencia.

**Acceptance Scenarios**:

1. **Given** dos casos con documentos y vulnerabilidades, **When** se consulta uno, **Then** no aparece
   contenido del otro.
2. **Given** la instancia preparada, **When** se detiene y se vuelve a arrancar, **Then** el historial y
   los datos del caso se conservan.
3. **Given** Qdrant detenido, **When** se intenta consultar, **Then** la aplicación informa la
   indisponibilidad sin inventar respuestas ni mezclar fuentes.
4. **Given** una regla activa con filtros sin coincidencias, **When** se confirma una importación,
   **Then** la evaluación queda omitida con motivo y no se genera informe ni envío.
5. **Given** un destinatario revocado antes de un componente, **When** se intenta enviar, **Then** se
   bloquea sin llamada externa y sin afectar a destinatarios que conservan permisos.
6. **Given** un resultado incierto, **When** se intenta reintentar o procesar pendientes, **Then** no se
   reenvía y se exige revisión explícita.
7. **Given** evaluaciones pendientes tras un reinicio, **When** se usa la acción de procesamiento,
   **Then** se procesan solo las del caso y no se duplican entregas.

---

### User Story 3 - Mostrar la selección de generador y su consumo (Priority: P3)

Desde Administración se muestra la selección de generador (Ollama local, DeepSeek y Claude) y el panel
de uso con proveedor, modelo, solicitudes, tokens, latencia y costo cuando exista evidencia. Las claves
permanecen fuera del repositorio y un proveedor configurado no se presenta como ganador.

**Why this priority**: La comparación de generadores es parte de la rúbrica, pero 007 solo demuestra la
configuración y la evidencia disponible; no ejecuta una evaluación externa nueva.

**Independent Test**: Abrir la configuración de IA y el panel de uso, cambiar de proveedor sin guardar
claves en el repositorio y comprobar que los campos sin evidencia se muestran como no disponibles.

**Acceptance Scenarios**:

1. **Given** la instancia de demostración, **When** se abre Administración, **Then** se ven Ollama
   local, DeepSeek y Claude como opciones explícitas.
2. **Given** el panel de uso, **When** se consulta, **Then** muestra proveedor, modelo, solicitudes,
   tokens, latencia y costo cuando existan datos, y marca claramente lo no disponible.
3. **Given** claves presentes en el entorno, **When** se abre la interfaz, **Then** ninguna clave se
   muestra en pantalla, SQLite, capturas ni evidencia.
4. **Given** la configuración actual, **When** se presenta la comparación, **Then** no se declara un
   proveedor ganador sin una evaluación comparable.

---

### User Story 4 - Actualizar la guía y la matriz para la sustentación (Priority: P3)

Se actualiza la guía de estudio y demostración en Markdown con imágenes relativas, arquitectura
realmente implementada, guion de 60 segundos y recorrido de 15 minutos, y se prepara su exportación a
PDF. Se agrega una matriz breve de problema, datos, evidencia, costos y correspondencia con la rúbrica,
distinguiendo lo comprobado, lo pendiente y el trabajo futuro.

**Why this priority**: Es el material que permite revisar y sustentar el proyecto, pero depende de que
el recorrido y la evidencia existan.

**Independent Test**: Revisar la guía en Markdown, exportarla a PDF y comprobar que las imágenes y los
diagramas se ven legibles; revisar que la matriz no afirme cumplimiento no observado.

**Acceptance Scenarios**:

1. **Given** la guía actualizada, **When** se abre en Markdown, **Then** todas las imágenes usan rutas
   relativas y corresponden a la arquitectura y la interfaz implementadas.
2. **Given** la guía exportada a PDF, **When** se revisa, **Then** conserva imágenes y diagramas
   legibles.
3. **Given** la matriz, **When** se recorre, **Then** cada fila distingue implementación comprobada,
   validación pendiente o trabajo futuro, con evidencia o ausencia declarada.
4. **Given** la rúbrica disponible, **When** se presenta la correspondencia, **Then** no se inventa
   cumplimiento académico ni aprobación del equipo.

---

### User Story 5 - Separar las pruebas externas pendientes (Priority: P3)

Se documenta, sin ejecutarlo, qué exige una prueba real con proveedores de IA y un envío real de
resumen y PDF a un chat de Telegram de prueba: autorización explícita, presupuesto, destinatario,
contenido permitido y evidencia esperada.

**Why this priority**: Evita confundir la aceptación local simulada con una validación externa real y
deja el trabajo futuro listo para autorizarse.

**Independent Test**: Leer el plan de pruebas externas y comprobar que distingue requisitos, costo y
responsable, y que no se ejecutó ninguna llamada pagada ni envío real.

**Acceptance Scenarios**:

1. **Given** el documento de pruebas externas, **When** se revisa, **Then** separa aceptación local,
   proveedores reales y Telegram real, con requisitos de autorización y presupuesto.
2. **Given** claves presentes, **When** se revisa el estado, **Then** se declara que su existencia no
   implica autorización ni ejecución.
3. **Given** este paso, **When** se cierra 007, **Then** no se ejecutaron llamadas pagadas ni envíos
   reales y así queda registrado.

---

### Edge Cases

- La instancia de demostración no existe, está incompleta o fue creada con otra versión del esquema.
- Se ejecuta el procedimiento de preparación dos veces: no debe duplicar casos, documentos, instantáneas
  ni evaluaciones.
- Qdrant no está disponible al arrancar o se cae durante el recorrido.
- Ollama o el modelo local no están disponibles: la consulta documental falla con un mensaje claro.
- La regla automática no tiene coincidencias o fue desactivada entre la confirmación y el envío.
- El destinatario pierde consentimiento o vínculo entre el resumen y el PDF.
- El proceso se reinicia durante una generación o una entrega; la evaluación queda recuperable.
- El panel de uso no tiene datos de un proveedor: debe mostrar «no disponible», no cero inventado.
- La exportación a PDF rompe rutas relativas o pierde diagramas.
- Se apunta por error el procedimiento a `storage/` o `storage/demo`.
- Las validaciones humanas recomendadas de 001 no se ejecutan: no bloquean la demostración.
- El ensayo humano del recorrido de 15 minutos no se realiza: se registra como pendiente no bloqueante.
- Se intenta provocar una caída o un estado incierto desde la interfaz: no existe ese control; la prueba
  es técnica y usa infraestructura aislada.
- Una imagen de la guía falta o Chrome no la carga: la exportación falla con un mensaje claro y no
  genera un PDF incompleto.

## Requirements *(mandatory)*

### Instancia de demostración

- **FR-001**: El sistema MUST ofrecer una instancia de demostración separada, persistente entre
  reinicios y claramente identificada, con raíz de almacenamiento propia.
- **FR-002**: La preparación de la instancia MUST ser reproducible e idempotente, con documentos
  públicos o ficticios y un CSV Qualys ficticio. MUST validar raíz e identidad en modo **solo
  lectura**, inicializar el marcador de la instancia autorizada **después** de validar y **antes** de
  Alembic, y solo entonces migrar y preparar datos. MUST rechazar `storage/`, sus descendientes y
  cualquier base existente ajena a 007, sin escribir en ellas.
- **FR-003**: La preparación MUST NOT modificar `storage/`, `storage/demo` ni otras bases existentes.
- **FR-004**: La instancia MUST conservar caso, documentos, conversación (mensajes y checkpoints),
  instantáneas, versiones de informe y PDF, contactos, reglas, eventos y evaluaciones después de un
  reinicio.
- **FR-005**: La instancia MUST identificarse como escenario educativo y no contener datos privados de
  una empresa real. Su configuración MUST fijar explícitamente Ollama con el modelo local vigente y el
  transporte de Telegram `stub`, persistida en la nueva instancia; MUST NOT heredar un proveedor
  externo ni modificar la configuración de otras instancias.

### Recorrido reproducible

- **FR-006**: Una persona MUST poder crear o recuperar un caso general de ciberseguridad empresarial
  desde la interfaz.
- **FR-007**: El recorrido MUST permitir cargar documentos y comprobar que quedan disponibles para la
  recuperación.
- **FR-008**: El recorrido MUST incluir una pregunta con cita verificable y una pregunta de seguimiento
  que use la memoria del caso.
- **FR-009**: El recorrido MUST incluir la importación y confirmación de un CSV Qualys ficticio.
- **FR-010**: El recorrido MUST incluir una consulta de vulnerabilidades mediante la herramienta de
  hallazgos.
- **FR-011**: El recorrido MUST incluir la generación del informe ejecutivo con tarjetas, gráficas y
  PDF.
- **FR-012**: El recorrido MUST incluir la preparación y confirmación de una notificación manual con el
  transporte simulado.
- **FR-013**: El recorrido MUST demostrar una regla automática ante una importación coincidente y su
  omisión ante una importación sin coincidencias.
- **FR-014**: El recorrido MUST incluir la consulta de historial, evidencia y recuperación de pendientes
  sin duplicados.
- **FR-015**: Los pasos del recorrido normal MUST ejecutarse desde la interfaz, sin edición manual de la base de datos. La preparación de la instancia puede usar los servicios existentes y las pruebas de fallo son técnicas; MUST NOT agregarse controles de producto para provocar caídas o estados inciertos.

### Generador y consumo

- **FR-016**: Administración MUST mostrar la selección explícita entre Ollama local, DeepSeek y Claude.
- **FR-017**: Las claves MUST permanecer fuera del repositorio y no mostrarse en interfaz, SQLite,
  capturas ni evidencia.
- **FR-018**: El panel de uso MUST registrar proveedor, modelo, solicitudes, tokens, latencia y costo
  cuando exista evidencia disponible, y marcar lo no disponible sin inventar valores.
- **FR-019**: La demostración MUST NOT declarar un proveedor ganador sin una evaluación comparable y MUST conservar y distinguir la evidencia de 005 (pruebas realizadas, resultados parciales y aceptación pendiente) de las pruebas externas nuevas, que no están autorizadas en 007.

### Garantías demostradas

- **FR-020**: La demostración MUST comprobar aislamiento entre casos.
- **FR-021**: La demostración MUST comprobar persistencia tras reinicio.
- **FR-022**: La demostración MUST comprobar el comportamiento ante indisponibilidad de Qdrant con un
  mensaje claro y sin respuestas inventadas.
- **FR-023**: La demostración MUST comprobar que una regla sin coincidencias no genera informe ni envío
  y registra el motivo.
- **FR-024**: La demostración MUST comprobar que la revocación de un destinatario bloquea antes de una
  llamada externa sin afectar a otros destinatarios.
- **FR-025**: La demostración MUST comprobar que un resultado incierto no se reenvía a ciegas y que los
  componentes aceptados se conservan.
- **FR-026**: La demostración MUST comprobar que el procesamiento de pendientes se limita al caso y no
  duplica entregas.

### Materiales de presentación

- **FR-027**: La guía de estudio y demostración MUST actualizarse en Markdown con imágenes relativas,
  arquitectura realmente implementada, guion de 60 segundos y recorrido de 15 minutos.
- **FR-028**: La guía MUST poder exportarse a PDF conservando imágenes y diagramas legibles.
- **FR-029**: MUST existir una matriz breve de problema, datos, evidencia, costos y correspondencia con
  la rúbrica disponible.
- **FR-030**: La matriz MUST distinguir implementación comprobada, validación pendiente y trabajo
  futuro, y MUST NOT inventar cumplimiento académico.
- **FR-031**: La evidencia de 007 MUST registrar comandos, resultados observados, capturas, limitaciones
  y pendientes reales.

### Pruebas externas

- **FR-032**: La aceptación local con transporte simulado MUST distinguirse de las pruebas reales con
  proveedores de IA y del envío real a un chat de Telegram de prueba.
- **FR-033**: Las pruebas externas MUST declarar requisitos de autorización explícita, presupuesto y
  destinatario; la existencia de claves MUST NOT interpretarse como autorización.
- **FR-034**: En este paso MUST NOT ejecutarse ninguna llamada pagada ni envío real de mensajes.

### Restricciones de alcance

- **FR-035**: 003 MUST permanecer suspendida y MUST NOT introducirse la priorización P1–P4.
- **FR-036**: MUST NOT agregarse correo, WhatsApp ni nuevos canales.
- **FR-037**: MUST NOT enviarse información privada de Qualys ni derivados a servicios externos.
- **FR-038**: Las validaciones humanas recomendadas de 001 MUST seguir siendo no bloqueantes.
- **FR-039**: La demostración MUST reutilizar informes, gráficas, contactos, reglas y panel de consumo
  existentes.
- **FR-040**: MUST NOT agregarse pruebas redundantes ni funciones ajenas a la demostración.
- **FR-041**: La preparación por comandos, el recorrido normal por interfaz y las pruebas técnicas de fallo MUST documentarse por separado; las pruebas de indisponibilidad MUST usar infraestructura aislada de demostración o pruebas y MUST NOT detener servicios compartidos ni alterar otras instancias.
- **FR-042**: La verificación de aislamiento MUST usar rutas temporales y comprobaciones de archivos y datos; MUST NOT usar `git status` como prueba de que un directorio ignorado no cambió.
- **FR-043**: El contacto ficticio MUST aprovisionarse solo después de validar que se trabaja en la instancia 007 y con transporte simulado; ese mecanismo MUST NOT habilitarse en formularios ni en instancias normales.
- **FR-044**: La exportación de la guía MUST comprobar que Chrome cargó efectivamente todas las imágenes (`naturalWidth > 0`) y que el PDF tiene contenido visible; el diagrama MUST renderizarse como imagen, sin suponer que Mermaid se imprime.

### Key Entities *(include if feature involves data)*

- **Instancia de demostración**: raíz de almacenamiento separada, identificable y persistente, con su
  base, documentos, corpus e instantáneas.
- **Conjunto de datos de demostración**: documentos públicos o ficticios, caso sintético y CSV Qualys
  ficticio.
- **Recorrido de aceptación**: secuencia de pasos de interfaz y resultados esperados.
- **Evidencia de aceptación**: capturas, comandos, salidas, fechas y limitaciones observadas.
- **Registro de uso de IA**: proveedor, modelo, solicitudes, tokens, latencia y costo cuando exista.
- **Plan de pruebas externas**: autorización, presupuesto, destinatario, contenido permitido y evidencia
  esperada.
- **Guía y matriz**: materiales de estudio, demostración y correspondencia con la rúbrica.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: El recorrido de 15 minutos es un objetivo de presentación. Un ensayo humano completo es
  recomendado y no bloqueante; cualquier duración realmente observada se registra por separado y se
  etiqueta como humana o automatizada, sin convertir el ensayo en una nueva aprobación obligatoria.
- **SC-002**: La preparación de la instancia produce cero cambios en `storage/`, `storage/demo` y otras
  bases existentes.
- **SC-003**: Tras un reinicio se conserva el 100 % del caso, documentos y fragmentos, conversación
  (mensajes y checkpoints), instantáneas, versiones de informe y PDF, contactos, reglas, eventos y
  evaluaciones de la demostración.
- **SC-004**: El 100 % de los escenarios de garantía (aislamiento, Qdrant caído, sin coincidencias,
  revocación, resultado incierto, pendientes sin duplicados) produce el resultado esperado y queda
  registrado.
- **SC-005**: La guía contiene imágenes con rutas relativas y los guiones de 60 segundos y 15 minutos; la
  exportación verifica que Chrome cargó todas las imágenes y el PDF conserva imágenes y diagramas
  legibles, con contenido visible.
- **SC-006**: La matriz cubre problema, datos, evidencia, costos y rúbrica, y el 100 % de sus filas
  declara implementación comprobada, validación pendiente o trabajo futuro con evidencia o ausencia.
- **SC-007**: Las pruebas externas quedan documentadas con autorización, presupuesto y destinatario; se
  ejecutan cero llamadas pagadas y cero envíos reales en este paso.
- **SC-008**: El panel de uso muestra los seis campos requeridos cuando hay evidencia y marca
  explícitamente lo no disponible; no se declara proveedor ganador y se conserva la evidencia de 005
  sin presentarla como aceptación externa cerrada.
- **SC-009**: Una segunda ejecución de la preparación no duplica casos, documentos, instantáneas ni
  evaluaciones.

## Out of Scope

- Nuevas capacidades de producto o cambios de arquitectura.
- Retomar 003 o introducir prioridades P1–P4.
- Correo, WhatsApp, mesa de ayuda o canales distintos de Telegram.
- Llamadas pagadas a proveedores externos y envíos reales de Telegram.
- Producción de video, diseño gráfico nuevo o publicación del repositorio.
- Declarar aprobación académica, del equipo o del profesor.

## Assumptions

- La línea base son 001, 002, 004, 005 y 006 implementados localmente, con sus correcciones.
- La instancia de demostración usa Ollama, EmbedingGemma y Qdrant locales para la aceptación real.
- El transporte de Telegram es el doble; no hay token ni destino reales en este paso.
- Chrome y Node locales están disponibles para generar y revisar el PDF.
- Los datos de demostración son públicos o ficticios y están rotulados como escenario educativo.
- La raíz de la instancia será un directorio nuevo, ignorado por Git, fuera de `storage/` y
  `storage/demo`; el nombre exacto se decide en la planificación.
- La exportación de la guía reutiliza el renderizado local a PDF ya usado por los informes.
- Las validaciones humanas de 001 (recorrido cronometrado y revisiones semánticas) siguen pendientes y
  no bloquean 007.
- 005 ya produjo evidencia de evaluación de proveedores el 2026-11-23 (Ollama 6/10, DeepSeek 6/9,
  Anthropic 4/9 sobre escenarios congelados; S08 bloqueado en externos). Esa evidencia se conserva y
  se etiqueta como parcial; la aceptación externa sigue pendiente y 007 no ejecuta pruebas externas
  nuevas.
- El recorrido de 15 minutos es un objetivo de presentación; su ensayo humano es recomendado y no
  bloqueante. Las duraciones automatizadas y humanas se registran por separado.

## Dependencies

- 001: casos, documentos, recuperación, conversación, memoria y citas.
- 002: importación Qualys, instantáneas y `findings_query`.
- 004: Qdrant local y reconstrucción del índice.
- 005: configuración de generador, panel de uso y controles de autorización y presupuesto.
- 006: informe ejecutivo, contactos, envío manual, reglas automáticas y recuperación de pendientes.
- Corpus público verificado y utilidades de preparación existentes.
- Chrome/Node locales para el PDF.

## Decisiones registradas y pendientes

| ID | Decisión | Estado | Valor por defecto propuesto |
|---|---|---|---|
| D-01 | Nombre y ubicación de la raíz de la instancia de demostración | Pendiente de planificación | Directorio nuevo `demo-007/` en la raíz, ignorado por Git, fuera de `storage/` |
| D-02 | Herramienta de exportación de la guía a PDF | Pendiente de planificación | Reutilizar Chrome/Playwright local desde HTML, sin CDN |
| D-03 | Documentos públicos concretos de la demostración | Pendiente de planificación | Subconjunto del corpus verificado + documentos ficticios del caso |
| D-04 | Proveedor y presupuesto para la prueba real de IA | Pendiente de autorización del responsable | Ninguno aprobado; no se ejecuta |
| D-05 | Chat de Telegram de prueba y autorización de envío real | Pendiente de autorización del responsable | Ninguno aprobado; no se ejecuta |
| D-06 | ¿Se graba video del guion de 60 segundos? | Pendiente de decisión | Guion escrito y ensayo oral; video opcional |

## Fuera de la aceptación local

- **Proveedores reales de IA**: requieren autorización explícita por corrida, presupuesto aprobado,
  contenido público o ficticio y registro de proveedor, modelo, tokens, latencia y costo. No se ejecuta
  en este paso.
- **Telegram real**: requiere token configurado fuera del repositorio, chat de prueba acordado y
  autorización explícita del envío de resumen y PDF. No se ejecuta en este paso.
