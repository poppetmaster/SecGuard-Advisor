# Specification Quality Checklist: Aceptación integrada y preparación de la demostración

**Purpose**: Validate specification completeness and quality before proceeding to planning
**Created**: 2026-11-24
**Updated**: 2026-11-24 (precisiones de planificación: duración, evidencia 005 y separación preparación/recorrido/pruebas)
**Feature**: [spec.md](../spec.md)

## Content Quality

- [x] No implementation details (languages, frameworks, APIs)
- [x] Focused on user value and business needs
- [x] Written for non-technical stakeholders
- [x] All mandatory sections completed

## Requirement Completeness

- [x] No [NEEDS CLARIFICATION] markers remain
- [x] Requirements are testable and unambiguous
- [x] Success criteria are measurable
- [x] Success criteria are technology-agnostic (no implementation details)
- [x] All acceptance scenarios are defined
- [x] Edge cases are identified
- [x] Scope is clearly bounded
- [x] Dependencies and assumptions identified

## Feature Readiness

- [x] All functional requirements have clear acceptance criteria
- [x] User scenarios cover primary flows
- [x] Feature meets measurable outcomes defined in Success Criteria
- [x] No implementation details leak into specification

## Demo-Specific Checks

- [x] La instancia de demostración es separada, persistente y claramente identificada (FR-001, FR-004,
      FR-005).
- [x] La preparación no modifica `storage/` ni `storage/demo` y es idempotente (FR-002, FR-003, SC-009).
- [x] El recorrido cubre caso, documentos, cita, memoria, Qualys, `findings_query`, informe, envío
      manual, regla automática e historial (FR-006 a FR-015).
- [x] Las garantías se demuestran y no solo se describen (FR-020 a FR-026, SC-004).
- [x] La selección de generador y el panel de uso se muestran sin declarar ganador (FR-016 a FR-019).
- [x] Las claves quedan fuera del repositorio y de la evidencia (FR-017).
- [x] La guía se actualiza con imágenes relativas, guion de 60 s y recorrido de 15 min, y su PDF
      conserva imágenes (FR-027, FR-028, SC-005).
- [x] La matriz distingue comprobado, pendiente y futuro, sin inventar cumplimiento (FR-029, FR-030,
      SC-006).
- [x] La aceptación local simulada se separa de proveedores reales y Telegram real (FR-032 a FR-034,
      SC-007).
- [x] La autorización, el presupuesto y el destinatario externos quedan explícitos y no ejecutados
      (FR-033, FR-034).
- [x] 003 sigue suspendida y no se introducen P1–P4 (FR-035).
- [x] No se agregan correo, WhatsApp ni canales nuevos (FR-036).
- [x] No se envían datos privados de Qualys a servicios externos (FR-037).
- [x] Las validaciones humanas de 001 siguen siendo no bloqueantes (FR-038).
- [x] Se reutilizan informes, gráficas, contactos, reglas y panel de consumo (FR-039).
- [x] El alcance no agrega funciones ajenas ni pruebas redundantes (FR-040).
- [x] Las decisiones realmente pendientes están listadas con valor por defecto (D-01 a D-06).

## Planning Precisions (2026-11-24)

- [x] El recorrido de 15 minutos se registra como objetivo de presentación; el ensayo humano es
      recomendado y no bloqueante, y cualquier duración observada se etiqueta como humana o
      automatizada (SC-001).
- [x] La evidencia de proveedores de 005 se conserva y se distingue de las pruebas externas nuevas no
      autorizadas; no se afirma que nunca se probaron proveedores (FR-019, SC-008, supuestos).
- [x] Preparación por comandos, recorrido normal por interfaz y pruebas técnicas de fallo quedan
      separados; no se agregan controles de producto para provocar fallos (FR-015, FR-041).
- [x] Las pruebas de indisponibilidad usan infraestructura aislada y no detienen servicios compartidos
      (FR-041).

## Implementation Precisions (2026-11-24)

- [x] La validación de raíz y marcador ocurre antes de Alembic, de crear la base o de escribir; rechaza
      `storage/`, sus descendientes y bases ajenas (FR-002).
- [x] El aislamiento se verifica con rutas temporales y comprobaciones de archivos y datos, no con
      `git status` (FR-042).
- [x] La instancia fija Ollama, el modelo local vigente y Telegram `stub` en su configuración persistida,
      sin heredar proveedores externos ni tocar otras instancias (FR-005).
- [x] El contacto ficticio solo se aprovisiona tras validar instancia 007 y transporte simulado
      (FR-043).
- [x] La exportación comprueba imágenes cargadas en Chrome y PDF con contenido visible; el diagrama es
      una imagen renderizada (FR-044, SC-005).
- [x] El recorrido define importación y regla concretas para envío manual, regla coincidente y regla sin
      coincidencias, conservando la evidencia de la evaluación omitida.

## Correction Batch (2026-11-24)

- [x] `--validate` es estrictamente de solo lectura; `--init-marker` es la primera escritura, después
      de validar y antes de Alembic; la base 007 creada por Alembic se acepta (FR-002).
- [x] La interfaz de configuración de IA y el panel de consumo tienen comprobación explícita con
      cobertura existente: tres proveedores, modelo, solicitudes, tokens, latencia, costo, estados no
      disponibles y ausencia de claves (FR-016–FR-019, SC-008).
- [x] La persistencia tras reinicio incluye documentos y fragmentos, conversación, instantáneas,
      versiones y PDF, contactos, reglas, eventos y evaluaciones (FR-004, SC-003).
- [x] La exportación y revisión visual definitivas del PDF ocurren después de la matriz y de la última
      edición de la guía (FR-027–FR-031, SC-005).
- [x] El mapa de cobertura incluye FR-042, FR-043 y FR-044 con tareas concretas.
- [x] No se exige un número mínimo de páginas; se comprueban contenido, imágenes cargadas, diagrama y
      legibilidad (FR-044, SC-005).
- [x] `T001` conserva `storage/` ignorado y agrega `demo-007/`; el handoff reconoce que las tareas ya
      existen.

## Final Validation Batch (2026-11-24)

- [x] N1: el SHA-256 identifica el PDF final revisado y se registra también el de la guía usada; no se
      exige igualdad binaria entre renderizados; una regeneración exige verificar el nuevo artefacto y
      actualizar ambos hashes y la evidencia.
- [x] N2: el target no crea la raíz con `mkdir` antes de `--validate`; `--init-marker` crea la raíz
      después de validar.
- [x] N3: B3 se limita a guía base, arquitectura y herramienta; el PDF final se revisa en B4.
- [x] N4: T011 tiene una sola evidencia consolidada.
- [x] N5: FR-035–FR-040 tienen tareas concretas en el mapa de cobertura.
- [x] N6: la lectura de la rúbrica fija un método local de solo lectura.

## Notes

- Los nombres de componentes ya adoptados por el proyecto (Qdrant, Ollama, DeepSeek, Claude, Telegram,
  SQLite) aparecen como contexto de aceptación y dependencias existentes, no como decisiones nuevas de
  implementación. La verificación de «sin detalles de implementación» se interpreta en ese sentido.
- D-01 (raíz de la instancia), D-02 (exportación a PDF) y D-03 (documentos concretos) se resuelven en
  `/speckit.plan`; no bloquean la especificación.
- D-04 y D-05 dependen de autorización del responsable y quedan fuera de la aceptación local.
- No se generó `plan.md`, `tasks.md` ni código en este paso.
