#!/usr/bin/env python3
"""Genera los JSON públicos que consume el sitio exclusivamente desde el índice SQLite.

Frontera de publicación:
- Requiere un índice SQLite fresco (`python3 scripts/index.py`); falla si está desactualizado.
- Solo exporta registros `verified` y no superados (`superseded = 0`).
- Incrusta el texto canónico (acotado alrededor de la cita si supera 24 KB) para mostrar
  el resaltado exacto sin inflar los JSON públicos.
- Regenera también `timeline.json` en el mismo árbol.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Faltan dependencias: python3 -m pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.index import index_freshness
from scripts.timeline import build_snapshot_payload, generate_timeline

OUT = ROOT / "site" / "src" / "data"

KIND_TO_FILE = {
    "baseline": "baseline",
    "commitment": "commitments",
    "indicator": "indicators",
    "observation": "observations",
    "event": "events",
    "vote": "votes",
    "update": "updates",
    "claim": "claims",
}


def git_info_for(root: Path, rel_path: str) -> dict[str, str]:
    info = {"commit": "", "agente": "No registrado", "bead": "No registrado", "run": "No registrado"}
    try:
        r = subprocess.run(
            ["git", "log", "-1", "--format=%H%n%B", "--", rel_path],
            cwd=root, capture_output=True, text=True, check=False,
        )
        lines = r.stdout.splitlines()
        if not lines:
            return info
        info["commit"] = lines[0].strip()
        for line in lines[1:]:
            if line.startswith("Agent:"):
                val = line.split(":", 1)[1].strip()
                if val:
                    info["agente"] = val
            elif line.startswith("Bead-Id:"):
                val = line.split(":", 1)[1].strip()
                if val:
                    info["bead"] = val
            elif line.startswith("Run-Id:"):
                val = line.split(":", 1)[1].strip()
                if val:
                    info["run"] = val
    except Exception:
        pass
    return info


def head_commit(root: Path) -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=False)
        return r.stdout.strip()
    except Exception:
        return ""


def attach_provenance(root: Path, record: dict, rel_file: str, pub_commit: str) -> dict:
    full_path = root / rel_file
    raw = full_path.read_bytes() if full_path.is_file() else b""
    meta = record.get("_snapshot") or {}
    ginfo = git_info_for(root, rel_file)

    texto_sha = "No registrado"
    parser_ver = "No registrado"
    ref = (record.get("source") or {}).get("snapshot")
    if ref and (root / ref).is_file():
        try:
            m = yaml.safe_load((root / ref).read_text(encoding="utf-8")) or {}
            texto_sha = m.get("text_sha256") or "No registrado"
            parser_ver = m.get("parser_version") or "No registrado"
        except Exception:
            pass

    record["_audit"] = {
        "registro": rel_file,
        "registro_sha256": hashlib.sha256(raw).hexdigest() if raw else "No registrado",
        "instantanea_sha256": meta.get("sha256") or "No registrado",
        "texto_sha256": texto_sha,
        "parser_version": parser_ver,
        "commit_artefacto": ginfo["commit"] or "No registrado",
        "commit_publicacion": pub_commit or ginfo["commit"] or "No registrado",
        "supersedes": record.get("supersedes"),
        "sucedido_por": record.get("_superseded_by"),
        "agente": ginfo["agente"],
        "bead": ginfo["bead"],
        "run": ginfo["run"],
        "revisor": (record.get("verification") or {}).get("reviewer") or "No registrado",
        "verificado": (record.get("verification") or {}).get("checked_at") or "No registrado",
        "creado": record.get("created_at") or "No registrado",
    }
    return record


def build_all(root: Path = ROOT) -> dict:
    ok, msg = index_freshness(root)
    if not ok:
        raise RuntimeError(f"El build no puede continuar porque el índice no está actualizado ({msg})")

    out_dir = root / "site" / "src" / "data"
    out_dir.mkdir(parents=True, exist_ok=True)
    db_path = root / "var" / "index" / "espana2030.sqlite"
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row

    pub_commit = head_commit(root)

    summary: dict = {
        "generado_desde": "var/index/espana2030.sqlite",
        "regla": "solo registros verified y no superados",
        "por_tipo": {fname: 0 for fname in KIND_TO_FILE.values()},
        "por_estado": {},
        "total": 0,
    }

    for row in con.execute("SELECT status, COUNT(*) AS n FROM records GROUP BY status"):
        summary["por_estado"][str(row["status"] or "desconocido")] = int(row["n"])

    buckets: dict[str, list[dict]] = {fname: [] for fname in KIND_TO_FILE.values()}
    for row in con.execute(
        "SELECT id, kind, data, file FROM records WHERE status='verified' AND superseded=0 ORDER BY id"
    ):
        fname = KIND_TO_FILE.get(row["kind"])
        if not fname:
            continue
        data = json.loads(row["data"])
        rel_file = row["file"] or ""
        data["_file"] = rel_file
        snap = build_snapshot_payload(root, data.get("source"), data.get("highlight"))
        if snap:
            data["_snapshot"] = snap
        attach_provenance(root, data, rel_file, pub_commit)
        buckets[fname].append(data)

    for fname, records in buckets.items():
        summary["por_tipo"][fname] = len(records)
        summary["total"] += len(records)
        (out_dir / f"{fname}.json").write_text(
            json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    # Backlog mediático desde SQLite (estrictamente separado, evidencia: false).
    media_records = []
    for row in con.execute("""
        SELECT m.id, m.feed_id, m.titular, m.publicador, m.url AS enlace,
               m.last_seen AS fecha, s.dia, s.run_id
        FROM media_sightings s
        JOIN media_items m ON m.id = s.item_id
        ORDER BY s.dia DESC, m.id
    """):
        media_records.append({
            "id": row["id"],
            "feed_id": row["feed_id"],
            "titular": row["titular"],
            "publicador": row["publicador"],
            "enlace": row["enlace"],
            "fecha": row["fecha"],
            "tipo": "backlog_mediatico",
            "evidencia": False,
            "run_id": row["run_id"],
            "dia": row["dia"],
        })
    actors_map = {
        row["id"]: row["name"]
        for row in con.execute("SELECT id, name FROM actors ORDER BY id")
        if row["id"] and row["name"]
    }
    con.close()

    (out_dir / "actors.json").write_text(
        json.dumps(actors_map, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    actors_yaml = yaml.safe_load((root / "config" / "actors.yaml").read_text(encoding="utf-8")) or {}
    parties = [
        {
            "id": a["id"],
            "name": a["name"],
            "short": a.get("short") or a["name"],
            "territory_id": a.get("territory_id") or "ES",
        }
        for a in (actors_yaml.get("actors") or [])
        if isinstance(a, dict) and a.get("type") == "political_party" and a.get("id")
    ]
    (out_dir / "parties.json").write_text(
        json.dumps(parties, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out_dir / "media.json").write_text(
        json.dumps(media_records, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    summary["backlog_mediatico"] = len(media_records)

    explainer_path = root / "config" / "explainer.yaml"
    if explainer_path.is_file():
        explainer = yaml.safe_load(explainer_path.read_text(encoding="utf-8")) or {}
        (out_dir / "explainer.json").write_text(
            json.dumps(explainer, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    mission_path = root / "config" / "mission.yaml"
    if mission_path.is_file():
        mission = yaml.safe_load(mission_path.read_text(encoding="utf-8")) or {}
        (out_dir / "mission.json").write_text(
            json.dumps(mission, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    proofs_manifest = root / "site" / "public" / "proofs" / "manifest.json"
    if proofs_manifest.is_file():
        (out_dir / "proofs.json").write_text(proofs_manifest.read_text(encoding="utf-8"), encoding="utf-8")

    generate_timeline(root)

    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return summary


def main() -> int:
    try:
        summary = build_all(ROOT)
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(
        f"Generados {summary['total']} registros verificados y {summary['backlog_mediatico']} titulares de backlog en {OUT.relative_to(ROOT)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
