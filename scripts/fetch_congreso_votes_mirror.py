#!/usr/bin/env python3
"""Archiva el espejo público verificable (licencia MIT) de las votaciones nominales
del Pleno del Congreso de los Diputados (XV Legislatura) procedente de
MarcoAnarmo/CongresoAbierto (que reempaqueta los ficheros oficiales de
congreso.es/webpublica/opendata/votaciones/ con sus URLs oficiales).

Se almacena separado en mirrors/congreso/ para preservar la pureza
primaria estricta de ledger/ y corpus/objects/.
"""
from __future__ import annotations

import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
MIRROR_DIR = ROOT / "mirrors" / "congreso"
MANIFEST_PATH = ROOT / "config" / "congreso_votes_mirror.yaml"

MIRROR_URL = (
    "https://raw.githubusercontent.com/MarcoAnarmo/CongresoAbierto/main/data/congreso/votaciones-pleno.json"
)
MIRROR_REPO_URL = "https://github.com/MarcoAnarmo/CongresoAbierto"

NOW = datetime.now(timezone.utc)
NOW_ISO = NOW.strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> None:
    req = urllib.request.Request(
        MIRROR_URL,
        headers={"User-Agent": "comovaelpais/1.0", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = resp.read()

    data = json.loads(body.decode("utf-8"))
    vots = data.get("votaciones") or []
    if len(vots) < 100:
        raise RuntimeError(f"Respuesta inesperadamente corta: {len(vots)} votaciones")

    dates = sorted(v.get("fecha", "") for v in vots if v.get("fecha"))
    sha = hashlib.sha256(body).hexdigest()
    obj_dir = MIRROR_DIR / sha
    raw_path = obj_dir / "votaciones-pleno.json"
    meta_path = obj_dir / f"{sha}.meta.yaml"

    if not meta_path.exists():
        obj_dir.mkdir(parents=True, exist_ok=True)
        raw_path.write_bytes(body)
        meta = {
            "schema_version": 1,
            "kind": "official_mirror",
            "origin_publisher": "Congreso de los Diputados · Datos Abiertos",
            "origin_base_url": "https://www.congreso.es/es/opendata/votaciones",
            "mirror_name": "CongresoAbierto (MarcoAnarmo/CongresoAbierto)",
            "mirror_repo": MIRROR_REPO_URL,
            "mirror_url": MIRROR_URL,
            "mirror_license": "MIT",
            "legislature": data.get("meta", {}).get("legislatura", "XV"),
            "generated_at": data.get("meta", {}).get("generado", ""),
            "fetched_at": NOW_ISO,
            "sha256": sha,
            "bytes": len(body),
            "votes_count": len(vots),
            "date_min": dates[0] if dates else "",
            "date_max": dates[-1] if dates else "",
            "caveats": (
                "Espejo público verificable (licencia MIT) de los ficheros JSON/XML oficiales de "
                "congreso.es/webpublica/opendata/votaciones/, utilizado porque congreso.es bloquea "
                "descargas automatizadas tras WAF Akamai. Cada votación conserva su URL oficial en congreso.es."
            ),
        }
        meta_path.write_text(yaml.safe_dump(meta, allow_unicode=True, sort_keys=False), encoding="utf-8")

    manifest = {
        "schema_version": 1,
        "active": {
            "legislature": data.get("meta", {}).get("legislatura", "XV"),
            "sha256": sha,
            "file": f"mirrors/congreso/{sha}/votaciones-pleno.json",
            "meta": f"mirrors/congreso/{sha}/{sha}.meta.yaml",
            "mirror_name": "CongresoAbierto",
            "mirror_repo": MIRROR_REPO_URL,
            "mirror_url": MIRROR_URL,
            "mirror_license": "MIT",
            "generated_at": data.get("meta", {}).get("generado", ""),
            "fetched_at": NOW_ISO,
            "votes_count": len(vots),
            "date_min": dates[0] if dates else "",
            "date_max": dates[-1] if dates else "",
        },
    }
    MANIFEST_PATH.write_text(yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"OK archived {len(vots)} XV-Legislature votes ({dates[0]}..{dates[-1]}) sha={sha[:12]}")


if __name__ == "__main__":
    main()
