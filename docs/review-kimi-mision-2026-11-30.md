# Revisión de enmienda — Kimi K3.1 Pro (2026-11-30)

[Hilo de la revisión](t3-thread://v2/047fadd7-e990-4633-843f-5084f87e6aa2/thread:delegated-task:command%3Amcp%3A69cb2ccd-a228-4ab2-921a-f79f87e332b8%3Adelegate-task%3A9a0dc474-2da7-42f0-8fa2-9097cfbe4866)

## Veredicto: ACEPTAR CON RECORTE

| Propuesta | Decisión |
| --- | --- |
| `/mision/` estática con respaldos internos | Entra en v1 ahora |
| Canal de sugerencias verificado | Entra en v1; si no hay canal, el bloque no se publica |
| Lista pública con upvotes | **No entra en v1**: requiere v2, backend y revisión de privacidad |
| `LAWS.bend` / `PROOF.bend` | Entran en v1 como comprobación auxiliar del modelo |
| Sustituir `validate.py` por Bend | Prohibido |
| Afirmar imparcialidad, seguridad o auditabilidad absoluta | Prohibido |

El estado sigue siendo **NO-GO para automatizar**.

## Aplicado

- [architecture-v1.md](architecture-v1.md): secciones 11, 13, 14 y 15 enmendadas con el texto decidido; checklist ampliado a 20 pasos.
- [config/mission.yaml](../config/mission.yaml): bloques canónicos con cita literal, ruta, SHA-256 y commit; sin afirmaciones absolutas.
- [schema/mission.schema.json](../schema/mission.schema.json) y validador: comprueban que la cita y el hash coinciden con el archivo referenciado.
- `/mision/` en el sitio, con enlace «Respaldo» junto a cada afirmación y estado generado desde `summary.json`.
- 21 pruebas de evasión, incluidas cita falsa y hash obsoleto en la misión.

## Diferido a v2

Upvotes, backend de participación, identidad seudónima, contadores, retención, moderación y RGPD. Kimi fijó el modelo (cookie `installation_id`, `voter_tag` HMAC, eventos append-only auditables), pero exige aprobación explícita antes de cualquier despliegue. No se ha implementado nada de esto.

## Precisiones sobre Bend

`bend PROOF.bend --verdict` comprueba pruebas sobre la semántica del modelo Bend con el kernel probado. **No** prueba Python, Astro, parsers, archivos reales, fuentes, citas, veracidad, neutralidad ni cumplimiento normativo. Bend complementa `validate.py`; no lo sustituye. `LAWS.bend` será de propiedad humana.
