---
description: Verifica la fecha de toma de posesión y congela los KPIs en T0
agent: general
---

Ejecuta el bead `espana2030-10m.1` (o el siguiente `bd ready` de la épica T0):

1. Carga la skill `evidence-protocol` y `spain-eu-sources`.
2. Verifica la fecha exacta de **toma de posesión** del Gobierno en fuente primaria (BOE, La Moncloa o Congreso). Guarda la instantánea en `corpus/` y rellena `config/government.yaml` con `source` + `highlight`. Si no hay fuente primaria concluyente, deja el valor en `null` y documenta el bloqueo. Nunca inventes la fecha.
3. Congela los indicadores de `config/indicators.yaml` en esa fecha: un archivo por indicador en `ledger/baseline/` con valor, unidad, periodo, `release_date`, `source` y `highlight`.
4. Ejecuta `python3 scripts/validate.py`.
5. Haz un commit atómico con `scripts/commit.sh` y deja el bead en `in_progress`. No lo cierres: `/close` lo cerrará tras PR fusionado y revisión.

No escribas ningún dato sin instantánea guardada.
