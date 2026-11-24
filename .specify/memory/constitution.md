# SecGuard Advisor Constitution

## Core Principles

### I. Propósito y alcance

SecGuard Advisor es un agente consultor **defensivo** para ciberseguridad empresarial. Ayuda a
consultar documentación, analizar reportes de vulnerabilidades mediante herramientas y apoyar
decisiones con evidencia verificable. Es configurable por contexto organizacional.

- El alcance DEBE cubrir consulta documental con evidencia, análisis de vulnerabilidades mediante
  herramientas, apoyo a decisiones y acciones operativas controladas. La seguridad de sistemas de
  IA es un caso posible cuando corresponda, no un requisito para usar el producto.
- El producto DEBE producir recomendaciones sujetas a revisión humana, con evidencia rastreable y
  límites declarados.
- El producto NO DEBE ejecutar remediaciones, modificar sistemas, aprobar informes ni adjudicar
  prioridades por cuenta propia.
- Las acciones operativas externas, si existen, DEBEN seguir el principio XIV: preparar,
  previsualizar, confirmar, ejecutar y registrar evidencia. No son remediaciones automáticas.
- El producto NO DEBE certificar cumplimiento ni presentarse como auditor o certificador.
- El producto NO DEBE incluir capacidades ofensivas ni explotación.
- Los escenarios organizacionales y hallazgos educativos sintéticos DEBEN identificarse como
  sintéticos en interfaz, base de datos y documentación. Nunca se presentan como datos de una
  empresa real.

*Razón*: el valor del producto está en fundamentar decisiones y ejecutar acciones acotadas con
control humano, no en sustituir al responsable que las toma ni en certificar su organización.

### II. Construcción reproducible

- Python DEBE estar fijado en `.python-version` y en `requires-python`. La versión vigente es
  un parámetro revisable (ver «Stack técnico y parámetros revisables»).
- La gestión de entornos y dependencias DEBE hacerse solo con `uv`. Se prohíben `pip` y
  `requirements.txt`. `uv.lock` DEBE versionarse.
- El código DEBE usar src-layout (`src/secguard_advisor/`) con backend de build `uv_build`.
- La calidad DEBE automatizarse con Ruff (lint y formato), pre-commit y pytest, expuestos en
  targets de `Makefile`. El CI DEBE ejecutar los mismos targets que el entorno local.
- Los commits DEBEN seguir Conventional Commits, en un solo idioma y en imperativo. No se
  agrega atribución de IA.
- La documentación y la interfaz DEBEN estar en español. El código, los identificadores, los
  nombres de tablas y los comentarios DEBEN estar en inglés.
- Un cambio de versión de Python o de una dependencia crítica DEBE identificar primero la
  causa de la incompatibilidad y registrarse en el registro de decisiones.

*Razón*: un entorno reproducible es condición para que la evidencia académica y la demo sean
verificables por terceros.

### III. Arquitectura modular

- La aplicación DEBE ser un monolito modular con responsabilidades separadas: interfaz,
  configuración, casos, ingesta, recuperación, agente, herramientas, persistencia y evaluación.
- La interfaz DEBE usar FastAPI para rutas y servicios, Jinja2 para plantillas y HTMX para
  solicitudes y actualizaciones parciales.
- Tailwind CSS y Flowbite (versión gratuita) DEBEN servirse localmente y estar versionados. No
  se permite CDN en la interfaz.
- LangChain DEBE cubrir procesamiento documental, embeddings y recuperación. LangGraph DEBE
  cubrir conversación, memoria, herramientas y flujo controlado.
- SQLite DEBE conservar el estado y la procedencia: casos, activos, hallazgos, mensajes,
  revisiones, trabajos y ejecuciones. SQLite es la fuente de verdad.
- El índice vectorial DEBE ser derivado y reconstruible. Eliminar el índice NO DEBE perder datos de
  negocio ni procedencia. Qdrant es el backend único e implementado de recuperación documental desde
  004, **implementado y aceptado localmente** en el Corte 6; Chroma queda como referencia histórica
  fuera del producto y sus archivos se conservan.
- 004 reconstruye Qdrant desde cero desde los fragmentos persistidos. NO migra ni exporta vectores
  de Chroma, NO implementa escritura dual y NO mantiene una selección permanente entre backends.
- El diseño vigente de 004 es **Qdrant en servidor local persistente mediante Docker Compose**, con
  acceso limitado al equipo local, implementado y aceptado localmente en el Corte 6. El modo embebido
  se usa solo en pruebas y no sustituye la aceptación contra el servidor. Servidor 1.20.0, cliente
  `qdrant-client==1.20.0`, métrica coseno y `embeddinggemma` de 768 dimensiones.
- Qdrant es una dependencia de infraestructura local, no un microservicio de dominio. NO se añaden
  microservicios ni infraestructura distribuida al alcance inicial.
- El índice DEBE conservar procedencia, versiones, resolución de citas, aislamiento entre casos y
  corpus público compartido. La reconstrucción limpia DEBE verificar integridad y completitud antes
  de declarar el índice listo; NO se exige comparación con Chroma ni retorno a Chroma.
- La reconstrucción NO DEBE exigir volver a subir documentos si los fragmentos están disponibles.
  Los vectores NO se suponen persistidos en SQLite: se regeneran con el mismo modelo y dimensión
  local vigentes. Los archivos y datos Chroma existentes NO se borran en 004.
- El cambio de índice de 004 NO DEBE cambiar simultáneamente el modelo de embeddings. La dependencia
  actual de Ollama para embeddings es independiente del futuro cambio de generador.
- Los módulos DEBEN comunicarse por interfaces definidas, no leyendo directamente las tablas de
  otro módulo.

*Razón*: la separación permite cambiar interfaz, modelo o índice sin reescribir el dominio, y
mantiene el sistema operable en una sola máquina.

### IV. Persistencia local e inferencia autorizada

- La persistencia y los embeddings DEBEN ejecutarse localmente por defecto.
- El generador PUEDE ser local (Ollama) o un proveedor API explícitamente configurado. NO existe
  fallback automático entre proveedores ni desde/hacia local.
- Para 005 se evaluarán Claude Haiku y DeepSeek. Sus identificadores, versiones y precios DEBEN
  verificarse en documentación oficial al planificar y evaluar; no son reglas constitucionales
  permanentes.
- No se declara un proveedor seleccionado ni un presupuesto aprobado. NO se activan llamadas
  pagadas sin aprobación.
- Cualquier generador DEBE conservar citas verificables, herramientas con argumentos controlados,
  memoria acotada, abstención, límites de contexto y salida, tiempo y número de llamadas acotados,
  reintentos acotados y registro de proveedor, modelo, uso y costo.
- Ollama PUEDE conservarse durante la transición y para embeddings locales. No se presenta como
  generador objetivo definitivo.
- El tokenizador y las reglas específicas de Qwen/Ollama son decisiones de la implementación
  actual. NO deben imponerse a todos los proveedores futuros.
- Los modelos DEBEN ser configurables y versionados. Se registra proveedor, identificador, versión
  y, para embeddings, dimensión.
- Cuando la inferencia sea local, DEBE cargarse un solo modelo generativo grande a la vez y la
  comparación entre candidatos DEBE ser secuencial.

*Razón*: la persistencia y los embeddings locales protegen los datos del caso; la inferencia
externa solo se permite con configuración explícita, presupuesto y una frontera de datos declarada.

### V. Recuperación verificable

- El corpus DEBE provenir de documentación oficial real, con título, versión, procedencia,
  condiciones de uso y fecha de obtención registrados.
- Los originales DEBEN conservarse y ser localizables por página o sección.
- La extracción DEBE ser comprobable. Una página o tabla no extraída se reporta; NO se omite ni
  se trunca en silencio.
- Toda respuesta normativa DEBE citar documento, página o sección verificable contra el original.
- DEBEN respetarse el tokenizer, los límites de contexto y los prefijos de tarea del modelo de
  embeddings.
- Cada colección vectorial DEBE corresponder a un modelo, versión y dimensión. Mezclar vectores
  incompatibles es un error. Un cambio de modelo de embeddings exige colección nueva y
  reindexación completa.
- La fragmentación DEBE medirse en tokens del modelo de embeddings, no en caracteres.
- La reconstrucción limpia de Qdrant DEBE verificar correspondencia, integridad y completitud antes
  de declarar el índice listo. NO se exige comparación ejecutable con Chroma ni mecanismo de retorno
  a Chroma.
- Las citas históricas DEBEN seguir resolviéndose desde SQLite y sus fragmentos persistidos aunque
  el índice Chroma deje de utilizarse.
- La reconstrucción de 004 NO DEBE cambiar el modelo de embeddings. Un cambio de embeddings es una
  decisión separada, con reindexación y verificación propias.

*Razón*: sin procedencia y sin límites respetados, la recuperación produce citas que no se
pueden verificar y respuestas que parecen fundamentadas sin serlo.

### VI. Separación de datos

- DEBEN mantenerse separados cuatro espacios: guías públicas de referencia, evidencias
  aportadas por el caso, datos sintéticos y conjuntos de evaluación.
- Las referencias académicas (`docs/referencias`) y las instrucciones para agentes NO forman
  parte del RAG consultivo. No se indexan, no se citan como normativa y no se recuperan.
- Los conjuntos de evaluación NO se usan para responder consultas del producto ni para
  seleccionar o promover modelos.
- Todo resultado de recuperación DEBE declarar de qué espacio proviene.
- Los datos de un caso NO se mezclan con los de otro caso en la misma colección.
- Los datos que salen del equipo hacia un proveedor de inferencia, una acción externa o una traza
  DEBEN regirse por el principio XIII. Habilitar un proveedor API NO autoriza enviarle a LangSmith
  los mismos datos.
- LangSmith mantiene una política independiente y limitada de contenido.

*Razón*: mezclar espacios convierte una cita normativa en un dato del caso, o un resultado de
evaluación en una recomendación, sin que nadie lo note; y la salida de datos exige una frontera
explícita.

### VII. Seguridad

- El alcance del caso DEBE imponerse en el código antes de consultar SQLite, Qdrant o memoria. Los
  argumentos del modelo NO conceden permisos.
- Los documentos DEBEN tratarse como entradas no confiables. NO se ejecutan instrucciones
  incrustadas, comandos arbitrarios ni remediaciones.
- Las herramientas DEBEN tener permisos explícitos y argumentos validados. El modelo no concede
  acceso ni puede aprobarse a sí mismo.
- La aprobación humana NO puede ser ejecutada por el agente. Las acciones externas siguen el
  principio XIV y nunca se envían por iniciativa del modelo.
- Las credenciales de canales externos DEBEN mantenerse separadas de los datos de destinatarios y
  NO se registran en logs, trazas, respuestas ni SQLite.
- Los secretos NO se registran en logs, trazas ni respuestas.

*Razón*: un agente que puede ampliar su propio alcance deja de ser un consultor y pasa a ser un
riesgo operativo.

### VIII. Evidencia e incertidumbre

- Toda salida DEBE distinguir hecho verificado, hipótesis y recomendación.
- La ausencia de evidencia NO equivale a incumplimiento ni a riesgo bajo. La información
  faltante DEBE registrarse como faltante.
- Los conteos, indicadores y cálculos DEBEN realizarse mediante código y herramientas
  controladas. El modelo explica resultados y limitaciones; no los calcula.
- NO se fabrican resultados, fuentes, clientes, métricas ni estados de pruebas.
- Una capacidad NO se considera implementada por estar documentada.

*Razón*: el producto se evalúa por la calidad de sus recomendaciones, y una recomendación sin
evidencia es una opinión disfrazada.

### IX. Revisión humana

- La aprobación del informe DEBE estar separada de la adjudicación de prioridades. Aprobar el
  texto no confirma las prioridades de sus hallazgos.
- Solo las prioridades revisadas explícitamente y marcadas como elegibles pueden alimentar
  entrenamiento.
- Información insuficiente, rechazos sin prioridad alternativa y desacuerdos pendientes NO
  producen etiquetas elegibles.
- La política P1–P4 —significado, condiciones, excepciones, datos mínimos y ejemplos— DEBE
  acordarse con el equipo antes de entrenar. El agente NO la inventa ni la presume aprobada.
- Guardar una revisión NO dispara automáticamente entrenamiento ni activación.

*Razón*: sin separación entre aprobar y adjudicar, el sistema aprende de etiquetas que nadie
validó.

### X. Evaluación independiente

- DEBEN separarse entrenamiento, validación, regresión y prueba final.
- La prueba final NO se usa para seleccionar, ajustar ni promover modelos.
- DEBE evitarse el solapamiento indebido entre escenarios o activos. Las transformaciones se
  ajustan únicamente con entrenamiento.
- Toda comparación DEBE incluir líneas base: al menos una regla de severidad y la política
  completa que genera etiquetas sintéticas.
- Las limitaciones de los datos sintéticos DEBEN declararse. Una buena métrica sobre datos
  sintéticos no demuestra superioridad en una organización real.
- Las promociones DEBEN basarse en validación.

*Razón*: si la prueba final participa en la selección, deja de medir generalización.

### XI. Observabilidad y costos

- LangSmith DEBE recibir únicamente datos sintéticos o públicos autorizados. NO se registran
  claves ni secretos. Habilitar un proveedor API NO amplía la autorización de LangSmith.
- La indisponibilidad de LangSmith NO bloquea la ejecución local. En ese caso queda evidencia
  operativa mínima en el log estándar y en SQLite.
- NO se construye otra plataforma de observabilidad.
- Un proveedor externo de inferencia o de acción es opcional, se selecciona explícitamente y no
  tiene fallback automático desde local ni hacia local.
- NO se activan llamadas pagadas sin presupuesto aprobado. El control de gasto DEBE reservar
  saldo antes de cada llamada e incluir reintentos.
- Se DEBE registrar proveedor, modelo, versión, uso y costo de todas las llamadas del turno,
  incluidas decisión, herramientas y reparación.
- NO se afirma retención cero, ausencia de entrenamiento ni garantía de privacidad sin evidencia
  de las condiciones aplicables.
- Una traza no configurada se declara pendiente; nunca se presenta como ejecutada.

*Razón*: la observabilidad debe servir para depurar y evaluar, no para acumular datos ni costos.

### XII. Desarrollo incremental

El producto se construye por funcionalidades verificables, en este orden:

1. **Consulta funcional**: caso con contexto; carga de PDF textual y Markdown; recuperación con
   procedencia; respuesta con citas verificables y evidencia visible; conversación con memoria
   persistente; consulta de hallazgos sintéticos precargados mediante herramienta controlada;
   abstención cuando falta información; registro de ejecución y traza real cuando exista
   configuración válida.
2. **Importación y consulta de hallazgos**: adaptador para un formato CSV de Qualys seleccionado y
   documentado, con validación de tipos, campos, rangos, fechas, duplicados y procedencia;
   separación de severidad de Qualys, CVSS, QID y CVE; pantalla de hallazgos con filtros y
   detalle. La importación no incluye el formulario de revisión P1–P4.
3. **004 — Qdrant**: reconstrucción limpia del índice en Qdrant local persistente, preferiblemente
   en servidor con Docker Compose. Se crea un índice nuevo desde los fragmentos persistidos, sin
   migrar ni exportar vectores de Chroma, sin escritura dual, sin selección permanente de backend,
   sin comparación obligatoria Chroma/Qdrant y sin retorno a Chroma. Se conservan SQLite, documentos,
   versiones, fragmentos, citas históricas, conversaciones, revisiones, checkpoints, Qualys y
   evidencia; los embeddings se regeneran con el mismo modelo local. Los archivos Chroma existentes
   no se borran en 004. No cambia el modelo de embeddings.
4. **005 — Generador API**: interfaz de proveedor y evaluación de Claude Haiku y DeepSeek con
   datos públicos o ficticios; presupuesto, conteo de tokens, herramientas, memoria, abstención,
   latencia y costo. No selecciona proveedor ni habilita llamadas pagadas por sí sola.
5. **006 — Acción operativa**: destinatarios verificados, preparación, vista previa, confirmación,
   ejecución y evidencia; Telegram para evaluación; correo y mesa de ayuda posteriores.
6. **007 — Aceptación integrada**: recorrido completo con Qdrant, proveedor elegido y acción
   externa; evaluación funcional, reversión de configuración, guía y PDF; datos públicos o
   ficticios.
7. **003 — Retomar priorización y clasificación**: política P1–P4 aprobada o revisada; contexto y
   etiquetas; formulario de revisión; clasificador ligero con scikit-learn; comparación con
   líneas base; pantalla administrativa de etiquetas, entrenamiento, versiones, métricas,
   activación y rollback; MLflow con backend SQLite y artefactos locales; flujos Prefect;
   exportación, cola acotada, cancelación, expiración, recuperación tras reinicio, Docker Compose
   y pruebas de carga. 003 sigue suspendida hasta completar 004–007; su número no altera el orden
   de ejecución.

- El especialista adicional, el clustering, Isolation Forest, el reranker con Transformers y el
  streaming son opcionales. NO son dependencias del núcleo.
- Las pruebas y el CI se incorporan desde el primer incremento; no se difieren al final.
- Cada funcionalidad DEBE tener criterios de aceptación y evidencia observada.

*Razón*: un incremento que no se puede demostrar no está terminado, sin importar cuánto código
contenga.

### XIII. Frontera de datos y proveedores externos

- La operación DEBE distinguir: persistencia local, embeddings locales, inferencia externa
  autorizada, trazabilidad y acciones externas.
- La protección DEBE aplicarse al archivo CSV original, filas y resultados derivados, activos e
  IP, preguntas e historial, fragmentos documentales, argumentos y resultados de herramientas y
  mensajes preparados para envío.
- Que el archivo original no se envíe NO demuestra que sus datos derivados estén protegidos. La
  minimización y la redacción DEBEN aplicarse antes de cualquier salida.
- Las pruebas iniciales de proveedor externo y de acciones DEBEN usar datos públicos o ficticios.
- El envío de información privada DEBE depender de una política explícita de contenido permitido y
  de autorización aplicable al caso. Esta constitución NO autoriza la salida del CSV privado ni de
  sus datos derivados.
- LangSmith mantiene una política independiente y limitada. Habilitar un proveedor API NO autoriza
  enviarle a LangSmith los mismos datos.
- NO se afirma retención cero, ausencia de entrenamiento ni garantía de privacidad sin evidencia de
  las condiciones aplicables.
- Las credenciales NO son datos de destinatario ni contenido; se mantienen separadas y fuera de
  logs, trazas y almacenamiento de negocio.

*Razón*: la inferencia externa y las acciones externas amplían la superficie de exposición; una
frontera explícita evita confundir “no enviar el archivo” con “proteger sus datos”.

### XIV. Acciones operativas controladas

- La capacidad objetivo es: preparar → previsualizar → confirmar → ejecutar → registrar evidencia.
- El modelo PUEDE proponer una acción. La aplicación DEBE validar contenido, caso, destinatario y
  permisos aplicables.
- El destinatario DEBE estar configurado y verificado. El agente NO inventa destinatarios ni envía
  mensajes por iniciativa propia.
- La confirmación humana es obligatoria en el envío manual y DEBE corresponder al contenido y
  destino concretos. Una edición del contenido o del destino invalida la confirmación anterior.
- Una regla de notificación activada previamente por la persona responsable constituye autorización
  previa para los envíos automáticos que coincidan exactamente con sus condiciones registradas:
  caso, destinatarios verificados, disparador, filtros, contenido y detalle permitido, versión,
  autor declarado y fecha de activación. Cambiar destinatarios, condiciones o contenido permitido
  exige reactivación. La activación NO es una excepción silenciosa ni una confirmación individual.
- Ninguna acción externa se ejecuta al seleccionar un archivo, validarlo, previsualizarlo o mostrar
  un informe. Confirmar una importación solo PUEDE disparar el envío automático si existe una regla
  activa y válida; el modo manual exige confirmación individual posterior.
- Las credenciales DEBEN mantenerse separadas de los datos de destinatarios.
- El envío DEBE identificarse por informe/versión y destinatario con independencia del modo; el modo
  es metadato de evidencia y NO habilita un segundo envío.
- Se DEBE registrar el resultado real del proveedor. Un envío aceptado NO equivale a recibido o
  leído; esas afirmaciones solo se hacen con evidencia.
- Un timeout PUEDE producir un resultado incierto. NO habilita reintento ciego.
- Se DEBEN prevenir dobles envíos sin prometer entrega exactamente una vez cuando el proveedor no
  la garantiza.
- Telegram es el primer canal propuesto para evaluación. Correo y mesa de ayuda son alternativas
  posteriores, no integraciones disponibles.
- La acción PUEDE usar resultados de 002; NO requiere P1–P4 ni una política de prioridad aprobada.
- La identidad declarada actual NO es autenticación. El entorno educativo mantiene restricciones
  explícitas y el control de acceso multiusuario queda como necesidad futura.

*Razón*: una acción externa sin confirmación —individual o previa mediante regla—, destinatario
verificado y evidencia de resultado convierte una recomendación en una escritura irreversible fuera
del sistema.

## Stack técnico y parámetros revisables

Los principios I–XIV son **permanentes**. Los elementos de esta sección son **parámetros
técnicos revisables**: pueden cambiar sin enmienda constitucional, pero todo cambio DEBE
registrarse en el registro de decisiones con fecha, motivo y evidencia.

Un cambio que altere un principio permanente —por ejemplo, permitir remediaciones automáticas o
convertir el índice vectorial en fuente de verdad— NO es un cambio de parámetro: exige enmienda.

### Stack técnico: actual y objetivo

| Capa | Tecnología | Carácter |
|---|---|---|
| Rutas y servicios | FastAPI | Fijado |
| Plantillas | Jinja2 | Fijado |
| Interacción parcial | HTMX | Fijado |
| Estilo e interfaz | Tailwind CSS + Flowbite gratuito, local | Fijado |
| Documentos, embeddings, recuperación | LangChain | Fijado |
| Conversación, memoria, herramientas | LangGraph | Fijado |
| Inferencia | Generador local Ollama o proveedor API explícito | 005 Entregas 1–2 implementadas: Ollama operativo; DeepSeek/Anthropic con adaptadores y controles, probados solo contra transporte simulado; sin llamadas reales ni proveedor aceptado; 005 no aceptada |
| Proveedor API | Claude Haiku / DeepSeek como candidatos | En evaluación 005; no seleccionado |
| Estado y procedencia | SQLite | Permanente |
| Índice vectorial | Qdrant local persistente, derivado | Implementado y aceptado localmente en 004 (Corte 6); único backend documental; Chroma histórico fuera del producto |
| Infraestructura vectorial | Qdrant en servidor local con Docker Compose; embebido para pruebas | Implementado y aceptado localmente en 004 (Corte 6); servidor 1.20.0; embebido solo para pruebas |
| Transición de índice | Reconstrucción limpia; sin exportación de vectores, escritura dual, selección permanente ni retorno a Chroma | Confirmado por el responsable; Chroma no se borra en 004 |
| Trazas y evaluación | LangSmith | Fijado |
| Acción externa | Telegram para evaluación; correo y mesa de ayuda posteriores | 006 Cortes B y C: contactos, verificación, consentimiento, vínculo, manifiesto, confirmación, envío manual y reglas automáticas versionadas probados localmente contra transporte doble; envío real no verificado ni aceptado; correo y mesa de ayuda no implementados |
| Clasificación (003) | scikit-learn | Fijado |
| Registro de modelos (003) | MLflow con backend SQLite y artefactos locales | Fijado |
| Orquestación por lotes (003) | Prefect | Fijado |
| Empaquetado operativo (003) | Docker Compose | Fijado |

### Parámetros actuales y objetivos

| Parámetro | Valor vigente | Evidencia o nota |
|---|---|---|
| Versión de Python | 3.14.6 | `uv sync` resuelve 133 paquetes sin error |
| Empaquetado | uv + `uv_build`, src-layout | Estándar del proyecto |
| Modelo generativo inicial | `qwen3.5:9b` (digest `56671c2ab938`, ctx 262144, Q4_K_M) | Instalado; *thinking* activo por defecto |
| Modelo de comparación | `gemma4:latest`, 7.5B Q4_K_M | Instalado; no es 12B |
| Modelo de embeddings | `embeddinggemma:latest`, EmbeddingGemma 1, 768 dims, 2048 tokens | Instalado; v2 no está instalada; sin cambio en 004 |
| Generador objetivo | API por evaluar en 005 | Claude Haiku / DeepSeek; no seleccionado; Ollama se mantiene disponible junto a los externos |
| Índice | Qdrant local persistente (004) | Implementado y aceptado localmente en 004 (Corte 6); Chroma histórico, archivos conservados; servidor local con Docker Compose 1.20.0 |
| Transición de índice | Reconstrucción limpia sin exportación, escritura dual, comparación obligatoria ni retorno | Confirmado; recuperación ante fallos de Qdrant sí se conserva |
| Acción externa | Telegram para evaluación (006) | Envío manual y reglas automáticas probados localmente solo con transporte doble; sin envío real ni aceptación; correo y mesa de ayuda posteriores |
| Presupuesto API | No aprobado | Sin llamadas pagadas ni cuentas creadas |
| Presupuesto de chunk | ≤1600 tokens de contenido | Reserva para prefijo y solape |
| Prefijos de embeddings | `task: search result \| query:` y `title: … \| text:` | Tarjeta oficial del modelo |
| Corpus del primer flujo | NIST CSWP 29, NIST AI 100-1, NIST AI 600-1, OWASP Top 10 LLM 2025 | `docs/planificacion/01-corpus-rag.md` |
| Corpus diferido | NIST SP 1301 (incremento 2) | Se solapa con CSF 2.0 |
| Directorio de almacenamiento | `./storage` | Configurable por entorno |
| Proveedores externos opcionales | Claude Haiku / DeepSeek en evaluación; ninguno seleccionado | Sin presupuesto aprobado no se activan; sin fallback automático |

### Prohibiciones de arquitectura

- No microservicios ni infraestructura distribuida en el alcance inicial. Qdrant local es una
  dependencia de infraestructura, no un microservicio de dominio.
- No CDN para recursos de interfaz.
- No `pip` ni `requirements.txt`.
- No fallback automático de un proveedor externo hacia local ni en sentido inverso.
- No segunda plataforma de observabilidad.
- No presentar Qdrant, el proveedor API ni Telegram como implementados antes de su aceptación.
- No migrar ni exportar vectores de Chroma, ni implementar escritura dual o selección permanente de
  backend para 004.
- No exigir comparación ejecutable Chroma/Qdrant ni mecanismo de retorno a Chroma para aceptar 004.
- No borrar archivos, colecciones o datos Chroma existentes en 004; su limpieza física queda fuera.
- No enviar el CSV privado ni sus datos derivados a proveedores o acciones sin política explícita
  de contenido y autorización aplicable al caso.
- No afirmar retención cero, ausencia de entrenamiento ni garantía de privacidad sin evidencia.
- No ejecutar acciones externas sin preparación y vista previa. El envío manual exige confirmación
  humana del contenido y destino concretos; el envío automático exige una regla activada previamente
  por la persona responsable, con destinatarios verificados y condiciones registradas que coincidan
  exactamente. Sin regla activa y válida no se envía nada.
- No presentar la identidad declarada como autenticación ni la aplicación como multiusuario segura.

## Flujo de trabajo y puertas de calidad

### Secuencia de trabajo

El proyecto sigue el orden de Spec Kit: constitución, especificación, aclaraciones, plan,
tareas, análisis de consistencia e implementación por incrementos. La implementación avanza por
funcionalidades verificables, no por capas completas.

### Política de pruebas

- Por defecto se aplica test-first: cuando existe una prueba determinista ejecutable y un
  resultado esperado claro, se observa RED antes de implementar, luego GREEN y después
  refactorización con las pruebas en verde.
- Cada regla solicitada DEBE tener al menos una prueba que la cubra.
- Toda funcionalidad existente que comparta código con el cambio DEBE conservar una prueba que
  demuestre que su comportamiento anterior sigue vigente.
- Las pruebas de integración locales DEBEN ejecutar Ollama, embeddings, recuperación y
  herramientas reales. Las pruebas de proveedor API usan datos públicos o ficticios y presupuesto
  autorizado; los dobles se identifican como unitarios. Las pruebas de acción usan bot y chat de
  prueba, no destinatarios reales.
- Los mocks se permiten solo en pruebas automatizadas identificadas como unitarias.
- Cuando no exista una prueba RED significativa —documentación pasiva o runner no disponible—
  se declara la excepción y se ejecutan comprobaciones funcionales o estructurales
  proporcionales.
- El estado temporal de las pruebas (directorios temporales, cachés, `HOME`, `TMPDIR`) DEBE
  quedar fuera del árbol de trabajo.

### Puertas de calidad

- `make check` DEBE ejecutar lint, formato y pruebas. Ningún cambio se integra con la puerta en
  rojo.
- `pre-commit` DEBE estar instalado y ejecutarse. `--no-verify` está prohibido salvo causa
  documentada.
- El CI DEBE replicar los mismos targets que el entorno local.
- Ningún estado —verde, completado, aprobado— se declara antes de ejecutar la comprobación
  correspondiente.
- Un cambio arquitectónico, tecnológico o de proceso DEBE actualizar la constitución en el mismo
  commit.

### Obligaciones académicas y conocimiento deseable

Las obligaciones evaluables provienen de la rúbrica disponible y exigen **evidencia
demostrable**, no solo documentación:

- R.6.1: formulación del problema con contexto, justificación del modelo frente a alternativas,
  integración al caso y evaluación crítica del desempeño.
- R.6.2: selección de tareas automatizables con valor real, demostración de eficiencia con
  indicadores, mitigación de riesgos éticos y documentación replicable.
- R.7.1: pipeline de datos con limpieza, transformación y validación.
- R.7.2: prácticas MLOps con versionado, registro, actualización y reentrenamiento.
- RA1 y RA2: comunicación escrita y oral ajustada a contexto y audiencia.

Los **prerrequisitos deseables** de la hoja de retos —Python y SQL, ML básico, experiencia con
LLM, frameworks de agentes, flujos multi-agente, control de costos, traducción de necesidades de
negocio— describen capacidades del equipo. NO son funcionalidades obligatorias del producto y
NO se convierten en requisitos del sistema.

Las columnas vacías de la hoja de retos —alcance, objetivos, datos disponibles, criterios de
éxito y herramientas sugeridas— no aportan alcance. El alcance vinculante es el brief del
producto y esta constitución.

### Publicación

No se publica repositorio ni servicio hasta definir destino y autorización. Los badges del
README DEBEN ser verificables o no incluirse; no se inventan estados de CI.

## Governance

### Jerarquía normativa y constitución única

Esta constitución es la fuente única de verdad y prevalece sobre especificaciones, planes,
tareas, ADRs y código.

El contenido normativo vive en `.specify/memory/constitution.md`. `CONSTITUTION.md`, en la raíz,
es un enlace simbólico a ese archivo. NO se mantienen dos documentos editados por separado:

- Se edita únicamente `.specify/memory/constitution.md`.
- Sobrescribir ese archivo DEBE preservar el enlace. Se verifica después de cada enmienda.
- Si el enlace se rompe o se duplica el contenido, la enmienda se considera inválida hasta
  restaurarlo.
- Una comprobación automatizada DEBE fallar si `CONSTITUTION.md` deja de ser un enlace al
  archivo normativo.

### Reglas de modificación

1. **Propuesta.** Cualquier integrante puede proponer una enmienda, indicando el principio o
   sección afectada.
2. **Justificación.** La propuesta DEBE incluir motivo, impacto en especificaciones, plan,
   tareas y código, y evidencia que la respalde.
3. **Revisión.** La enmienda requiere acuerdo del equipo: Edwin Perez L., Cristian Quebrada y
   Ruben Dario Sabogal.
4. **Versión.** Se incrementa según versionado semántico: MAJOR por eliminación o redefinición
   incompatible de un principio; MINOR por principio o sección nueva, o ampliación material;
   PATCH por aclaraciones y correcciones que no cambian el significado.
5. **Registro.** Toda enmienda se anota en el registro de decisiones con fecha, versión y
   motivo.
6. **Propagación.** Los artefactos afectados se actualizan en el mismo commit que la enmienda.
   Una especificación que necesite una excepción DEBE registrarla con alcance, motivo y fecha de
   revisión; no se admiten excepciones silenciosas.
7. **Informe.** El Sync Impact Report se elimina antes del commit de la enmienda.

### Estado de ratificación de la enmienda 1.3.0

- **Ratificación comunicada:** Edwin Perez L., responsable del producto, ratificó en la conversación
  del 2026-11-11 el cambio de arquitectura: Qdrant como índice objetivo, generador por API en 005 y
  acciones externas controladas en 006. También confirmó la simplificación de 004: índice nuevo
  desde cero, sin migrar/exportar vectores de Chroma, sin escritura dual, sin selección permanente
  de backend, sin comparación obligatoria Chroma/Qdrant y sin retorno a Chroma.
- **Acuerdos del equipo:** no constan los acuerdos de Cristian Quebrada y Ruben Dario Sabogal. No se
  inventan acta, firma, fecha de reunión ni aprobación académica. La evidencia de esos acuerdos
  sigue pendiente y se registra como tal.
- **Efecto:** la versión 1.3.0 se registra como **ratificada por el responsable** y habilita la
  planificación de 004. No se declara ratificación plena del equipo ni aprobación académica. La
  implementación sigue sujeta a las compuertas de planificación y aceptación.
- **Alcance de la suspensión:** 003 sigue suspendida y su política P1–P4 no está aprobada.

### Estado de ratificación de la enmienda 1.4.0

- **Ratificación comunicada:** Edwin Perez L., responsable del producto, autorizó el 2026-11-23
  alinear el principio XIV y las prohibiciones de arquitectura con la decisión registrada: el envío
  manual exige confirmación individual y una regla activa es autorización previa solo para envíos
  automáticos que coincidan exactamente con sus condiciones.
- **Acuerdos del equipo:** no constan los acuerdos de Cristian Quebrada y Ruben Dario Sabogal. No se
  inventan acta, firma, fecha de reunión ni aprobación académica.
- **Efecto:** la versión 1.4.0 se registra como ratificada por el responsable y habilita el diseño de
  006. No habilita envíos reales, gasto recurrente ni implementación sin las compuertas aplicables.

### Cumplimiento

- Toda revisión de cambios DEBE verificar el cumplimiento de esta constitución.
- La plantilla de Pull Request incluye la verificación explícita.
- Un incumplimiento bloquea la integración.
- Una complejidad añadida DEBE justificarse frente a la alternativa más simple.

### Registro de decisiones

| Fecha | Decisión | Tipo | Principio | Motivo o evidencia |
|---|---|---|---|---|
| 2026-11-08 | Constitución única en `.specify/memory/constitution.md` con `CONSTITUTION.md` como enlace simbólico | Permanente | Gobernanza | Spec Kit escribe en `.specify`; el estándar exige `CONSTITUTION.md`; enlace verificado |
| 2026-11-08 | Documentación e interfaz en español; código e identificadores en inglés | Permanente | II | Producto y rúbrica en español; código legible por herramientas |
| 2026-11-08 | Chroma derivado y reconstruible; SQLite como fuente de verdad | Permanente | III | Permite reindexar sin perder procedencia |
| 2026-11-08 | Assets de interfaz locales y versionados, sin CDN | Permanente | III | Operación offline y demo reproducible |
| 2026-11-08 | Sin autenticación en el incremento 1; alcance por caso impuesto en código | Permanente | VII | Uso local mono-usuario; la seguridad no depende de un login |
| 2026-11-08 | Pruebas de integración con Ollama, embeddings, recuperación y herramientas reales | Permanente | II, X | Un mock no acredita una demo |
| 2026-11-08 | Corpus del primer flujo: NIST CSWP 29, NIST AI 100-1, NIST AI 600-1 y OWASP Top 10 LLM 2025 | Parámetro | V | Cobertura de ciberseguridad, riesgo de IA y aplicaciones LLM |
| 2026-11-08 | NIST SP 1301 diferido al incremento 2 | Parámetro | V, XII | Se solapa con CSF 2.0; su valor aparece al construir perfiles organizacionales |
| 2026-11-08 | Originales del corpus fuera de Git, con manifiesto, URL, fecha y SHA-256 calculado al descargar | Parámetro | V | Evita inflar el repositorio sin perder procedencia |
| 2026-11-08 | Python 3.14.6 verificado con `uv sync` | Parámetro | II | 133 paquetes resueltos sin error; stack del incremento 3 también resuelve |
| 2026-11-08 | EmbeddingGemma 1: 768 dimensiones, 2048 tokens, prefijos de tarea oficiales | Parámetro | V | Modelo instalado; la versión 2 no está instalada |
| 2026-11-08 | Qwen3.5 9B como generador inicial; Gemma 4 de 7,5B Q4_K_M como comparación | Parámetro | IV | Candidatos definidos en el brief; selección final pendiente de medición |
| 2026-11-08 | Razonamiento desactivado en el generador configurado (`reasoning=False`) | Parámetro | IV | Con razonamiento activo la salida estructurada no se producía dentro del presupuesto (400 tokens, 29 s, contenido vacío); desactivado respondió en 2,7 s |
| 2026-11-08 | Umbral de recuperación por similitud coseno en 0,35 | Parámetro | V, X | Datos de humo con corpus real: preguntas pertinentes ≥ 0,58; fuera de dominio ≤ 0,05. Filtra candidatos débiles, no prueba ausencia de evidencia |
| 2026-11-08 | Historial de conversación acotado a 8 mensajes y 6000 caracteres; evidencia limitada a 3500 tokens | Parámetro | IV | `num_ctx=8192` y `num_predict=1200` dejan margen para instrucciones e historial; los tokens de evidencia se miden con Ollama al ingerir |
| 2026-11-08 | La recuperación de una pregunta de seguimiento se amplía con la última pregunta confirmada | Parámetro | IV, V | Interpreta referencias sin un segundo modelo; la evidencia se recupera y valida igual contra los fragmentos del turno |
| 2026-11-08 | Admisión de contexto con el tokenizador del generador (vocabulario y BPE del GGUF instalado), reserva de salida 1200 y margen 320 para la plantilla | Parámetro | IV | Verificado contra `prompt_eval_count` de qwen3.5:9b (24 = 24 en el mínimo; +1 en español; +17-21 en técnico/Base64). El margen cubre variaciones de plantilla, no incertidumbre del tokenizador |
| 2026-11-08 | Dependencias `gguf` y `tokenizers` para leer el tokenizador del modelo instalado | Parámetro | IV, III | No hay descargas en tiempo de ejecución ni llamadas pagadas; `tokenizers` ya era transitiva y `gguf` solo lee el GGUF local |
| 2026-11-09 | Selección de herramienta en una llamada estructurada previa (`ToolDecision`) y presupuesto también para la decisión y los resultados | Permanente | IV, VIII | Ollama no emite `tool_calls` nativos junto con `format`; la decisión separada evita el sesgo de las reglas de respuesta y conserva argumentos estrictos, máximo de dos llamadas y medición con el tokenizador |
| 2026-11-09 | `findings_query` acotada por clausura, con conteos en SQLite y resultado sintético con procedencia | Permanente | V, VII, VIII | Sin `case_id` en esquema ni resultado; CVE por subconsulta; el límite afecta solo al detalle; un total 0 no demuestra ausencia de vulnerabilidades |
| 2026-11-09 | Evidencia de ejecución con intentos, pasos, fuentes, herramientas, presupuesto y citas separadas; la página lee registros persistidos | Permanente | VIII, IX | El detalle de herramienta no se persiste y se rotula como consulta actual; el control automático y la revisión humana no se confunden |
| 2026-11-09 | Traza externa manual y acotada con estados `disabled`, `submitted` y `failed`; la aplicación nunca escribe `confirmed` | Permanente | VIII, XI | El SDK puede ocultar errores de envío; se usa envío síncrono y `flush` acotado. La confirmación por API de lectura corresponde a T091 |
| 2026-11-09 | Límites del turno: 8 operaciones de modelo o herramienta, 2 herramientas, 1 reparación, 120 s de turno y 90 s por llamada | Parámetro | IV, XI | La decisión de herramienta consume paso y tiempo; cada llamada usa el tiempo restante y no recibe un presupuesto nuevo |
| 2026-11-09 | Confirmación de traza únicamente por `scripts/confirm_trace.py` con lectura externa, identidad declarada, fecha y evidencia | Permanente | VIII, XI | La aplicación nunca escribe `confirmed`; se rechaza una traza inexistente, de otro proyecto o no correlacionada con `run_id`, `case_id` e intento |
| 2026-11-09 | Aceptación en almacenamiento separado y `make demo-prepare`/`make demo` sobre `storage/demo` | Permanente | II, VIII | No se tocan los casos del usuario; preparación y arranque usan la misma instancia y el recorrido queda reproducible desde el Makefile |
| 2026-11-09 | SC-001 (recorrido humano cronometrado) y SC-003 (diez revisiones semánticas) son validaciones recomendadas y no bloqueantes; resultados reales no ejecutados | Recomendada | IX, X | Decisión del responsable; no implican aprobación académica ni cumplimiento adicional; se conservan plantillas, umbral de 15 minutos y revisión humana por cita |
| 2026-11-09 | 002 importa y consulta hallazgos Qualys; el formulario de revisión con prioridad P1–P4 se difiere al incremento 3, condicionado a la política P1–P4 | Decisión de alcance | IX, XII | Acuerdo de Edwin Perez L., Cristian Quebrada y Ruben Dario Sabogal, confirmado por Edwin Perez L. en esta conversación e incorporado al registro el 2026-11-09. El alcance aprobado de 002 excluye P1–P4; la política sigue pendiente y bloquea el entrenamiento del incremento 3. No se registran fecha de reunión, firmas, actas ni aprobación académica |
| 2026-11-09 | Formato CSV de Qualys definido: archivo filtrado, encabezado inicial de 41 columnas, sin preámbulo ni pie del reporte original; manifiesto opcional para la aceptación local, no campo del formulario | Parámetro | XII | Insumo verificado en `specs/002-qualys-findings-import/spec.md`; el adaptador se implementará en 002. Registrada por instrucción del responsable del producto; no implica aprobación académica |
| Pendiente | Política P1–P4: significado, condiciones, excepciones, datos mínimos y ejemplos | Pendiente | IX, X | Bloquea el entrenamiento del incremento 3 |
| Pendiente | Generador definitivo tras la comparación | Pendiente | IV | Requiere evidencia de calidad, herramientas, fundamentación, memoria y latencia |
| 2026-11-08 | LangSmith parametrizado: `LANGSMITH_ENDPOINT=https://api.smith.langchain.com`, proyecto `secguard-advisor-dev`, traza real verificada con estado `success` | Parámetro | XI | Prueba sintética sin datos de caso; la clave vive solo en `.env`, ignorado por Git |
| 2026-11-08 | Una sola consulta activa por caso y una generación local a la vez; liberación en éxito, error, timeout y reinicio | Parámetro | IV, XI | Evita concurrencia de escritura sobre SQLite y carga simultánea de modelos |
| 2026-11-08 | Revisión humana mínima del respaldo semántico de citas: pendiente, respaldada o no respaldada, con autor, fecha y observación | Permanente | VIII, IX | SC-003 no es automatizable; una cita válida no acredita fundamentación |
| 2026-11-08 | Dos controles distintos: exclusión por caso con índice único y semáforo global de una generación; un proceso y un worker | Permanente | IV, XI | Evita generaciones simultáneas entre casos y bloqueos de escritura |
| 2026-11-08 | `SECGUARD_REVIEWER_NAME` como identidad local declarada del revisor; sin valor no se guarda revisión; no es autenticación | Permanente | VIII, IX | El autor no puede inventarse; el incremento no incluye autenticación |
| 2026-11-08 | Respuesta, citas, telemetría y cierre de ejecución en una sola transacción; reintento solo sin respuesta persistida | Permanente | VIII | Evita respuestas visibles con ejecución abierta y respuestas duplicadas |
| 2026-11-08 | Recursos de interfaz fijados: Tailwind 3.4.17, Flowbite 2.5.2, HTMX 2.0.4; Node 22 en CI; CSS y JS vendorizados con hashes | Parámetro | III | Build reproducible desde `package-lock.json`; hashes en `MANIFEST.md` |
| 2026-11-08 | Node unificado en 26.11.1 mediante `.nvmrc` y `engines`; CI usa el mismo archivo | Parámetro | III | Elimina la divergencia local/CI; el build de recursos se verificó desde el lockfile |
| Pendiente | Destino GitHub y autorización de publicación | Pendiente | Flujo de trabajo | Sin repo no hay badges de CI verificables |
| Pendiente | Presupuesto aprobado para DeepSeek (proveedor externo opcional) | Pendiente | XI | No se activan llamadas pagadas sin aprobación |
| 2026-11-11 | Enmienda 1.2.0: alcance general, Qdrant, proveedor API, frontera de datos y acciones controladas | Permanente (propuesta) | I, III, IV, V, VI, VII, XI, XII, XIII, XIV | Solicitud y autorización de Edwin Perez L. registrada en la conversación del 2026-11-11; ratificación de Cristian Quebrada y Ruben Dario Sabogal pendiente; no se inventan acta, firma ni aprobación académica |
| 2026-11-11 | Qdrant local en servidor persistente, preferiblemente Docker Compose, como objetivo de 004; embebido solo para pruebas o alternativa documentada; Chroma en transición | Permanente | III, V | Sustituye la decisión de 2026-11-08 que fijaba Chroma como objetivo permanente; SQLite sigue siendo fuente de verdad; no cambia embeddings en 004 |
| 2026-11-11 | Evaluación de Claude Haiku y DeepSeek como proveedores API; Ollama puede permanecer en transición y para embeddings locales | Parámetro / Pendiente | IV, XI | Identificadores, versiones y precios se verifican al planificar/evaluar 005; no hay proveedor seleccionado ni presupuesto aprobado; sin fallback automático |
| 2026-11-11 | Acción operativa controlada: preparar, previsualizar, confirmar, ejecutar y registrar evidencia; Telegram para evaluación | Permanente | XIV | El modelo propone; la aplicación valida; el destinatario se verifica; una edición invalida la confirmación; aceptado no equivale a recibido/leído; correo y mesa de ayuda posteriores |
| 2026-11-11 | Frontera de datos para proveedores externos y acciones; pruebas iniciales con datos públicos o ficticios | Permanente | XIII | La protección cubre CSV, derivados, activos/IP, preguntas, historial, fragmentos, argumentos/resultados y mensajes; no se autoriza aquí la salida del CSV privado; LangSmith mantiene política independiente |
| 2026-11-11 | 003 suspendida temporalmente; 004–007 se ejecutan antes de retomarla | Decisión de alcance | XII | 0/662 clasificables; política P1–P4 no aprobada; se conservan especificación y checklist; no se cambia la definición de indeterminado |
| 2026-11-11 | Enmienda 1.3.0 ratificada por el responsable: Qdrant único backend documental; reconstrucción limpia sin exportación, escritura dual, selección permanente, comparación obligatoria ni retorno a Chroma | Permanente | III, V, VII, XII | Ratificación comunicada por Edwin Perez L.; no constan acuerdos de Cristian Quebrada y Ruben Dario Sabogal, acta, firma ni aprobación académica; no se inventan |
| 2026-11-11 | 004 simplificado: índice Qdrant nuevo desde fragmentos persistidos; embeddings regenerados con el mismo modelo local; datos de negocio, citas históricas y evidencia conservados; archivos Chroma no se borran en 004 | Permanente | III, V, XII | Confirmado por el responsable; elimina exportación de vectores, dual-write, comparación obligatoria y rollback; conserva recuperación ante fallos de Qdrant |
| 2026-11-22 | 004 Qdrant **implementado y aceptado localmente**: servidor 1.20.0, umbral calibrado 0.5033, evaluación final aprobada (6/6), aceptación ASGI/Playwright y regresión completa | Estado de implementación | III, V, VII, VIII, XII | Evidencia en `docs/evidencia/004-corte-6/`; `make check` 562 passed; `make test-integration` 36 passed; Chroma intacto y datos del usuario sin cambios; no es una enmienda de principios ni implica aprobación académica |
| 2026-11-22 | 005: Ollama local se mantiene disponible junto con adaptadores DeepSeek y Anthropic; selección explícita por configuración local, sin fallback automático ni cambio durante un turno | Decisión de alcance | IV, XI, XIII | Decisión autorizada por el responsable en la preparación de 005; no se selecciona proveedor, no se aprueba presupuesto y no se ejecutan llamadas pagadas; DeepSeek/Anthropic siguen en evaluación |
| 2026-11-22 | 005 Entrega 1 implementada: configuración explícita, protocolo/registro común, Ollama operativo, `ToolDecision.arguments` tipado, migración aditiva y evidencia con proveedor/identidad/costo no aplicable | Estado de implementación | IV, VIII, XI, XIII | Evidencia en `docs/evidencia/005-entrega-1/`; `make check` 585 passed; regresión real con Ollama/Qdrant verde; los proveedores externos siguen sin implementar y 005 no se declara aceptada |
| 2026-11-22 | 005 Entrega 2 implementada: adaptadores DeepSeek/Anthropic, contexto por proveedor, costo, presupuesto, autorización por caso, bloqueo de herramientas importadas, redacción y evidencia de uso | Estado de implementación | IV, VIII, XI, XIII | Evidencia en `docs/evidencia/005-entrega-2/`; pruebas contra transporte HTTP simulado; sin llamadas reales ni presupuesto aprobado; ningún proveedor externo se declara aceptado en uso real; 005 no aceptada |
| 2026-11-22 | 005 Entrega 3: correcciones R1–R3, comparación local con Ollama real, comparación externa simulada y regresión final; aceptación local parcial | Estado de implementación | IV, VIII, IX, XI, XIII | Evidencia en `docs/evidencia/005-entrega-3/`; `make check` 649 passed; `make test-integration` 37 passed; 8/8 citas y 2/2 abstenciones en 10 preguntas ficticias; T039 real pendiente; proveedores externos no medidos ni aceptados; sin presupuesto aprobado |
| 2026-11-22 | 005 Configuración de IA desde `/settings/ai` (grupo Administración): selección de proveedor/modelo/límites no secretos persistida en SQLite, perfiles independientes y instantánea por turno; Ollama sin cuota comercial ni presupuesto monetario, límites externos por proveedor/modelo; claves, endpoints y presupuestos permanecen en `.env` | Estado de implementación | IV, VIII, XI, XIII | Evidencia en `docs/evidencia/005-configuracion-ui/`; `make check` 669 passed; sin llamadas externas al abrir/guardar; guardar no verifica conexión ni autoriza gasto; T039 externo real sigue pendiente |
| 2026-11-23 | 006: la confirmación individual se exige para el envío manual; una regla activa por la persona responsable es autorización previa para envíos automáticos que coincidan exactamente con sus condiciones | Decisión del responsable | IX, XIV | La regla registra caso, destinatarios verificados, disparador, filtros, contenido, versión, autor y fecha; modificarla exige reactivación; el contenido automático se identifica sin revisión humana individual; no constan acuerdos de Cristian Quebrada y Ruben Dario Sabogal, acta, firma ni aprobación académica; no autoriza envíos reales |
| Pendiente | Evidencia de acuerdo de Cristian Quebrada y Ruben Dario Sabogal para la enmienda 1.3.0 | Pendiente | Gobernanza | La ratificación del responsable está registrada; no se inventan acuerdos del equipo |
| 2026-11-24 | 006 Corte C: reglas versionadas por caso, evaluación durable en la misma transacción de confirmación, `generation_key = auto:<evaluation.id>`, revalidación por componente y cruce manual/automático sin duplicados, probados localmente solo con transporte doble; sin envío real ni aceptación | Estado de implementación | IX, XIII, XIV | Evidencia en `docs/evidencia/006-corte-c/`; `make check` 886 passed; no se ejecutaron llamadas pagadas ni envíos reales; SC-010, SC-001/SC-003 de 001 y navegadores distintos de Chrome siguen pendientes; no implica aprobación académica |
| 2026-11-23 | Dependencias actualizadas: Tailwind 4.3.5 con `@tailwindcss/cli`, Flowbite 4.0.2, HTMX 2.0.11, FastAPI 0.162.5, LangChain 1.5.0, LangGraph 1.2.21, pypdf 7.0.1, pytest-asyncio 1.5.0 y GitHub Actions; sustituye los recursos de interfaz fijados el 2026-11-08 y retira `tailwind.config.js` en favor de `@import`/`@plugin` | Parámetro | III, IV | Instrucción del responsable registrada en la conversación del 2026-11-23; no constan acuerdos de Cristian Quebrada y Ruben Dario Sabogal ni aprobación académica; `make assets`, `make check` y el navegador local verificados; no se actualiza ECharts 5.6.0 |
| 2026-11-23 | Enmienda 1.4.0: el principio XIV distingue confirmación individual del envío manual y autorización previa mediante regla activa para envíos automáticos coincidentes; la identidad de envío excluye el modo | Enmienda MINOR | XIV | Ratificación del responsable registrada; la regla exige destinatarios verificados, condiciones exactas, versión, autor y fecha, y reactivación tras cambios; no constan acuerdos de Cristian Quebrada y Ruben Dario Sabogal, acta, firma ni aprobación académica |
| 2026-11-23 | 006 Corte B: contactos, verificación por código con hash, consentimiento, vínculo por caso, manifiesto canónico, confirmación invalidable y envío manual de resumen y PDF con historial e idempotencia, probados localmente solo con transporte doble; transporte real escrito pero no verificado | Estado de implementación | IX, XIII, XIV | Evidencia en `docs/evidencia/006-corte-b/`; `make check` 822 passed; toda la aceptación usa `StubTelegramTransport`; no se enviaron códigos ni informes reales; no se implementaron reglas automáticas, recuperación automática ni correo; no implica aprobación académica |
| 2026-11-24 | 007 aceptación integrada: instancia de demostración `demo-007` con `SECGUARD_INSTANCE_ID=demo007`, preparación validada antes de escribir, dependencia de desarrollo `markdown-it-py` y exportación de la guía a PDF con Chrome local | Parámetro | III, VII, VIII | Evidencia en `docs/evidencia/007-aceptacion-integrada-demo/`; la guía registra el hash del PDF y de la guía usada; sin envíos reales, sin llamadas pagadas y sin cambios de principios |
| Pendiente | Presupuesto API para Claude Haiku / DeepSeek | Pendiente | IV, XI | No se activan llamadas pagadas ni se crean cuentas |
| Pendiente | Selección del proveedor API y del canal definitivo de acción | Pendiente | IV, XIV | Requiere evidencia de 005/006; no se declara ganador |

**Version**: 1.4.0 | **Ratified**: 2026-11-08 | **Last Amended**: 2026-11-23

**Estado de ratificación**: ratificación comunicada por Edwin Perez L. el 2026-11-11 para 1.3.0 y
el 2026-11-23 para 1.4.0. No constan los acuerdos de Cristian Quebrada y Ruben Dario Sabogal, acta,
firma ni aprobación académica. No se presenta como ratificación plena del equipo.
