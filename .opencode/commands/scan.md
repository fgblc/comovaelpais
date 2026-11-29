---
description: Verifica endpoints y recoge documentos nuevos en corpus/
agent: general
---

Recolecta fuentes nuevas para $ARGUMENTS (si está vacío, todas):

1. Carga `spain-eu-sources` y `evidence-protocol`. Reclama un bead con `bd ready` / `bd update --claim`.
2. Para cada fuente en `config/sources.yaml` con `status: candidate`, comprueba el endpoint y cámbialo a `verified` solo si responde y contiene lo esperado.
3. Ejecuta los collectors (`scripts/collect.py`) sobre fuentes `verified`. Guarda contenido + `.meta.yaml` + watermark + log de ejecución en `corpus/`.
4. **No escribas en `ledger/`**: la extracción es un paso posterior.
5. Haz un commit por documento con `scripts/commit.sh`, incluyendo `Source-URL`, `Source-Sha256`, `Run-Id`, `Bead-Id` y `Agent`.

Informa de documentos nuevos, endpoints verificados y errores.
