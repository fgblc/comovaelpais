#!/usr/bin/env python3
"""Genera los JSON que consume el sitio a partir de ledger/. Nunca editar la salida a mano.

Frontera de publicación: solo registros `verified`. Además incrusta la instantánea
guardada para que el sitio pueda mostrar la cita resaltada sobre el texto capturado.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Faltan dependencias: python3 -m pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "ledger"
OUT = ROOT / "site" / "src" / "data"

KINDS = ["baseline", "commitments", "indicators", "observations", "events", "updates", "claims"]


def read_snapshot(source: dict) -> dict | None:
    ref = source.get("snapshot") if isinstance(source, dict) else None
    if not isinstance(ref, str) or not ref.startswith("corpus/"):
        return None
    meta_path = ROOT / ref
    if not meta_path.is_file():
        return None
    try:
        meta = yaml.safe_load(meta_path.read_text(encoding="utf-8")) or {}
    except Exception:
        return None
    content = Path(str(meta.get("content_file", "")))
    text_path = meta_path.parent / content
    if not text_path.is_file():
        return None
    return {
        "texto": text_path.read_text(encoding="utf-8", errors="replace"),
        "url": meta.get("url"),
        "publicador": meta.get("publisher"),
        "nivel": meta.get("tier"),
        "consultado": meta.get("fetched_at"),
        "sha256": meta.get("sha256"),
        "instantanea": ref,
    }


def git_commit_for(path: Path) -> str:
    try:
        r = subprocess.run(["git", "log", "-1", "--format=%H", "--", str(path.relative_to(ROOT))],
                           cwd=ROOT, capture_output=True, text=True)
        return r.stdout.strip()
    except Exception:
        return ""


def attach_provenance(record: dict, path: Path) -> dict:
    data = Path(record.get("_file", ""))
    raw = (ROOT / data).read_bytes() if data.is_file() else b""
    meta = (record.get("_snapshot") or {})
    record["_audit"] = {
        "registro": str(path.relative_to(ROOT)),
        "registro_sha256": hashlib.sha256(raw).hexdigest() if raw else "No registrado",
        "instantanea_sha256": meta.get("sha256") or "No registrado",
        "texto_sha256": "No registrado",
        "parser_version": "No registrado",
        "commit_artefacto": git_commit_for(path),
        "commit_publicacion": git_commit_for(ROOT / "site/src/data"),
        "supersedes": record.get("supersedes"),
        "sucedido_por": record.get("_superseded_by"),
        "agente": "No registrado",
        "bead": "No registrado",
        "run": "No registrado",
        "revisor": (record.get("verification") or {}).get("reviewer") or "No registrado",
        "verificado": (record.get("verification") or {}).get("checked_at") or "No registrado",
        "creado": record.get("created_at") or "No registrado",
    }
    # text_sha256 y parser_version viven en el meta.yaml de la instantánea.
    ref = (record.get("source") or {}).get("snapshot")
    if ref and (ROOT / ref).is_file():
        try:
            m = yaml.safe_load((ROOT / ref).read_text(encoding="utf-8")) or {}
            record["_audit"]["texto_sha256"] = m.get("text_sha256") or "No registrado"
            record["_audit"]["parser_version"] = m.get("parser_version") or "No registrado"
        except Exception:
            pass
    return record


def attach_snapshot(record: dict) -> dict:
    if record.get("_snapshot"):
        return record
    source = record.get("source")
    snap = read_snapshot(source) if isinstance(source, dict) else None
    if snap:
        highlight = record.get("highlight") or {}
        snap["cita"] = highlight.get("quote")
        snap["localizador"] = highlight.get("locator")
        snap["inicio"] = highlight.get("start_char")
        snap["fin"] = highlight.get("end_char")
        snap["rol"] = highlight.get("evidence_role")
        record["_snapshot"] = snap
    return record


def active_ids() -> set[str]:
    """IDs de registros verificados que tienen un sucesor también verificado."""
    superseded = set()
    if LEDGER.exists():
        for path in LEDGER.rglob("*.yaml"):
            try:
                d = yaml.safe_load(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if isinstance(d, dict) and d.get("supersedes") and d.get("status") == "verified":
                superseded.add(d["supersedes"])
    return superseded


SUPERSEDED = active_ids()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    summary: dict = {
        "generado_desde": "ledger/",
        "regla": "solo registros verified",
        "por_tipo": {},
        "por_estado": {},
        "total": 0,
    }

    for kind in KINDS:
        records = []
        folder = LEDGER / kind
        if folder.exists():
            for path in sorted(folder.rglob("*.yaml")):
                try:
                    data = yaml.safe_load(path.read_text(encoding="utf-8"))
                except Exception as exc:
                    print(f"ERROR: {path}: {exc}", file=sys.stderr)
                    return 1
                if not isinstance(data, dict):
                    continue
                status = str(data.get("status", "desconocido"))
                summary["por_estado"][status] = summary["por_estado"].get(status, 0) + 1
                if status != "verified" or data.get("id") in SUPERSEDED:
                    continue
                data["_file"] = str(path.relative_to(ROOT))
                records.append(attach_provenance(attach_snapshot(data), path))
        summary["por_tipo"][kind] = len(records)
        summary["total"] += len(records)
        (OUT / f"{kind}.json").write_text(
            json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    # Backlog mediático: metadatos separados, nunca se mezclan con el ledger.
    media_records = []
    media_dir = ROOT / "media"
    if media_dir.exists():
        for path in sorted(media_dir.glob("*.jsonl")):
            for line in path.read_text(encoding="utf-8").splitlines():
                try:
                    item = json.loads(line)
                except json.JSONDecodeError:
                    continue
                item["dia"] = path.stem
                media_records.append(item)
    (OUT / "media.json").write_text(
        json.dumps(media_records, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    summary["backlog_mediatico"] = len(media_records)

    explainer_path = ROOT / "config" / "explainer.yaml"
    if explainer_path.is_file():
        explainer = yaml.safe_load(explainer_path.read_text(encoding="utf-8")) or {}
        (OUT / "explainer.json").write_text(
            json.dumps(explainer, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    mission_path = ROOT / "config" / "mission.yaml"
    if mission_path.is_file():
        mission = yaml.safe_load(mission_path.read_text(encoding="utf-8")) or {}
        (OUT / "mission.json").write_text(
            json.dumps(mission, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    (OUT / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Generados {summary['total']} registros verificados y {len(media_records)} titulares de backlog en {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
