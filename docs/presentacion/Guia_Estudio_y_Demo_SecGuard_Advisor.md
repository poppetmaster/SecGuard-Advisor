# Guía de estudio y demo — SecGuard Advisor

**Fecha:** 2026-11-24  
**Estado:** 007 implementada localmente; T001–T026 completadas. Envío real de Telegram y llamadas
pagadas no ejecutados. 003 permanece suspendida.

## 1. Resumen oral de 60 segundos

**Guion para decir:**

> SecGuard Advisor es un agente consultor defensivo para ciberseguridad empresarial. Permite cargar
> documentos, preguntar con citas verificables y memoria por caso, importar un CSV de Qualys y consultar
> los hallazgos de forma estructurada. Con esos datos genera un informe ejecutivo con tarjetas, gráficas
> y PDF, y puede enviarlo por Telegram con autorización explícita: envío manual o una regla automática
> ante una importación confirmada. Todo queda en evidencia: versión, manifiesto, intentos, estados y
> recuperación. La demo usa datos ficticios y transporte simulado; no se enviaron mensajes reales.

**Cuatro frases para memorizar:**

1. La fuente de verdad es SQLite; Qdrant es un índice derivado y reconstruible.
2. El modelo propone, la aplicación valida y la persona decide.
3. «Aceptado por Telegram» no significa entregado ni leído.
4. La demo es reproducible: `make demo-007-prepare` y `make demo-007`.

**Lo que no conviene decir:** que el envío real está verificado, que hay un proveedor ganador o que las
validaciones humanas de 001 están hechas.

## 2. Qué está construido

| Incremento | Estado real |
|---|---|
| 001 Consulta documental | Casos, documentos, recuperación, citas, memoria y revisión humana. Aceptación local con 662 registros y consultas reales; SC-001/SC-003 no ejecutadas. |
| 002 Qualys | Importación validada, staging, snapshots, filtros y `findings_query`. |
| 004 Qdrant | Servidor local persistente, índice derivado, aceptado localmente. |
| 005 Generador configurable | Ollama operativo; adaptadores DeepSeek/Claude con controles. Evaluación real del 2026-11-23: Ollama 6/10, DeepSeek 6/9, Anthropic 4/9; S08 bloqueado en externos. Sin proveedor aceptado en uso real. |
| 006 Informe y notificaciones | Informe ejecutivo, PDF, contactos, envío manual, reglas automáticas y recuperación. Solo transporte simulado; envío real no verificado. |
| 007 Aceptación integrada | Instancia `demo-007`, recorrido completo, evidencia, guía, matriz y PDF. |

## 3. Recorrido de 15 minutos (demo 007)

Objetivo de presentación. El ensayo humano es recomendado y no bloqueante; la duración del test
automatizado se registra aparte y no se presenta como tiempo humano.

| Paso | Acción | Resultado esperado |
|---|---|---|
| 1 | Abrir **Casos** y el caso «Operaciones de ciberseguridad (demostración)» | Caso ficticio con aviso de escenario educativo |
| 2 | **Documentos**: revisar los dos documentos ficticios | Documentos disponibles y fragmentos procesados |
| 3 | **Consulta documental**: preguntar cada cuánto se revisan los accesos remotos | Respuesta con cita literal y fragmento fuente |
| 4 | Segunda pregunta: quién aprueba las excepciones | Seguimiento con memoria del caso |
| 5 | **Vulnerabilidades**: cargar `hallazgos-demo-ficticios.csv` (importación #1) | Vista previa validada y confirmación |
| 6 | Preguntar por vulnerabilidades de severidad 5 | Respuesta con `findings_query` y snapshot |
| 7 | **Informe ejecutivo**: generar desde la instantánea | Tarjetas, gráficas ECharts y PDF |
| 8 | **Preparar envío manual**: revisar manifiesto y confirmar | Resumen y PDF aceptados por el transporte simulado |
| 9 | **Reglas automáticas**: crear y activar R1 con `qid=900001` | Regla activa con el contacto preparado |
| 10 | Importar `hallazgos-demo-ficticios-coincidente.csv` (importación #2) y confirmar | Informe y envío automático aceptado |
| 11 | Crear y activar R2 con `qid=999999999`; importar `hallazgos-demo-ficticios-sin-coincidencia.csv` (importación #3) | Evaluación omitida: «Sin registros que cumplan las condiciones»; sin envío |
| 12 | **Informes y notificaciones** y **Procesar evaluaciones pendientes** | Historial por componente; sin pendientes y sin duplicados |

![Caso general de demostración](imagenes/15-caso-007.png)

![Documentos ficticios disponibles](imagenes/16-documentos-007.png)

![Consulta documental con cita](imagenes/17-consulta-007.png)

![Vulnerabilidades importadas](imagenes/18-vulnerabilidades-007.png)

![Informe ejecutivo](imagenes/19-informe-007.png)

![Historial de notificaciones](imagenes/20-notificaciones-007.png)

![Reglas y evaluaciones](imagenes/21-reglas-007.png)

En móvil, la navegación se conserva:

![Caso en móvil](imagenes/22-caso-mobile-007.png)

![Reglas en móvil](imagenes/23-reglas-mobile-007.png)

## 4. Arquitectura implementada

![Arquitectura implementada](imagenes/14-arquitectura.png)

- **Navegador + HTMX:** interfaz multipágina con renderizado del servidor.
- **FastAPI + Jinja2:** rutas, alcance por caso y plantillas.
- **SQLite:** fuente de verdad para casos, documentos, mensajes, importaciones, informes, contactos,
  reglas, eventos y evaluaciones.
- **Qdrant:** índice derivado, namespaced por instancia; no es la fuente de verdad.
- **Ollama:** `qwen3.5:9b` genera; `embeddinggemma` produce embeddings. DeepSeek/Claude tienen
  adaptadores, pero no aceptación externa.
- **LangGraph:** turno, memoria y decisión de herramienta.
- **`findings_query`:** consulta Qualys por caso en SQLite; no multiplica por CVE ni devuelve `Results`.
- **Telegram:** transporte simulado en la demo; el real no se usó.
- **LangSmith:** opcional y acotado a metadatos.

## 5. Problema, datos, evidencia y costos

| Dimensión | Qué se presenta | Evidencia | Límite |
|---|---|---|---|
| Problema | Consultoría defensiva con evidencia verificable y supervisión humana | Especificaciones 001–007, casos y recorrido | No certifica cumplimiento ni sustituye una auditoría |
| Datos | Documentos públicos/ficticios, caso ficticio y CSV Qualys ficticio | `docs/presentacion/insumos-demo/`, corpus verificado | Sin datos privados de Qualys en la demo |
| Evidencia | Citas, snapshots, versiones, manifiestos, estados e intentos | `docs/evidencia/001–007` | SC-001/SC-003 de 001 no ejecutadas |
| Costos | Ollama y embeddings locales; sin llamadas pagadas | `ai_requests` y panel de uso | Presupuesto API no aprobado; proveedores externos no aceptados |
| Automatización | Importación, recuperación, informe y notificación | Recorrido 007 | Reglas y envío real sujetos a autorización |

## 6. Correspondencia con la rúbrica disponible

Fuente: `docs/referencias/02-Rubrica_PAIII_2026.xlsx`, hoja **Rubrica**, columnas A
(«Resultado aprendizaje») y B («Factores / Criterios»), filas 12–66. Es una correspondencia de
evidencia, no una calificación ni una declaración de nivel alcanzado.

| Resultado / criterio | Evidencia 007 | Estado | Límite |
|---|---|---|---|
| R.6.1 Cr1 Problema y contexto | Especificaciones, caso general y alcance | Comprobado localmente | Sin validación académica |
| R.6.1 Cr2 Elección del modelo | Evaluación 005 (Ollama/DeepSeek/Claude) | Parcial | Sin proveedor aceptado ni ganador |
| R.6.1 Cr3 Integración del modelo | Producto y recorrido integrado | Comprobado localmente | Envío real no verificado |
| R.6.1 Cr4 Evaluación del desempeño | Métricas RAG/Qualys y evaluación 005 | Parcial | SC-001/SC-003 de 001 pendientes |
| R.6.2 Cr5 Tareas automatizables | Ingesta, recuperación, `findings_query`, informe | Comprobado localmente | Sin reglas automáticas reales |
| R.6.2 Cr6 Eficiencia | Duración automatizada del recorrido y panel de uso | Parcial | Sin medición humana formal |
| R.6.2 Cr7 Riesgos éticos | Datos ficticios, privacidad y límites | Comprobado por diseño | Sin auditoría externa |
| R.6.2 Cr8 Documentación replicable | README, constitución, guía y demo | Comprobado localmente | SC-010 no ejecutada |
| RA1/RA2 Comunicación | Guía, guion de 60 s y matriz | Parcial | Sin evaluación oral formal |
| R.7.1 Cr1–Cr3 Pipeline de datos | Validación, staging y snapshots Qualys | Comprobado localmente | 003 suspendida |
| R.7.2 Cr4–Cr6 MLOps | Qdrant local y operación documentada | Futuro | MLflow/Prefect no implementados |

## 7. Pruebas: local, histórica y externa

- **Local (007):** `StubTelegramTransport`, datos ficticios y almacenamiento temporal. La preparación,
  el recorrido integrado, la persistencia, las garantías y el PDF se verifican sin red externa.
- **Evidencia histórica 005:** la evaluación del 2026-11-23 es real y parcial (Ollama 6/10, DeepSeek
  6/9, Anthropic 4/9; S08 bloqueado en externos). No se repite ni se declara aceptación.
- **Externa nueva (no ejecutada):** proveedores reales de IA y envío real a un chat Telegram de prueba.
  Requieren autorización explícita, presupuesto y destinatario; la existencia de claves no autoriza.
  Ver `docs/evidencia/007-aceptacion-integrada-demo/pruebas-externas.md`.

## 8. Preparar y arrancar la demo

```bash
make corpus                  # una vez, si faltan los originales
make qdrant-up               # servidor Qdrant local
make demo-007-prepare        # validar → marcador → migraciones → datos
make demo-007                # http://127.0.0.1:8001
make demo-007-status         # solo lectura
```

La instancia es `demo-007/` con `SECGUARD_INSTANCE_ID=demo007`, Ollama local y Telegram `stub`.
No se modifica `storage/` ni `storage/demo`. Detener el servidor conserva los datos.

## 9. Limitaciones y pendientes reales

- Envío real de Telegram no verificado.
- Sin llamadas pagadas ni presupuesto API aprobado.
- SC-001 (recorrido humano cronometrado) y SC-003 (diez revisiones semánticas) de 001 no ejecutadas.
- SC-010 de 006 (recorrido manual cronometrado) no ejecutada.
- Revisión en navegadores distintos de Chrome local.
- 003 suspendida; no se introducen P1–P4.
- La correspondencia con la rúbrica no constituye aprobación académica.

## Anexo A. Capturas

Las capturas del recorrido están en `docs/evidencia/007-aceptacion-integrada-demo/capturas/` y las
imágenes de esta guía en `docs/presentacion/imagenes/`. Todas las rutas son relativas.
