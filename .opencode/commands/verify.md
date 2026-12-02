---
description: Verificación adversarial de candidatos del ledger
agent: general
---

Verifica los candidatos de $ARGUMENTS (si está vacío, todos los `status: candidate`):

1. Carga `evidence-protocol`. Reclama un bead con `bd ready` / `bd update --claim`.
2. Usa el agente `verifier`: intenta refutar cada candidato, comprueba que la cita aparece literalmente en la instantánea, exige fuente primaria o corroboración, y revisa fecha, unidades y contexto.
3. Cambia solo `status` a `verified`/`rejected` y añade `verification` y `caveats`. No reescribas la afirmación.
4. Ejecuta `python3 scripts/validate.py` y haz commits atómicos con `scripts/commit.sh`.

Informa de verificados, rechazados, pendientes y por qué.
