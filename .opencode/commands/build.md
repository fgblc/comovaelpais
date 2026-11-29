---
description: Valida, genera datos y compila el sitio
agent: general
---

Compila el sitio solo si la evidencia es válida:

1. `python3 scripts/validate.py` — si falla, para aquí.
2. `python3 scripts/build-data.py` — genera `site/src/data/` desde `ledger/`.
3. `npm --prefix site run build`.
4. Informa del resultado. No modifiques `site/src/data/` a mano.
