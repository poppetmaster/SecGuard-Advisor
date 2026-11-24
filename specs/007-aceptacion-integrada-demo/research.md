# Research — 007 Aceptación integrada y preparación de la demostración

**Fecha**: 2026-11-24  
**Alcance**: decisiones técnicas para la instancia de demostración, el recorrido, la guía y su PDF.
No se implementó código en esta fase.

## 1. Aislamiento de la instancia de demostración

- **Decisión**: una raíz propia `demo-007/` (ignorada por Git) configurada con
  `SECGUARD_STORAGE_DIR` y un identificador estable `SECGUARD_INSTANCE_ID=demo007`.
- **Rationale**: el código ya namespaces las colecciones de Qdrant por `instance_id`
  (`secguard__<instance>__public__...` y `...__case__...`). Con ambos valores se obtiene SQLite,
  checkpoints, artefactos y vectores separados sin levantar un segundo Qdrant.
- **Alternativas consideradas**:
  - Segundo servidor Qdrant: más infraestructura y otra credencial/puerto; no aporta aislamiento
    adicional para una demo local.
  - Copiar el volumen de Qdrant: frágil y propenso a mezclar generaciones.
  - Reutilizar `storage/demo`: prohibido por el alcance y mezclaría datos.
- **Descartado**: detener o reconstruir el Qdrant compartido; las pruebas de indisponibilidad usan
  clientes/probes aislados.

## 2. Identificador estable y marcador de instancia

- **Decisión**: `demo-007/instance.json` con `instance_id`, `feature="007"`, fecha de preparación y
  revisión de esquema. La preparación verifica que el marcador coincida con `SECGUARD_INSTANCE_ID` y
  se niega a escribir en `storage/` o `storage/demo`.
- **Rationale**: el directorio por sí solo no prueba qué instancia lo creó; el marcador permite
  detectar una raíz equivocada antes de tocar datos y hace visible la identidad de la demo.
- **Alternativas**: tabla nueva (migración innecesaria), confiar en el nombre del directorio
  (frágil), variable de entorno sin persistencia (no sobrevive al reinicio).

## 3. Preparación idempotente reutilizando servicios

- **Decisión**: un módulo `src/secguard_advisor/seed/demo_007.py` y un CLI delgado
  `scripts/prepare_demo_007.py` con `--validate` (solo lectura) e `--init-marker` (primera escritura,
  tras validar y antes de Alembic), que:
  1. reutiliza `seed_demo` para el caso de IA y el dataset sintético (segundo caso para aislamiento);
  2. crea o recupera el **caso general** por título fijo;
  3. ingesta los documentos ficticios generales con `ingest_document` (idempotente por
     `scope_key + sha256`);
  4. aprovisiona un contacto de demostración y su vínculo;
  5. ingesta el corpus público con `ingest_public_corpus_locked` y el índice de la instancia.
- **Rationale**: todas las piezas ya existen y son idempotentes; no se agregan tablas ni rutas de
  producto. La guarda de raíz/marcador se ejecuta antes de crear la base o escribir; `--init-marker`
  es la primera escritura autorizada y ocurre antes de Alembic, para no adoptar una base ajena ni tocar
  `storage/`.
- **Alternativas**: preparar todo desde la interfaz (requiere códigos y pasos manuales), un script que
  duplique la lógica de ingesta (redundante y riesgoso).

## 4. Contacto de demostración sin mostrar códigos

- **Decisión**: la preparación crea el contacto con un chat ficticio (`700000001`), lo deja
  `verified` / `consent_status=granted` / `active=true`, vinculado al caso, con
  `verification_method="demo_seed"` y `verified_by="Preparación de demostración 007"`.
- **Rationale**: el transporte simulado no expone el código al presentador; mostrarlo en la UI o en
  logs sería un mecanismo inseguro. La provisión ocurre solo en una base ficticia y no altera el flujo
  de verificación del producto.
- **Alternativas**: mostrar el código del stub en la UI (inseguro), registrarlo en logs (secreto),
  omitir la verificación y dejar el contacto inactivo (no permite el envío).

## 5. Documentos y CSV

- **Decisión**: usar los insumos ficticios existentes:
  - `docs/presentacion/insumos-demo/politica-acceso-remoto-demo.md`
  - `docs/presentacion/insumos-demo/procedimiento-gestion-vulnerabilidades-demo.md`
  - `docs/presentacion/insumos-demo/hallazgos-demo-ficticios.csv` (5 filas Qualys, QID 900001/900003/
    900004/900005)
  - corpus público verificado (NIST/OWASP) para recuperación y citas.
- **Rationale**: permiten preguntas con respuesta comprobable, importación válida, informe ejecutivo y
  reglas con coincidencia (`qid=900001`) y sin coincidencia (`qid=999999999`). No se usan datos
  privados.
- **Alternativas**: crear documentos nuevos (innecesario), reutilizar el caso de IA como caso base
  (no es general), usar el CSV privado (prohibido).

## 6. Exportación de la guía a PDF

- **Decisión**: `scripts/render_guide.py` convierte el Markdown con `markdown-it-py` (dependencia de
  desarrollo, instalada con `uv`), **incrusta cada imagen como `data:` URI** (no asume que `file://`
  baste), envuelve en HTML con CSS de impresión A4, hace una preflight con Chrome que exige
  `img.complete && img.naturalWidth > 0` para todas las imágenes y luego llama a `render_pdf`
  (Playwright/Chrome local) ya usado por el informe ejecutivo.
- **Rationale**: reutiliza el renderizador local existente, no usa CDN y mantiene una sola fuente
  Markdown. `markdown-it-py` es puro Python y va en el grupo `dev`.
- **Alternativas**: `pandoc` (no instalado), conversión manual a HTML (frágil y duplicada), `marked`
  de Node (añade ruido al lockfile npm), confiar en el visor de Markdown (no produce PDF) o pasar rutas
  `file://` sin comprobar su carga (puede producir un PDF sin imágenes).

## 7. Diagrama de arquitectura en el PDF

- **Decisión**: reemplazar el bloque Mermaid de la guía por una imagen relativa
  `docs/presentacion/imagenes/14-arquitectura.png`, generada localmente desde un SVG propio
  (`14-arquitectura.svg`) con Chrome/Playwright. El SVG refleja la arquitectura implementada
  (FastAPI/Jinja/HTMX, SQLite, Qdrant, Ollama, LangGraph, `findings_query`, notificaciones/reglas,
  evidencia) y usa fondo claro para impresión.
- **Rationale**: Mermaid no se renderiza solo al imprimir; no se instala Mermaid CLI ni se depende de
  un servicio. La imagen es legible en Markdown y en PDF.
- **Alternativas**: captura del HTML interactivo oscuro (poco apta para impresión y con pestañas),
  Mermaid CLI (dependencia pesada), dejar el bloque como código (el PDF mostraría texto).

## 8. Pruebas de fallo sin controles de producto

- **Decisión**: las garantías se comprueban con pruebas automatizadas y infraestructura aislada:
  - Qdrant caído: se reutiliza `tests/integration/test_qdrant_availability.py` con un probe/cliente
    apuntando a un puerto sin servicio; no se detiene el Qdrant compartido.
  - Resultado incierto: se reutilizan las pruebas de 006 con `StubTelegramTransport.uncertain_on`.
  - Revocación y sin coincidencias: pruebas de servicio de 006.
  - Aislamiento y persistencia: prueba nueva del seed de 007.
- **Rationale**: no se agregan botones ni formularios para provocar fallos; la demo normal recorre
  caminos válidos y las garantías se evidencian con pruebas.

## 9. Duración observada

- **Decisión**: registrar por separado (a) la duración del recorrido automatizado medida por pytest y
  (b) cualquier ensayo humano, etiquetado como tal. El objetivo de 15 minutos es de presentación y su
  ensayo es recomendado, no bloqueante.
- **Rationale**: no se usa una medición automatizada para afirmar un tiempo humano ni se convierte el
  ensayo en una aprobación obligatoria.

## 10. Evidencia de proveedores de 005

- **Decisión**: conservar la evaluación del 2026-11-23 (Ollama 6/10, DeepSeek 6/9, Anthropic 4/9;
  S08 bloqueado en externos) como evidencia **parcial** y distinguirla de las pruebas externas nuevas,
  que no se autorizan en 007.
- **Rationale**: existe evidencia real de evaluación; afirmar que nunca se probaron proveedores sería
  falso. Ningún proveedor se declara ganador y la aceptación externa sigue pendiente.

## 11. Estrategia de pruebas

- **Decisión**: reutilizar las suites de 001–006 y agregar solo:
  - preparación/idempotencia/persistencia y separación de instancias;
  - recorrido integrado de 007 sobre una instancia temporal;
  - exportación de la guía a PDF.
- **Rationale**: evita repetir pruebas de cada incremento y cubre lo nuevo de la demostración.

## 12. Datos y esquema

- **Decisión**: no hay tablas ni migraciones nuevas. La instancia reutiliza `cases`, `documents`,
  `qualys_imports`, `report_versions`, `contact_channels`, `notification_rules`, eventos y
  evaluaciones existentes.
- **Rationale**: 007 demuestra, no modela datos nuevos. El marcador de instancia es un archivo, no una
  tabla.
