#!/usr/bin/env python3
"""Genera el DTO de la portada cronológica desde el índice SQLite (nunca desde claims.json).

Solo incluye:
- anclas de investidura y toma de posesión verificadas (config/government.yaml);
- registros kind=event, status=verified, no superados (superseded=0), con date_of_fact completa;
- la fecha de votación solo si existe un decreto de convocatoria verificado en config/elections.yaml.

Prohibido: derivar fechas de published_at/fetched_at/created_at, calcular
días transcurridos o restantes, y tratar una previsión como fecha electoral.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Faltan dependencias: python3 -m pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.index import index_freshness

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MAX_INLINE_TEXT = 24000


def load_yaml(path: Path) -> dict:
    if not path.is_file():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def resolve_text_file(root: Path, meta_path: Path, content_file: str) -> Path | None:
    p = meta_path.parent / Path(content_file)
    if p.is_file():
        return p
    ext = os.environ.get("CORPUS_OBJECTS_DIR")
    if ext:
        cand = Path(ext).resolve() / meta_path.parent.name / Path(content_file)
        if cand.is_file():
            return cand
    return None


def build_snapshot_payload(root: Path, source: dict | None, highlight: dict | None) -> dict | None:
    if not isinstance(source, dict):
        return None
    ref = source.get("snapshot")
    if not isinstance(ref, str) or not ref.startswith("corpus/"):
        return None
    meta_path = root / ref
    if not meta_path.is_file():
        return None
    meta = load_yaml(meta_path)
    text_path = resolve_text_file(root, meta_path, str(meta.get("content_file", "")))
    if text_path is None:
        return None
    text = text_path.read_text(encoding="utf-8", errors="replace")
    hl = highlight or {}
    quote = hl.get("quote") or ""
    start = hl.get("start_char")
    end = hl.get("end_char")
    clipped = False
    if len(text) > MAX_INLINE_TEXT and quote:
        idx = start if isinstance(start, int) and text[start:start + len(quote)] == quote else text.find(quote)
        if idx >= 0:
            win_start = max(0, idx - MAX_INLINE_TEXT // 2)
            win_end = min(len(text), idx + len(quote) + MAX_INLINE_TEXT // 2)
            text = text[win_start:win_end]
            start = idx - win_start
            end = start + len(quote)
            clipped = True
    return {
        "texto": text,
        "texto_recortado": clipped,
        "cita": quote,
        "localizador": hl.get("locator"),
        "inicio": start,
        "fin": end,
        "rol": hl.get("evidence_role"),
        "url": meta.get("url"),
        "publicador": meta.get("publisher"),
        "nivel": meta.get("tier"),
        "consultado": meta.get("fetched_at"),
        "sha256": meta.get("sha256"),
        "instantanea": ref,
    }


def generate_timeline(root: Path = ROOT) -> dict:
    ok, msg = index_freshness(root)
    if not ok:
        raise RuntimeError(f"Índice no válido para timeline.py ({msg})")

    entries = []
    government = load_yaml(root / "config" / "government.yaml").get("government") or {}
    for key, titulo in (("investidura", "Investidura"), ("toma_de_posesion", "Toma de posesión")):
        anchor = government.get(key) or {}
        fecha = str(anchor.get("date") or "")
        if DATE_RE.fullmatch(fecha) and anchor.get("source") and anchor.get("highlight"):
            entries.append({
                "fecha": fecha,
                "titulo": titulo,
                "tipo": "ancla",
                "estado": "verificada",
                "source": anchor["source"],
                "highlight": anchor["highlight"],
                "_snapshot": build_snapshot_payload(root, anchor["source"], anchor["highlight"]),
            })

    db_path = root / "var" / "index" / "espana2030.sqlite"
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    rows = con.execute(
        "SELECT kind, data FROM records WHERE kind IN ('event', 'vote') AND status='verified' AND superseded=0 ORDER BY id"
    ).fetchall()
    con.close()

    for kind, raw_json in rows:
        d = json.loads(raw_json)
        fecha = str(d.get("date_of_fact") or "")
        if not DATE_RE.fullmatch(fecha):
            continue
        entry = {
            "fecha": fecha,
            "titulo": d.get("claim") or d.get("id"),
            "tipo": "votacion_parlamentaria" if kind == "vote" else "actuacion",
            "estado": "verificada",
            "topic": d.get("topic") or [],
            "attribution": d.get("attribution") or {},
            "source": d.get("source"),
            "highlight": d.get("highlight"),
            "_snapshot": build_snapshot_payload(root, d.get("source"), d.get("highlight")),
            "caveats": d.get("caveats"),
            "id": d.get("id"),
        }
        if kind == "vote":
            entry["chamber"] = d.get("chamber")
            entry["expediente"] = d.get("expediente")
            entry["resultado"] = d.get("resultado")
            entry["totales"] = d.get("totales")
            entry["por_partido"] = d.get("por_partido") or []
            entry["related_commitments"] = d.get("related_commitments") or []
        entries.append(entry)

    entries.sort(key=lambda e: (e["fecha"], e["titulo"], e.get("id", "")), reverse=True)

    convocatoria = load_yaml(root / "config" / "elections.yaml").get("convocatoria") or {}
    votacion = None
    v_fecha = str(convocatoria.get("fecha") or "")
    if DATE_RE.fullmatch(v_fecha) and convocatoria.get("source") and convocatoria.get("highlight"):
        votacion = {
            "fecha": v_fecha,
            "titulo": "Votación convocada",
            "tipo": "convocatoria",
            "estado": "verificada",
            "source": convocatoria["source"],
            "highlight": convocatoria["highlight"],
            "_snapshot": build_snapshot_payload(root, convocatoria["source"], convocatoria["highlight"]),
        }

    dto = {
        "schema_version": 1,
        "corte": datetime.now(timezone.utc).isoformat(),
        "t0_verificada": any(e["tipo"] == "ancla" and e["titulo"] == "Toma de posesión" for e in entries),
        "entradas": entries,
        "votacion": votacion,
        "mensaje_t0": "T0 pendiente de verificación",
        "mensaje_votacion": "Todavía no hay una fecha de votación verificada en este archivo",
        "nota": "Una fecha de publicación no equivale necesariamente a la fecha del hecho. Una convocatoria futura no prueba que el acto se haya celebrado.",
    }
    out = root / "site" / "src" / "data" / "timeline.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(dto, ensure_ascii=False, indent=2), encoding="utf-8")
    return dto


def main() -> int:
    try:
        dto = generate_timeline(ROOT)
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"Cronología: {len(dto['entradas'])} entrada(s), corte {dto['corte']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
