#!/usr/bin/env python3
"""Almacenamiento content-addressed de documentos oficiales (aw3.5).

Lee referencias de corpus/_discovery/, descarga cada documento y escribe:
  corpus/objects/<sha256>/raw          bytes originales, inmutables
  corpus/objects/<sha256>/text         texto canónico extraído (si aplica)
  corpus/objects/<sha256>/<sha256>.meta.yaml
  corpus/manifests/<source>-<run>.json
  corpus/coverage/<source>.json

Nunca modifica un objeto existente. Una ejecución parcial se distingue de una
ventana completa; "sin documentos" no se registra como "sin novedades".
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Faltan dependencias: python3 -m pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent.parent
DISCOVERY = ROOT / "corpus" / "_discovery"
OBJECTS = ROOT / "corpus" / "objects"
MANIFESTS = ROOT / "corpus" / "manifests"
COVERAGE = ROOT / "corpus" / "coverage"
MAX_BYTES = 20 * 1024 * 1024
PARSER_VERSION = "html_text:v1"


class TextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs) -> None:
        if tag in ("script", "style"):
            self.skip += 1

    def handle_endtag(self, tag) -> None:
        if tag in ("script", "style") and self.skip:
            self.skip -= 1

    def handle_data(self, data) -> None:
        if not self.skip:
            self.parts.append(data)


def canonical_text(body: bytes, content_type: str) -> tuple[str | None, str]:
    if "html" in content_type or body.lstrip()[:1] == b"<":
        parser = TextParser()
        parser.feed(body.decode("utf-8", errors="replace"))
        return "\n".join(p.strip() for p in parser.parts if p.strip()), PARSER_VERSION
    if "json" in content_type:
        return body.decode("utf-8", errors="replace"), "raw_json:v1"
    if "pdf" in content_type:
        return None, "pdf_sin_extraccion:v1"
    return body.decode("utf-8", errors="replace"), "raw_text:v1"


def load_refs(day: str | None) -> list[dict]:
    if not DISCOVERY.exists():
        return []
    refs = []
    for path in sorted(DISCOVERY.glob("*.jsonl")):
        if day and path.stem != day:
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(item, dict) and item.get("url"):
                item["_discovery_day"] = path.stem
                refs.append(item)
    return refs


def load_source(source_id: str) -> dict:
    data = yaml.safe_load((ROOT / "config" / "sources.yaml").read_text(encoding="utf-8")) or {}
    for src in data.get("sources") or []:
        if src.get("id") == source_id:
            return src
    return {}


def update_coverage(source_id: str, day: str, status: str, errors: int) -> None:
    COVERAGE.mkdir(parents=True, exist_ok=True)
    path = COVERAGE / f"{source_id}.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    data[day] = {
        "status": status,
        "errors": errors,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", help="YYYY-MM-DD; por defecto todas las referencias")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    refs = load_refs(args.day)
    if not refs:
        print("No hay referencias de descubrimiento")
        return 1

    run_id = uuid.uuid4().hex[:12]
    MANIFESTS.mkdir(parents=True, exist_ok=True)
    stats: dict[str, dict] = {}
    total_new = total_dup = total_failed = 0

    for ref in refs:
        source_id = ref.get("source_id", "desconocida")
        st = stats.setdefault(source_id, {"discovered": 0, "downloaded": 0,
                                         "duplicates": 0, "failed": 0, "hashes": []})
        st["discovered"] += 1
        source = load_source(source_id)
        req = urllib.request.Request(ref["url"], headers={"User-Agent": "espana2030-agent/0.1"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read(MAX_BYTES + 1)
                content_type = resp.headers.get("Content-Type", "application/octet-stream")
                final_url = resp.geturl()
            if len(body) > MAX_BYTES:
                raise ValueError("documento demasiado grande")
        except Exception as exc:
            st["failed"] += 1
            total_failed += 1
            print(f"{source_id}: error {str(exc)[:100]}", file=sys.stderr)
            continue

        sha = hashlib.sha256(body).hexdigest()
        obj_dir = OBJECTS / sha
        if obj_dir.exists() and (obj_dir / "raw").is_file():
            st["duplicates"] += 1
            total_dup += 1
            continue
        if args.dry_run:
            st["downloaded"] += 1
            total_new += 1
            continue

        obj_dir.mkdir(parents=True, exist_ok=False)
        (obj_dir / "raw").write_bytes(body)
        text, parser_version = canonical_text(body, content_type)
        text_sha = None
        if text is not None:
            (obj_dir / "text").write_text(text, encoding="utf-8")
            text_sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        meta = {
            "schema_version": 1,
            "id": f"{source_id}-{sha[:12]}",
            "url": ref["url"],
            "final_url": final_url,
            "host": urllib.parse.urlparse(ref["url"]).netloc,
            "title": ref.get("titulo", ""),
            "publisher": source.get("name", source_id),
            "tier": "primary",
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "sha256": sha,
            "content_file": "text" if text is not None else "raw",
            "raw_file": "raw",
            "content_type": content_type,
            "source_id": source_id,
            "parser_version": parser_version,
            "text_sha256": text_sha,
            "official_id": ref.get("official_id"),
            "ref_id": ref.get("ref_id"),
            "run_id": run_id,
        }
        (obj_dir / f"{sha}.meta.yaml").write_text(
            yaml.safe_dump(meta, allow_unicode=True, sort_keys=False), encoding="utf-8"
        )
        st["downloaded"] += 1
        st["hashes"].append(sha)
        total_new += 1

    for source_id, st in stats.items():
        day = args.day or datetime.now(timezone.utc).date().isoformat()
        status = "complete" if st["failed"] == 0 else "partial" if st["downloaded"] else "failed"
        if args.dry_run:
            status = "not_attempted"
        update_coverage(source_id, day, status, st["failed"])
        manifest = {"schema_version": 1, "source_id": source_id, "run_id": run_id,
                    "day": day, **st, "coverage_status": status}
        (MANIFESTS / f"{source_id}-{run_id}.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    print(f"run {run_id}: {total_new} nuevos, {total_dup} duplicados, {total_failed} fallidos")
    return 2 if total_failed and not total_new else (1 if total_failed else 0)


if __name__ == "__main__":
    raise SystemExit(main())
