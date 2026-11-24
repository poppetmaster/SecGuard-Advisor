# Pruebas externas — requisitos, no ejecutadas

**Fecha**: 2026-11-24  
**Estado**: documentadas y **no ejecutadas** en 007. La existencia de claves no autoriza su uso.

## 1. Proveedores reales de IA

Requisitos:

- Autorización explícita del responsable por corrida, con proveedor y modelo.
- Presupuesto aprobado y límite de gasto; sin llamadas pagadas en 007.
- Contenido público o ficticio; nunca CSV privado de Qualys ni derivados.
- Registro de proveedor, modelo, solicitudes, tokens, latencia y costo.
- Criterio de fallo: sin fallback automático; un error se reporta y no se promete calidad.
- Evidencia esperada: solicitud, respuesta, consumo, costo y resultado de la validación factual.

## 2. Envío real de Telegram

Requisitos:

- `TELEGRAM_BOT_TOKEN` configurado fuera del repositorio (`.env`), nunca en SQLite, UI, capturas o logs.
- Chat de prueba acordado y destinatario verificado, consentido y vinculado al caso.
- Autorización explícita del envío de resumen y PDF; un solo destinatario y una sola versión.
- Evidencia esperada: `provider_message_id`, estado por componente, hash del PDF y manifiesto.
- «Aceptado» no se presenta como entregado ni leído.

## 3. Estado

No se ejecutaron llamadas pagadas ni envíos reales. La aceptación local de 007 usa
`StubTelegramTransport`, datos ficticios y almacenamiento temporal.
