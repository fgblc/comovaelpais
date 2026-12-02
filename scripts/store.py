#!/usr/bin/env python3
"""Almacenamiento content-addressed de documentos oficiales (aw3.5).

Modos de uso:
  1) Desde corpus/_discovery/:
       python3 scripts/store.py [--day YYYY-MM-DD] [--source <id>] [--dry-run]
  2) Descarga puntual de un documento oficial verificado:
       python3 scripts/store.py --source boe --url https://www.boe.es/diario_boe/txt.php?id=... [--title "..."]

Escribe artefactos inmutables:
  corpus/objects/<sha256>/<sha256>.meta.yaml
  corpus/objects/<sha256>/raw y text (o en $CORPUS_OBJECTS_DIR/<sha256>/ si se usa CAS externo)
  corpus/manifests/<source>-<run>.json

El estado mutable de cobertura se escribe en var/state/coverage/<source>.json (fuera del
almacenamiento inmutable corpus/). Nunca modifica un objeto existente.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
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
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.validate import host_matches, url_matches_allowlist

DISCOVERY = ROOT / "corpus" / "_discovery"
OBJECTS = ROOT / "corpus" / "objects"
MANIFESTS = ROOT / "corpus" / "manifests"
COVERAGE = ROOT / "var" / "state" / "coverage"
MAX_BYTES = 20 * 1024 * 1024
PARSER_VERSION = "html_text:v1"


class TextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.skip_stack: list[bool] = []

    def handle_starttag(self, tag, attrs) -> None:
        if tag == "style":
            self.skip_stack.append(True)
        elif tag == "script":
            attr_map = {k.lower(): (v or "").lower() for k, v in attrs}
            self.skip_stack.append(attr_map.get("type") != "application/json")

    def handle_endtag(self, tag) -> None:
        if tag in ("script", "style") and self.skip_stack:
            self.skip_stack.pop()

    def handle_data(self, data) -> None:
        if not any(self.skip_stack):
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


def load_refs(day: str | None, only_source: str | None = None) -> list[dict]:
    if not DISCOVERY.exists():
        return []
    refs = []
    seen_ref_ids: set[str] = set()
    for path in sorted(DISCOVERY.glob("*.jsonl")):
        if day and path.stem != day:
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(item, dict) or not item.get("url"):
                continue
            if only_source and item.get("source_id") != only_source:
                continue
            rid = item.get("ref_id")
            if rid and rid in seen_ref_ids:
                continue
            if rid:
                seen_ref_ids.add(rid)
            item["_discovery_day"] = path.stem
            refs.append(item)
    return refs


def load_source(source_id: str) -> dict:
    data = yaml.safe_load((ROOT / "config" / "sources.yaml").read_text(encoding="utf-8")) or {}
    for src in data.get("sources") or []:
        if src.get("id") == source_id:
            return src
    return {}


def url_allowed_for_source(url: str, source: dict) -> bool:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False
    official_hosts = source.get("official_hosts") or []
    if official_hosts and not any(host_matches(parsed.hostname, h) for h in official_hosts):
        return False
    patterns = (source.get("document") or {}).get("url_allowlist") or []
    if patterns and not url_matches_allowlist(url, patterns):
        return False
    return True


def update_coverage(source_id: str, day: str, status: str, errors: int, note: str = "") -> None:
    COVERAGE.mkdir(parents=True, exist_ok=True)
    path = COVERAGE / f"{source_id}.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    entry = {
        "status": status,
        "errors": errors,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if note:
        entry["note"] = note
    data[day] = entry
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def blob_dir_for(sha: str) -> Path:
    ext = os.environ.get("CORPUS_OBJECTS_DIR")
    if ext:
        return Path(ext).resolve() / sha
    return OBJECTS / sha


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", help="YYYY-MM-DD; por defecto todas las referencias")
    ap.add_argument("--source", help="limitar a un source_id oficial verificado")
    ap.add_argument("--url", help="descarga puntual de una URL oficial verificada (requiere --source)")
    ap.add_argument("--title", default="", help="título opcional para --url")
    ap.add_argument("--official-id", default="", help="identificador oficial opcional para --url")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.url:
        if not args.source:
            print("ERROR: --url requiere --source <source_id>", file=sys.stderr)
            return 2
        refs = [{
            "source_id": args.source,
            "url": args.url,
            "titulo": args.title,
            "official_id": args.official_id or urllib.parse.urlsplit(args.url).query or args.url.rsplit("/", 1)[-1],
            "ref_id": hashlib.sha256(f"{args.source}|{args.url}".encode()).hexdigest()[:20],
            "method": "manual_official",
        }]
    else:
        refs = load_refs(args.day, args.source)
        if not refs:
            print("No hay referencias de descubrimiento")
            return 1

    run_id = uuid.uuid4().hex[:12]
    MANIFESTS.mkdir(parents=True, exist_ok=True)
    stats: dict[str, dict] = {}
    total_new = total_dup = total_failed = 0

    for ref in refs:
        source_id = ref.get("source_id", "desconocida")
        st = stats.setdefault(source_id, {
            "discovered": 0, "downloaded": 0, "duplicates": 0, "failed": 0,
            "hashes": [], "methods": set(),
        })
        st["discovered"] += 1
        if ref.get("method"):
            st["methods"].add(ref["method"])
        source = load_source(source_id)
        if not source or not source.get("official") or source.get("status") != "verified":
            st["failed"] += 1
            total_failed += 1
            print(f"{source_id}: fuente no oficial o no verificada", file=sys.stderr)
            continue
        if not url_allowed_for_source(ref["url"], source):
            st["failed"] += 1
            total_failed += 1
            print(f"{source_id}: URL fuera de official_hosts/allowlist ({ref['url']})", file=sys.stderr)
            continue

        req = urllib.request.Request(ref["url"], headers={"User-Agent": "espana2030-agent/0.1"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read(MAX_BYTES + 1)
                content_type = resp.headers.get("Content-Type", "application/octet-stream")
                final_url = resp.geturl()
            if len(body) > MAX_BYTES:
                raise ValueError("documento demasiado grande")
            if not url_allowed_for_source(final_url, source):
                raise ValueError(f"redirección fuera de host oficial ({final_url})")
        except Exception as exc:
            st["failed"] += 1
            total_failed += 1
            print(f"{source_id}: error {str(exc)[:100]}", file=sys.stderr)
            continue

        sha = hashlib.sha256(body).hexdigest()
        meta_dir = OBJECTS / sha
        bdir = blob_dir_for(sha)
        if (meta_dir / f"{sha}.meta.yaml").is_file() and (bdir / "raw").is_file():
            st["duplicates"] += 1
            total_dup += 1
            continue
        if args.dry_run:
            st["downloaded"] += 1
            total_new += 1
            continue

        meta_dir.mkdir(parents=True, exist_ok=True)
        bdir.mkdir(parents=True, exist_ok=True)
        (bdir / "raw").write_bytes(body)
        text, parser_version = canonical_text(body, content_type)
        text_sha = None
        if text is not None:
            (bdir / "text").write_text(text, encoding="utf-8")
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
        (meta_dir / f"{sha}.meta.yaml").write_text(
            yaml.safe_dump(meta, allow_unicode=True, sort_keys=False), encoding="utf-8"
        )
        st["downloaded"] += 1
        st["hashes"].append(sha)
        total_new += 1

    for source_id, st in stats.items():
        methods = sorted(st.pop("methods"))
        day = args.day or datetime.now(timezone.utc).date().isoformat()
        source = load_source(source_id)
        disc_method = (source.get("discovery") or {}).get("method")
        note = ""
        if args.dry_run:
            status = "not_attempted"
        elif args.url:
            status = "partial" if st["failed"] == 0 else "failed"
            note = "descarga_puntual_no_ventana_completa"
        elif st["failed"] > 0:
            status = "partial" if (st["downloaded"] or st["duplicates"]) else "failed"
        elif disc_method == "rss" and (source.get("adapter") == "html" or source_id in ("boe", "bopv")):
            # Sección 8: un feed RSS no prueba cobertura completa de una ventana diaria de boletín.
            status = "partial"
            note = "rss_no_garantiza_ventana_completa"
        else:
            status = "complete"
        if not args.dry_run:
            update_coverage(source_id, day, status, st["failed"], note)
            manifest = {
                "schema_version": 1, "source_id": source_id, "run_id": run_id,
                "day": day, "methods": methods, **st, "coverage_status": status,
            }
            if note:
                manifest["coverage_note"] = note
            (MANIFESTS / f"{source_id}-{run_id}.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
            )

    print(f"run {run_id}: {total_new} nuevos, {total_dup} duplicados, {total_failed} fallidos")
    return 2 if total_failed and not total_new else (1 if total_failed else 0)


if __name__ == "__main__":
    raise SystemExit(main())
