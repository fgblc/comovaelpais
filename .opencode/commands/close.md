---
description: Cierra un bead solo después de PR fusionado y revisión independiente
agent: general
---

Cerrar el bead $ARGUMENTS. **No lo cierres si el ejecutor del trabajo es quien lo pide sin revisión previa.**

Comprobaciones obligatorias antes de `bd close`:

1. El PR está fusionado en `main` y pasó `.github/workflows/validate.yml`.
2. Existe una revisión independiente (agente `auditor` u otro modelo) sin hallazgos bloqueantes.
3. `python3 scripts/validate.py --readiness` pasa si el bead era fundacional.
4. Los commits llevan `Bead-Id`, `Source-URL`/`Source-Sha256` y `Run-Id` cuando aplica.

Si todo pasa: `bd close <id> "<motivo con PR y revisor>"`. Si falta algo, deja el bead `in_progress` y explica el bloqueo.
