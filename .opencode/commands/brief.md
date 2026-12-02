---
description: Genera un resumen en español desde hechos verificados
agent: general
---

Genera el resumen del periodo $ARGUMENTS (por defecto, hoy):

1. Carga `evidence-protocol`. Reclama un bead con `bd ready` / `bd update --claim`.
2. Usa el agente `editor`: lee **solo** hechos `status: verified` del ledger.
3. Cada punto lleva afirmación, cita literal y enlace a la fuente. Tono neutral; distingue promesa, anuncio y ejecución.
4. Guarda en `reports/YYYY-MM-DD/brief.md` con fecha y beads usados.
5. Ejecuta `python3 scripts/validate.py` y haz commit con `scripts/commit.sh`.

Si una afirmación no se puede citar, omítela.
