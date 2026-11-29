<img src="assets/icon.svg" width="64" height="64" alt="">

# españa2030

Seguimiento **basado en evidencia** de la acción del Gobierno de España y de la UE: compromisos, indicadores económicos, noticias, inversiones y proyectos.

**Regla rectora:** ninguna afirmación sin `source` + `highlight` (cita literal resaltada) + instantánea guardada. Ver [AGENTS.md](AGENTS.md).

## Estado actual

El repositorio es una **base andamiaje**; todavía no hay hechos verificados:

- El ancla T0 (toma de posesión) está sin verificar en `config/government.yaml`.
- Las fuentes de `config/sources.yaml` están en `status: candidate` hasta comprobar sus endpoints.
- El sitio muestra estados vacíos, no datos inventados.
- **Ningún bead está cerrado**. La revisión independiente de Kimi K3.1 Pro encontró bloqueantes; sus correcciones están aplicadas (ver [docs/review-kimi-2026-11-29.md](docs/review-kimi-2026-11-29.md)), pero hace falta el recorrido vertical antes de cerrar nada.

## Estructura

```
config/     fuentes, indicadores, taxonomía y ancla T0
schema/     esquemas: source, highlight y snapshot obligatorios
corpus/     instantáneas inmutablemente guardadas (contenido + hash + fecha)
ledger/     fuente de verdad: baseline, compromisos, indicadores, eventos, actualizaciones
site/       Astro estático generado desde ledger/
scripts/    collect.py, validate.py, build-data.py, commit.sh
.opencode/  agentes, skills y comandos
docs/       política de git y trazabilidad
reports/    resúmenes en español generados
.beads/     grafo de trabajo (bd), exportado a issues.jsonl
```

## Puesta en marcha

```sh
python3 -m pip install -r requirements.txt
python3 scripts/validate.py
python3 scripts/build-data.py
npm --prefix site install
npm --prefix site run dev
```

La comprobación completa (equivalente a CI):

```sh
python3 scripts/validate.py && python3 scripts/build-data.py && npm --prefix site run build
python3 scripts/validate.py --readiness        # gate de preparación, no solo consistencia
python3 -m unittest discover -s tests -v        # 10 pruebas de evasión del gate
```

Solo los registros `verified` se exportan al sitio; el sitio vuelve a filtrar y CI comprueba los JSON públicos. El validador recalcula hashes, vincula fuente↔instantánea↔registro, exige `evidence_role`, `entailment` y verificación independiente, y rechaza corroboraciones inventadas.

## Grafo de trabajo y git

El trabajo se sigue con **beads** (`bd ready`, `bd update <id> --claim`, `bd close <id>`) y se versiona en `.beads/issues.jsonl`. `main` está protegida: los agentes escriben en `data/auto` y abren PR que solo se integra si pasan validación y build. Un artefacto = un commit con trailers `Bead-Id`, `Source-URL`, `Source-Sha256` y `Run-Id`. Detalle en [docs/git-policy.md](docs/git-policy.md).

El hook `pre-commit` ejecuta el validador de evidencia.

## Comandos de agente

| Comando | Qué hace |
| --- | --- |
| `/baseline` | Verifica y congela la fecha de toma de posesión y los KPIs en T0. |
| `/scan` | Verifica endpoints y recoge documentos nuevos en `corpus/`. |
| `/verify` | Verifica candidatos de forma adversarial. |
| `/brief` | Genera un resumen en español desde hechos verificados. |
| `/audit` | Ejecuta validación y lista carencias. |
| `/build` | Valida, genera datos y compila el sitio. |

## Flujo de datos

`collector → extractor → verifier → commitment-tracker → editor → validate → build`

Creado en [T3 Code](https://t3.codes).
