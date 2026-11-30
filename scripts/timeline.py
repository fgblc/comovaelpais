#!/usr/bin/env python3
"""Genera el DTO de la portada cronológica desde el índice (nunca desde claims.json).

Solo incluye:
- anclas de investidura y toma de posesión verificadas (config/government.yaml);
- registros kind=event, status=verified, no superados, con date_of_fact completa;
- la fecha de votación solo si existe un decreto de convocatoria verificado.

Prohibido: derivar fechas de published_at/fetched_at/created_at, calcular
días transcurridos o restantes, y tratar una previsión como fecha electoral.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Faltan dependencias: python3 -m pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "src" / "data" / "timeline.json"


def load(path):
    if not path.is_file():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def main() -> int:
    entries = []
    government = load(ROOT / "config" / "government.yaml").get("government") or {}
    for key, titulo in (("investidura", "Investidura"), ("toma_de_posesion", "Toma de posesión")):
        anchor = government.get(key) or {}
        if anchor.get("date") and anchor.get("source") and anchor.get("highlight"):
            entries.append({
                "fecha": str(anchor["date"]),
                "titulo": titulo,
                "tipo": "ancla",
                "estado": "verificada",
                "source": anchor["source"],
                "highlight": anchor["highlight"],
            })

    ledger = ROOT / "ledger"
    if ledger.exists():
        for path in sorted(ledger.rglob("*.yaml")):
            d = load(path)
            if (d.get("kind") != "event" or d.get("status") != "verified"
                    or d.get("supersedes") or not d.get("date_of_fact")):
                continue
            entries.append({
                "fecha": str(d["date_of_fact"]),
                "titulo": d.get("claim") or d.get("id"),
                "tipo": "actuacion",
                "estado": "verificada",
                "source": d.get("source"),
                "highlight": d.get("highlight"),
                "caveats": d.get("caveats"),
                "id": d.get("id"),
            })

    entries.sort(key=lambda e: (e["fecha"], e["titulo"], e.get("id", "")))

    # Elecciones: solo un Real Decreto de convocatoria verificado y registrado.
    convocatoria = load(ROOT / "config" / "elections.yaml").get("convocatoria") or {}
    votacion = None
    if convocatoria.get("fecha") and convocatoria.get("source") and convocatoria.get("highlight"):
        votacion = {
            "fecha": str(convocatoria["fecha"]),
            "titulo": "Votación convocada",
            "tipo": "convocatoria",
            "estado": "verificada",
            "source": convocatoria["source"],
            "highlight": convocatoria["highlight"],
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
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(dto, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Cronología: {len(entries)} entrada(s), corte {dto['corte']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
