<img src="assets/logo.png" width="420" alt="¿Cómo va el país?">

# ¿Cómo va el país? (`espana2030`)

Seguimiento **basado en evidencia** de la acción del Gobierno de España y de la UE: compromisos, indicadores económicos, anuncios oficiales, inversiones y proyectos. Con un backlog mediático separado que **nunca** se usa como prueba.

**Regla rectora:** ninguna afirmación sin `source` + `highlight` (cita literal resaltada) + instantánea guardada. Ver [AGENTS.md](AGENTS.md).

**No-GO para automatizar** hasta completar el contrato [architecture-v1.md](docs/architecture-v1.md) y su checklist. Segunda revisión de Kimi K3.1 Pro: [docs/review-kimi-design-2026-11-29.md](docs/review-kimi-design-2026-11-29.md).

## Estado actual

El repositorio es una **base andamiaje**; todavía no hay hechos verificados:

- El ancla T0 (toma de posesión) está sin verificar en `config/government.yaml`.
- Ninguna fuente oficial de `config/sources.yaml` está verificada todavía; solo una fuente de backlog mediático.
- El sitio muestra estados vacíos, no datos inventados.
- **Ningún bead está cerrado**. La revisión independiente de Kimi K3.1 Pro encontró bloqueantes; sus correcciones están aplicadas (ver [docs/review-kimi-2026-11-29.md](docs/review-kimi-2026-11-29.md)), pero hace falta el recorrido vertical antes de cerrar nada.

## Estructura

```
config/     universo de fuentes, indicadores, taxonomía y ancla T0
schema/     esquemas: source, highlight y snapshot obligatorios
corpus/     instantáneas inmutables de fuentes oficiales (contenido + hash + fecha)
ledger/     fuente de verdad: baseline, compromisos, indicadores, eventos, actualizaciones
media/      backlog mediático: solo titulares y metadatos, nunca evidencia
site/       Astro estático generado desde ledger/ y media/
scripts/    collect.py, media_backlog.py, validate.py, build-data.py, commit.sh
.opencode/  agentes, skills y comandos
docs/       política de git, universo de fuentes y acceso web
reports/    resúmenes en español generados
.beads/     grafo de trabajo (bd), exportado a issues.jsonl
```

Detalle del universo de fuentes en [docs/source-universe.md](docs/source-universe.md) y de acceso web en [docs/web-access.md](docs/web-access.md).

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
python3 -m unittest discover -s tests -v        # pruebas de evasión y del descubridor
python3 scripts/discover_official.py --dry-run  # referencias de fuentes oficiales
python3 scripts/store.py --dry-run              # almacenamiento content-addressed
python3 scripts/index.py                        # índice SQLite derivado
python3 scripts/query.py estado                 # consulta solo lectura
```

Solo los registros `verified` se exportan al sitio; el sitio vuelve a filtrar y CI comprueba los JSON públicos. El validador recalcula hashes, vincula fuente↔instantánea↔registro, exige `evidence_role`, `entailment` y verificación independiente, rechaza corroboraciones inventadas y **prohíbe usar fuentes con `evidence_eligible: false`** (backlog mediático) como evidencia.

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
| `/close` | Cierra un bead solo tras PR fusionado y revisión. |

## Flujo de datos

`collector → extractor → verifier → commitment-tracker → editor → validate → build`

Creado en [T3 Code](https://t3.codes).
