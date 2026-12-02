# Política de git y trazabilidad

El historial de git es parte del producto: permite responder *qué se supo, cuándo y con qué fuente*.

## Ramas

| Rama | Uso |
| --- | --- |
| `main` | Verdad publicada. Protegida. Solo PRs que pasan validación y build. |
| `data/auto` | Rama de larga duración donde los agentes comiten recolección y ledger. |
| `agent/<bead-id>` | Trabajo enumerado por un bead. Opcional para cambios grandes. |
| `fix/<bead-id>` | Corrección que no reescribe historia: crea archivos nuevos con `supersedes`. |

Regla: **nadie empuja a `main` directamente**, ni siquiera los agentes programados.

## Commits

Un artefacto = un commit. Nunca mezclar recolección de varias fuentes ni varios hechos en un mismo commit.

```
<tipo>(<alcance>): <resumen en español>

<cuerpo opcional: qué cambió y por qué>

Bead-Id: espana2030-xxxx
Source-URL: https://...
Source-Sha256: <64 hex>
Run-Id: <id de ejecución>
Agent: collector-oficial-es
```

Tipos: `corpus`, `claim`, `verify`, `commitment`, `indicator`, `site`, `config`, `chore`.

Los trailers `Source-URL` y `Source-Sha256` son obligatorios para commits que toquen `corpus/`, `ledger/` o `reports/`. `Run-Id` es obligatorio para cambios de agentes.

`scripts/commit.sh` **impide** commitear en `main`, exige al menos un path declarado, rechaza archivos ya preparados, exige `SOURCE_URL` y `SOURCE_SHA256` válidos cuando se tocan `corpus/`, `ledger/` o `reports/`, y valida el formato del `Bead-Id`:

```sh
SOURCE_URL=https://... SOURCE_SHA256=<64 hex> RUN_ID=<id> AGENT=collector-oficial-es \
  scripts/commit.sh claim "añadir compromiso" espana2030-7h8.1 ledger/commitments/x.yaml
```

Los parámetros son: `tipo`, `resumen`, `Bead-Id` y luego los paths exactos. Los trailers se toman de las variables de entorno; no se aceptan como argumentos posicionales.

## PRs

Todo PR a `main` debe:

1. Pasar `python3 scripts/validate.py` (esquemas + citas literales + hashes recalculados + evidencia anidada).
2. Pasar `python3 scripts/build-data.py` y `npm --prefix site run build`.
3. Que los JSON públicos contengan **solo** registros `verified`.
4. No modificar `corpus/` ni hechos `verified` existentes (CI compara contra `main`).
5. Llevar `Bead-Id` en cada commit.
6. Referenciar el bead; **cerrarlo solo después de merge y revisión independiente** con `/close`.

Plantilla: `.github/pull_request_template.md`. CI: `.github/workflows/validate.yml`.

## Inmutabilidad y correcciones

- `corpus/**` se escribe una vez. Nunca se edita una instantánea.
- Un hecho `verified` no se modifica: si cambia, se crea un archivo nuevo que declara `supersedes: <id-anterior>`.
- Los datos revisados por el publicador (INE, Eurostat, etc.) se registran como **nueva observación**; la congelación T0 nunca se reescribe.

## Tags

- `t0-<YYYY-MM-DD>` — ancla temporal congelada (una sola vez).
- `daily/<YYYY-MM-DD>` — cierre diario del ledger tras validación.
- `vX.Y.Z` — versión del sitio.

## Identidad de automatización

El repositorio usa localmente la identidad `espana2030-agent <agent@espana2030.local>` para los commits automáticos. Es configuración local (no versionada); cámbiala si otra identidad es preferida:

```sh
git config user.name "..."
git config user.email "..."
```

## Beads

- `bd prime` al iniciar una sesión; `bd ready` para elegir trabajo; `bd update <id> --claim`; `bd close <id> "..."`.
- El grafo se exporta a `.beads/issues.jsonl` (`export.auto: true`) y ese archivo se comitea, de modo que el historial de trabajo también queda versionado.
- La base Dolt en `.beads/embeddeddolt/` es local y está ignorada por git. Para sincronizar entre máquinas: `bd dolt push` / `bd dolt pull`.