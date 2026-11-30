#!/usr/bin/env python3
"""Backlog mediático: registra titulares a lo largo del tiempo. NUNCA produce evidencia.

Guarda únicamente metadatos (titular, publicador, enlace, fecha, hash) en
media/YYYY-MM-DD.jsonl. Las fuentes deben tener purpose: media_backlog y
evidence_eligible: false en config/sources.yaml. El validador prohíbe usarlas
como `source` de cualquier hecho en ledger/.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Faltan dependencias: python3 -m pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "config" / "sources.yaml"
OUT = ROOT / "media"


def source_endpoint(src: dict):
    discovery = src.get("discovery") or {}
    return discovery.get("endpoint") or src.get("endpoint")


def load_feeds() -> list[dict]:
    data = yaml.safe_load(SOURCES.read_text(encoding="utf-8")) or {}
    return [s for s in (data.get("sources") or [])
            if s.get("purpose") == "media_backlog"
            and s.get("evidence_eligible") is False
            and s.get("tier") == "secondary"
            and s.get("status") == "verified"
            and source_endpoint(s)]


def parse_feed(xml_bytes: bytes, feed_id: str) -> list[dict]:
    root = ET.fromstring(xml_bytes)
    items = []
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        guid = (item.findtext("guid") or link).strip()
        published = (item.findtext("pubDate") or "").strip()
        source_el = item.find("source")
        publisher = (source_el.text or "").strip() if source_el is not None else feed_id
        if not title or not link:
            continue
        item_id = hashlib.sha256(f"{guid}|{title}|{link}|{published}".encode()).hexdigest()[:16]
        items.append({
            "id": item_id,
            "feed_id": feed_id,
            "titular": title,
            "publicador": publisher,
            "enlace": link,
            "fecha": published,
            "tipo": "backlog_mediatico",
            "evidencia": False,
        })
    return items


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    feeds = load_feeds()
    if not feeds:
        print("No hay feeds de backlog verificados en config/sources.yaml")
        return 1

    run_id = uuid.uuid4().hex[:12]
    today = datetime.now(timezone.utc).date().isoformat()
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{today}.jsonl"
    seen = set()
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                seen.add(json.loads(line)["id"])
            except (json.JSONDecodeError, KeyError):
                continue

    total_new = 0
    for feed in feeds:
        req = urllib.request.Request(source_endpoint(feed), headers={"User-Agent": "espana2030-agent/0.1"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read(10 * 1024 * 1024)
        except Exception as exc:
            print(f"{feed['id']}: error {str(exc)[:120]}", file=sys.stderr)
            continue
        try:
            items = parse_feed(body, feed["id"])
        except ET.ParseError as exc:
            print(f"{feed['id']}: RSS inválido ({exc})", file=sys.stderr)
            continue
        new = [item for item in items if item["id"] not in seen]
        if not args.dry_run:
            with path.open("a", encoding="utf-8") as fh:
                for item in new:
                    item["run_id"] = run_id
                    fh.write(json.dumps(item, ensure_ascii=False) + "\n")
                    seen.add(item["id"])
        total_new += len(new)
        print(f"{feed['id']}: {len(items)} items, {len(new)} nuevos")
    dest = "(dry-run)" if args.dry_run else str(path.relative_to(ROOT))
    print(f"run {run_id}: {total_new} titular(es) nuevo(s) en {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
