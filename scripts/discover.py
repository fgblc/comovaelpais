#!/usr/bin/env python3
"""Descubrimiento de noticias vía RSS. Produce PISTAS, nunca hechos.

Guarda solo metadatos (titular, publicador, enlace, fecha, hash). No descarga ni
republica el texto del artículo: el contenido probatorio debe venir de fuente primaria.
Los términos de Google News limitan el feed a lectores personales: úsalo para detectar
qué buscar, no como fuente citada en el sitio público.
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
OUT = ROOT / "corpus" / "_feeds"


def load_feeds() -> list[dict]:
    data = yaml.safe_load(SOURCES.read_text(encoding="utf-8")) or {}
    return [s for s in (data.get("sources") or [])
            if s.get("adapter") == "rss" and s.get("tier") == "secondary"
            and s.get("status") == "verified" and s.get("endpoint")]


def parse_feed(xml_bytes: bytes, feed_id: str) -> list[dict]:
    root = ET.fromstring(xml_bytes)
    leads = []
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        guid = (item.findtext("guid") or link).strip()
        published = (item.findtext("pubDate") or "").strip()
        source_el = item.find("source")
        publisher = (source_el.text or "").strip() if source_el is not None else feed_id
        if not title or not link:
            continue
        lead_id = hashlib.sha256(f"{guid}|{title}|{link}|{published}".encode()).hexdigest()[:16]
        leads.append({
            "lead_id": lead_id,
            "feed_id": feed_id,
            "titular": title,
            "publicador": publisher,
            "enlace": link,
            "publicado": published,
            "estado": "pista",
            "nota": "Metadatos de RSS; requiere correlacionar con fuente primaria.",
        })
    return leads


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    feeds = load_feeds()
    if not feeds:
        print("No hay feeds RSS verificados en config/sources.yaml")
        return 1

    run_id = uuid.uuid4().hex[:12]
    today = datetime.now(timezone.utc).date().isoformat()
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{today}.jsonl"
    seen = set()
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                seen.add(json.loads(line)["lead_id"])
            except (json.JSONDecodeError, KeyError):
                continue

    total_new = 0
    for feed in feeds:
        req = urllib.request.Request(feed["endpoint"], headers={"User-Agent": "espana2030-agent/0.1"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read(10 * 1024 * 1024)
        except Exception as exc:
            print(f"{feed['id']}: error {str(exc)[:120]}", file=sys.stderr)
            continue
        try:
            leads = parse_feed(body, feed["id"])
        except ET.ParseError as exc:
            print(f"{feed['id']}: RSS inválido ({exc})", file=sys.stderr)
            continue
        new = [lead for lead in leads if lead["lead_id"] not in seen]
        if not args.dry_run:
            with path.open("a", encoding="utf-8") as fh:
                for lead in new:
                    lead["run_id"] = run_id
                    fh.write(json.dumps(lead, ensure_ascii=False) + "\n")
                    seen.add(lead["lead_id"])
        total_new += len(new)
        print(f"{feed['id']}: {len(leads)} items, {len(new)} nuevos")
    print(f"run {run_id}: {total_new} pista(s) nueva(s) en {path.relative_to(ROOT) if not args.dry_run else '(dry-run)'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
