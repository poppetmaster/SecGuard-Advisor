# Matriz de correspondencia con la rúbrica — 007

**Fecha**: 2026-11-24  
**Fuente**: `docs/referencias/02-Rubrica_PAIII_2026.xlsx`, hoja **Rubrica**, columnas A
(«Resultado aprendizaje») y B («Factores / Criterios»), filas 12–66.  
**Alcance**: correspondencia de evidencia; no es una calificación, no declara nivel alcanzado y no
sustituye la evaluación académica.

| Resultado / criterio | Evidencia 007 | Estado | Límite |
|---|---|---|---|
| R.6.1 Cr1 Problema y contexto | Especificaciones 001–007, caso general ficticio, alcance y activos | Comprobado localmente | Sin validación académica |
| R.6.1 Cr2 Elección del modelo | Evaluación 005 del 2026-11-23 (Ollama 6/10, DeepSeek 6/9, Anthropic 4/9; S08 bloqueado en externos) | Parcial | Sin proveedor aceptado ni ganador; presupuesto no aprobado |
| R.6.1 Cr3 Integración del modelo | Producto en ejecución, recorrido 007, informe y notificaciones | Comprobado localmente | Envío real de Telegram no verificado |
| R.6.1 Cr4 Evaluación del desempeño | Métricas RAG de 001/004, validación Qualys de 002 y evaluación 005 | Parcial | SC-001/SC-003 de 001 no ejecutadas |
| R.6.2 Cr5 Tareas automatizables | Ingesta, recuperación, `findings_query`, informe, envío manual y regla automática | Comprobado localmente | Reglas automáticas solo con datos ficticios |
| R.6.2 Cr6 Eficiencia | Duración automatizada del recorrido y panel de uso | Parcial | Sin medición humana formal ni rendimiento |
| R.6.2 Cr7 Riesgos éticos | Datos ficticios, controles de privacidad, sin Qualys privado a externos | Comprobado por diseño | Sin auditoría externa |
| R.6.2 Cr8 Documentación replicable | README, constitución, guía, quickstart y demo | Comprobado localmente | SC-010 no ejecutada |
| RA1/RA2 Comunicación | Guía, guion de 60 s, recorrido y matriz | Parcial | Sin evaluación oral formal |
| R.7.1 Cr1–Cr3 Pipeline de datos | Validación, staging, snapshots y procedencia Qualys | Comprobado localmente | 003 suspendida |
| R.7.2 Cr4–Cr6 MLOps | Qdrant local y operación documentada | Futuro | MLflow/Prefect y despliegue continuo no implementados |

## Límites de la matriz

- Las filas «parcial» y «futuro» no se presentan como cumplidas.
- No se declara aprobación del equipo, del profesor ni de la universidad.
- La evidencia externa de 005 es histórica y parcial; 007 no ejecuta pruebas externas nuevas.
