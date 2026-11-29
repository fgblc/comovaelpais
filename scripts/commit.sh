#!/usr/bin/env bash
# Commit atómico con trailers verificados. Política: docs/git-policy.md
# Uso: SOURCE_URL=... SOURCE_SHA256=... RUN_ID=... AGENT=... \
#      scripts/commit.sh <tipo> <resumen> <bead-id> <path> [path...]
set -euo pipefail

tipo="${1:?falta el tipo}"
resumen="${2:?falta el resumen}"
bead="${3:?falta Bead-Id}"
shift 3

[ "$#" -ge 1 ] || { echo "commit.sh: se requiere al menos un path" >&2; exit 1; }
[[ "$bead" =~ ^espana2030-[a-z0-9]+(\.[a-z0-9]+)*$ ]] || { echo "commit.sh: Bead-Id inválido" >&2; exit 1; }

rama="$(git branch --show-current)"
[ "$rama" != "main" ] || { echo "commit.sh: prohibido commitear en main" >&2; exit 1; }

# Solo se permite preparar exactamente los paths declarados.
staged="$(git diff --cached --name-only)"
if [ -n "$staged" ]; then
  echo "commit.sh: hay archivos ya preparados; limpiar el índice antes de continuar" >&2
  exit 1
fi

needs_source=0
for p in "$@"; do
  case "$p" in
    corpus/*|ledger/*|reports/*) needs_source=1 ;;
  esac
  [ -e "$p" ] || { echo "commit.sh: no existe $p" >&2; exit 1; }
done

if [ "$needs_source" -eq 1 ]; then
  [ -n "${SOURCE_URL:-}" ] || { echo "commit.sh: falta SOURCE_URL" >&2; exit 1; }
  [ -n "${SOURCE_SHA256:-}" ] || { echo "commit.sh: falta SOURCE_SHA256" >&2; exit 1; }
  [[ "${SOURCE_SHA256}" =~ ^[a-f0-9]{64}$ ]] || { echo "commit.sh: SOURCE_SHA256 inválido" >&2; exit 1; }
fi

msg="$(mktemp)"
{
  printf '%s: %s\n\n' "$tipo" "$resumen"
  printf 'Bead-Id: %s\n' "$bead"
  [ -n "${SOURCE_URL:-}" ] && printf 'Source-URL: %s\n' "$SOURCE_URL"
  [ -n "${SOURCE_SHA256:-}" ] && printf 'Source-Sha256: %s\n' "$SOURCE_SHA256"
  [ -n "${RUN_ID:-}" ] && printf 'Run-Id: %s\n' "$RUN_ID"
  [ -n "${AGENT:-}" ] && printf 'Agent: %s\n' "$AGENT"
} > "$msg"

git add -- "$@"
trap 'rm -f "$msg"' EXIT
git commit -F "$msg"
