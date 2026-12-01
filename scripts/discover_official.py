#!/usr/bin/env python3
"""Descubrimiento de DOCUMENTOS oficiales (no noticias).

Extrae referencias de documentos desde el mecanismo declarado por cada fuente
en config/sources.yaml. Produce unicamente referencias en corpus/_discovery/;
la descarga y el almacenamiento los hace store.py. Las fuentes candidate o sin
endpoint se omiten. Nunca se usa Google News ni busqueda libre aqui.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET

try:
    import yaml
except ImportError:
    sys.exit("Faltan dependencias: python3 -m pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.validate import host_matches, url_matches_allowlist

SOURCES = ROOT / "config" / "sources.yaml"
OUT = ROOT / "corpus" / "_discovery"
ALLOWED_METHODS = {"api", "rss", "sitemap", "html_index", "manual_official"}


class LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._href = ""
        self._text: list[str] = []

    def handle_starttag(self, tag, attrs) -> None:
        if tag == "a":
            self._href = dict(attrs).get("href", "")
            self._text = []

    def handle_data(self, data) -> None:
        if self._href:
            self._text.append(data)

    def handle_endtag(self, tag) -> None:
        if tag == "a" and self._href:
            self.links.append((self._href, " ".join("".join(self._text).split())))
            self._href = ""
            self._text = []


def allowed(url: str, source: dict) -> bool:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False
    official_hosts = source.get("official_hosts") or []
    if official_hosts and not any(host_matches(parsed.hostname, h) for h in official_hosts):
        return False
    patterns = (source.get("document") or {}).get("url_allowlist") or []
    if not patterns:
        return True
    return url_matches_allowlist(url, patterns)


def official_id(url: str) -> str:
    path = urllib.parse.urlsplit(url).path
    return re.sub(r"[^A-Za-z0-9_.-]", "-", path.strip("/").split("/")[-1] or url)[:120]


def from_api(payload, source: dict) -> list[dict]:
    refs: list[dict] = []
    stack = [payload]
    seen_nodes = 0
    while stack and seen_nodes < 5000:
        node = stack.pop()
        seen_nodes += 1
        if isinstance(node, dict):
            url = node.get("url") or node.get("link") or node.get("document_url")
            if isinstance(url, str) and url.startswith("http") and allowed(url, source):
                refs.append({
                    "official_id": str(node.get("id") or node.get("documentId") or official_id(url)),
                    "url": url,
                    "titulo": str(node.get("title") or node.get("titulo") or "")[:500],
                    "publicado": str(node.get("date") or node.get("published_at") or node.get("fecha") or ""),
                })
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return refs


def from_rss(body: bytes, source: dict) -> list[dict]:
    root = ET.fromstring(body)
    refs = []
    for item in root.findall(".//item"):
        url = (item.findtext("link") or "").strip()
        if not url.startswith("http") or not allowed(url, source):
            continue
        refs.append({
            "official_id": (item.findtext("guid") or official_id(url)).strip(),
            "url": url,
            "titulo": (item.findtext("title") or "").strip()[:500],
            "publicado": (item.findtext("pubDate") or "").strip(),
        })
    return refs


def from_sitemap(body: bytes, source: dict) -> list[dict]:
    root = ET.fromstring(body)
    refs = []
    for node in root.iter():
        if node.tag.endswith("loc") and node.text:
            url = node.text.strip()
            if url.startswith("http") and allowed(url, source):
                refs.append({"official_id": official_id(url), "url": url, "titulo": "", "publicado": ""})
    return refs


def from_html_index(body: bytes, source: dict) -> list[dict]:
    parser = LinkParser()
    parser.feed(body.decode("utf-8", errors="replace"))
    refs = []
    for href, text in parser.links:
        url = urllib.parse.urljoin(str(source.get("url") or "http://localhost/"), href)
        if url.startswith("http") and allowed(url, source):
            refs.append({"official_id": official_id(url), "url": url, "titulo": text[:500], "publicado": ""})
    return refs


def extract(body: bytes, source: dict) -> list[dict]:
    method = (source.get("discovery") or {}).get("method")
    if method == "rss":
        return from_rss(body, source)
    if method == "sitemap":
        return from_sitemap(body, source)
    if method == "html_index":
        return from_html_index(body, source)
    if method == "api":
        return from_api(json.loads(body.decode("utf-8", errors="replace")), source)
    return []


def load_sources(only_source: str | None = None) -> list[dict]:
    data = yaml.safe_load(SOURCES.read_text(encoding="utf-8")) or {}
    return [
        s for s in (data.get("sources") or [])
        if s.get("official") is True
        and s.get("evidence_eligible") is True
        and s.get("tier") == "primary"
        and s.get("status") == "verified"
        and (not only_source or s.get("id") == only_source)
    ]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", help="limitar a un source_id oficial verificado")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    feeds = load_sources(args.source)
    if not feeds:
        print("No hay fuentes oficiales verificadas con endpoint")
        return 1

    run_id = uuid.uuid4().hex[:12]
    today = datetime.now(timezone.utc).date().isoformat()
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{today}.jsonl"
    seen = set()
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                seen.add(json.loads(line)["ref_id"])
            except (json.JSONDecodeError, KeyError):
                continue

    total = 0
    for source in feeds:
        discovery = source.get("discovery") or {}
        endpoint = discovery.get("endpoint")
        if not endpoint or discovery.get("method") not in ALLOWED_METHODS:
            continue
        if discovery.get("method") == "manual_official":
            continue
        req = urllib.request.Request(endpoint, headers={"User-Agent": "espana2030-agent/0.1"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read(20 * 1024 * 1024)
        except Exception as exc:
            print(f"{source['id']}: error {str(exc)[:120]}", file=sys.stderr)
            continue
        try:
            refs = extract(body, source)
        except Exception as exc:
            print(f"{source['id']}: parser falló ({str(exc)[:120]})", file=sys.stderr)
            continue
        if not refs and discovery["method"] == "api":
            refs = [{
                "official_id": hashlib.sha256(endpoint.encode()).hexdigest()[:20],
                "url": endpoint,
                "titulo": f"release {source['id']}",
                "publicado": "",
            }]
        new = 0
        if not args.dry_run:
            with path.open("a", encoding="utf-8") as fh:
                for ref in refs:
                    ref_id = hashlib.sha256(
                        f"{source['id']}|{ref['official_id']}|{ref['url']}".encode()
                    ).hexdigest()[:20]
                    if ref_id in seen:
                        continue
                    record = {
                        "ref_id": ref_id,
                        "source_id": source["id"],
                        "official_id": ref["official_id"],
                        "url": ref["url"],
                        "titulo": ref["titulo"],
                        "publicado": ref["publicado"],
                        "method": discovery["method"],
                        "parser": discovery.get("parser", "v1"),
                        "run_id": run_id,
                    }
                    fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                    seen.add(ref_id)
                    new += 1
        total += new
        print(f"{source['id']}: {len(refs)} referencias, {new} nuevas")
    print(f"run {run_id}: {total} referencia(s) nueva(s) en {path if not args.dry_run else '(dry-run)'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
