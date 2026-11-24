# Contrato — Instancia de demostración y exportación de la guía (007)

**Fecha**: 2026-11-24  
**Tipo**: contrato de comandos locales (Makefile/CLI) y de artefactos de documentación. No agrega
endpoints HTTP ni canales.

## 1. Variables de instancia

| Variable | Valor de la demo | Regla |
|---|---|---|
| `SECGUARD_STORAGE_DIR` | `<repo>/demo-007` | Raíz propia; prohibido `storage/` y `storage/demo` |
| `SECGUARD_INSTANCE_ID` | `demo007` | Slug válido; namespace de Qdrant y lock |
| `SECGUARD_TELEGRAM_TRANSPORT` | `stub` | Sin red; el transporte real no se usa en 007 |
| `SECGUARD_CORPUS_DIR` | `data/corpus` (por defecto) | Solo lectura; el corpus ya está verificado |

Las claves de proveedores y el token de Telegram permanecen en `.env` (ignorado por Git). No se
imprimen, no se escriben en SQLite y no forman parte de la evidencia.

## 2. Comandos

### `make demo-007-prepare`

Prepara o repara la instancia de forma idempotente:

1. valida raíz e identidad con `scripts/prepare_demo_007.py --validate` (estrictamente de solo
   lectura: no crea directorios, base ni marcador);
2. inicializa el marcador con `scripts/prepare_demo_007.py --init-marker` (primera escritura, solo
   después de validar; no-op si el marcador ya es válido);
3. exige `data/corpus/manifest.json` y `originals/` (si faltan, sale con código 2);
4. ejecuta `alembic upgrade head` con la raíz de la demo;
5. ejecuta `scripts/prepare_demo_007.py` (revalida, exige marcador, seed, documentos, contacto y
   corpus; acepta la base creada por Alembic).

**Salida esperada**: una línea con `instance_id`, ruta de la instancia, id del caso general, alias del
contacto, cantidad de documentos, fragmentos y resultados del corpus. Código 0 si todo está listo; 2
si falta esquema o corpus; 3 si el lock de instancia está ocupado; 4 si la raíz o el marcador no son
válidos.

**Idempotencia**: una segunda ejecución no duplica caso, documentos, contacto, vínculo ni evaluaciones.

### `make demo-007`

Ejecuta `demo-007-prepare` y arranca el servidor en `127.0.0.1:8001`, un worker, con la raíz y el
`instance_id` de la demo y el transporte `stub`. No toca otras instancias.

### `make demo-007-status`

Solo lectura. Muestra la ruta, el `instance_id`, el marcador, y conteos de casos, documentos,
instantáneas, versiones, contactos y evaluaciones de la demo. No prepara, no envía y no modifica datos.

### `make guide-pdf`

Ejecuta `scripts/render_guide.py` y escribe
`docs/presentacion/Guia_Estudio_y_Demo_SecGuard_Advisor.pdf`.

- Entrada: `docs/presentacion/Guia_Estudio_y_Demo_SecGuard_Advisor.md`.
- Imágenes: rutas relativas al directorio de la guía; si una no existe, sale con código 2.
- Diagrama: `docs/presentacion/imagenes/14-arquitectura.png` (generado desde
  `14-arquitectura.svg`); no se interpreta Mermaid.
- Render: `markdown-it-py` (dependencia de desarrollo) + `render_pdf` con Chrome local.
- Imágenes: se incrustan como `data:` URI y una preflight de Chrome exige
  `img.complete && img.naturalWidth > 0` para todas; no se supone que `file://` baste.
- Salida: PDF A4 con imágenes y diagramas; código 0 si se genera, 2 si falta una imagen, 3 si falta
  Chrome/Playwright.
- El SHA-256 registrado identifica el PDF final efectivamente revisado; se registra también el de la
  guía usada. No se exige igualdad binaria entre renderizados independientes; una regeneración
  posterior exige verificar el nuevo artefacto y actualizar ambos hashes y la evidencia.

## 3. Guardas de seguridad

- `--validate` no escribe. `--init-marker` es la primera escritura y **falla** si la raíz resuelta es
  `storage/`, cualquier descendiente de `storage/`, `storage/demo` o una raíz no vacía sin marcador 007
  válido. La preparación posterior acepta una base 007 creada por Alembic cuando el marcador coincide.
- La verificación de aislamiento usa rutas temporales y comparación de archivos/datos; no se usa
  `git status` como prueba.
- El marcador `instance.json` debe coincidir con `SECGUARD_INSTANCE_ID`; si no, no se escribe nada.
- El contacto de demostración se provisiona solo en la base ficticia; no se muestra ningún código de
  verificación ni se agrega un mecanismo de producto para exponerlo.
- Las pruebas de indisponibilidad usan probes/clientes aislados; no detienen el Qdrant compartido.
- Ningún comando de 007 envía mensajes reales ni llama a proveedores pagados.

## 4. Criterios de aceptación del contrato

1. `make demo-007-prepare` dos veces produce los mismos conteos y no duplica registros; una raíz nueva
   pasa por `--validate` → `--init-marker` → Alembic → preparación sin rechazar su propia base.
2. `demo-007/` existe y `storage/`/`storage/demo` no cambian.
3. `make demo-007` sirve la interfaz en `127.0.0.1:8001` con la instancia `demo007`.
4. `make guide-pdf` genera un PDF con todas las imágenes referenciadas.
5. `make demo-007-status` no modifica datos ni envía nada.
