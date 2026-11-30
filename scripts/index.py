#!/usr/bin/env python3
"""Construye el indice SQLite derivado (sin red). Borrable y reconstruible.

Entradas: config/, corpus/, ledger/, media/. Salida: var/index/espana2030.sqlite
y var/index/manifest.json con hashes de entrada, schema_version y version del
indexador. Los datos publicos se consultan despues desde aqui.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Faltan dependencias: python3 -m pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent.parent
VAR = ROOT / "var"
INDEX = VAR / "index" / "espana2030.sqlite"
MANIFEST = VAR / "index" / "manifest.json"
SCHEMA_VERSION = 1
INDEXER_VERSION = "index:v1"

DDL = """
PRAGMA foreign_keys=ON;
DROP TABLE IF EXISTS supersedes;
DROP TABLE IF EXISTS evidence;
DROP TABLE IF EXISTS financing;
DROP TABLE IF EXISTS observations;
DROP TABLE IF EXISTS financing_phase;
DROP TABLE IF EXISTS records;
DROP TABLE IF EXISTS snapshots;
DROP TABLE IF EXISTS coverage;
DROP TABLE IF EXISTS media_sightings;
DROP TABLE IF EXISTS media_items;
DROP TABLE IF EXISTS sources;
DROP TABLE IF EXISTS actors;
DROP TABLE IF EXISTS territories;

CREATE TABLE territories(id TEXT PRIMARY KEY, name TEXT, type TEXT, parent TEXT);
CREATE TABLE actors(id TEXT PRIMARY KEY, name TEXT, jurisdiction TEXT, territory_id TEXT REFERENCES territories(id), parent TEXT);
CREATE TABLE sources(id TEXT PRIMARY KEY, name TEXT, scope TEXT, tier TEXT, official INTEGER, evidence_eligible INTEGER, status TEXT, endpoint TEXT, actor_id TEXT REFERENCES actors(id));
CREATE TABLE snapshots(sha256 TEXT PRIMARY KEY, source_id TEXT REFERENCES sources(id), url TEXT, fetched_at TEXT, official_id TEXT, file TEXT);
CREATE TABLE records(id TEXT PRIMARY KEY, kind TEXT, status TEXT, title TEXT, data TEXT, superseded INTEGER DEFAULT 0);
CREATE TABLE evidence(id INTEGER PRIMARY KEY AUTOINCREMENT, record_id TEXT REFERENCES records(id), source_sha TEXT, quote TEXT, role TEXT, path TEXT);
CREATE TABLE financing(id TEXT PRIMARY KEY, record_id TEXT REFERENCES records(id), origen TEXT, phase TEXT, funded_by TEXT REFERENCES actors(id), amount_status TEXT, importe TEXT, moneda TEXT);
CREATE TABLE observations(id TEXT PRIMARY KEY, indicator_id TEXT REFERENCES records(id), periodo TEXT, release_date TEXT, vintage TEXT, valor TEXT);
CREATE TABLE media_items(id TEXT PRIMARY KEY, titular TEXT, publicador TEXT, url TEXT UNIQUE, first_seen TEXT, last_seen TEXT);
CREATE TABLE media_sightings(id TEXT PRIMARY KEY, item_id TEXT REFERENCES media_items(id), dia TEXT, run_id TEXT);
CREATE TABLE coverage(source_id TEXT REFERENCES sources(id), day TEXT, status TEXT, errors INTEGER, PRIMARY KEY(source_id, day));
CREATE INDEX idx_records_kind ON records(kind);
CREATE INDEX idx_records_status ON records(status);
CREATE INDEX idx_evidence_record ON evidence(record_id);
CREATE INDEX idx_financing_origen ON financing(origen);
CREATE INDEX idx_observaciones_indicador ON observations(indicator_id);
"""


def load_yaml(path: Path):
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}


def input_hashes() -> dict:
    files = []
    for folder in ("config", "ledger"):
        files.extend((ROOT / folder).rglob("*.yaml"))
    files.extend((ROOT / "corpus").rglob("*.meta.yaml"))
    files.extend((ROOT / "media").glob("*.jsonl"))
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(files) if p.is_file()}


def main() -> int:
    INDEX.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(INDEX)
    con.executescript(DDL)

    for t in load_yaml(ROOT / "config" / "territories.yaml").get("territories", []):
        con.execute("INSERT OR REPLACE INTO territories VALUES(?,?,?,?)",
                    (t.get("id"), t.get("name"), t.get("type"), t.get("parent")))
    for a in load_yaml(ROOT / "config" / "actors.yaml").get("actors", []):
        con.execute("INSERT OR REPLACE INTO actors VALUES(?,?,?,?,?)",
                    (a.get("id"), a.get("name"), a.get("jurisdiction"), a.get("territory_id"), a.get("parent")))
    for s in load_yaml(ROOT / "config" / "sources.yaml").get("sources", []):
        con.execute("INSERT OR REPLACE INTO sources VALUES(?,?,?,?,?,?,?,?,?)", (
            s.get("id"), s.get("name"), s.get("scope"), s.get("tier"),
            int(bool(s.get("official"))), int(bool(s.get("evidence_eligible"))),
            s.get("status"), (s.get("discovery") or {}).get("endpoint"), s.get("publisher_actor_id")))

    corpus = ROOT / "corpus"
    if corpus.exists():
        for meta_path in corpus.rglob("*.meta.yaml"):
            m = load_yaml(meta_path)
            if not m.get("sha256"):
                continue
            con.execute("INSERT OR REPLACE INTO snapshots VALUES(?,?,?,?,?,?)", (
                m["sha256"], m.get("source_id"), m.get("url"), m.get("fetched_at"),
                m.get("official_id"), str(meta_path.relative_to(ROOT))))

    ledger = ROOT / "ledger"
    superseded = set()
    if ledger.exists():
        for path in sorted(ledger.rglob("*.yaml")):
            d = load_yaml(path)
            if not d.get("id"):
                continue
            title = d.get("claim") or d.get("promise") or d.get("nombre") or d.get("texto") or ""
            con.execute("INSERT OR REPLACE INTO records VALUES(?,?,?,?,?,?)", (
                d["id"], d.get("kind"), d.get("status"), title,
                json.dumps(d, ensure_ascii=False), 0))
            if d.get("supersedes"):
                superseded.add(d["supersedes"])
                con.execute("INSERT OR REPLACE INTO supersedes VALUES(?,?)", (d["id"], d["supersedes"]))

            def walk(node):
                if isinstance(node, dict):
                    if node.get("phase") and node.get("origen"):
                        con.execute("INSERT OR REPLACE INTO financing VALUES(?,?,?,?,?,?,?,?)", (
                            str(d["id"]) + ":f" + hashlib.sha256(
                                json.dumps(node, sort_keys=True, default=str).encode()).hexdigest()[:12],
                            d["id"], node.get("origen"), node.get("phase"), node.get("funded_by_actor_id"),
                            node.get("amount_status"), node.get("importe"), node.get("moneda")))
                    if isinstance(node.get("source"), dict) and isinstance(node.get("highlight"), dict):
                        con.execute("INSERT INTO evidence(record_id,source_sha,quote,role,path) VALUES(?,?,?,?,?)", (
                            d["id"], node["source"].get("sha256"), node["highlight"].get("quote"),
                            node["highlight"].get("evidence_role"), str(path.relative_to(ROOT))))
                    for v in node.values():
                        walk(v)
                elif isinstance(node, list):
                    for v in node:
                        walk(v)
            walk(d)

            if d.get("kind") == "observation":
                con.execute("INSERT OR REPLACE INTO observations VALUES(?,?,?,?,?,?)", (
                    d["id"], d.get("indicator_id"), d.get("periodo"), d.get("release_date"),
                    d.get("vintage"), json.dumps(d.get("valor"), ensure_ascii=False)))

    for sid in superseded:
        con.execute("UPDATE records SET superseded=1 WHERE id=?", (sid,))

    cov = corpus / "coverage"
    if cov.exists():
        for path in cov.glob("*.json"):
            source_id = path.stem
            for day, info in json.loads(path.read_text(encoding="utf-8")).items():
                con.execute("INSERT OR REPLACE INTO coverage VALUES(?,?,?,?)",
                            (source_id, day, info.get("status"), info.get("errors", 0)))

    media = ROOT / "media"
    if media.exists():
        for path in sorted(media.glob("*.jsonl")):
            for line in path.read_text(encoding="utf-8").splitlines():
                try:
                    item = json.loads(line)
                except json.JSONDecodeError:
                    continue
                iid = item.get("id")
                if not iid:
                    continue
                con.execute("INSERT OR IGNORE INTO media_items VALUES(?,?,?,?,?,?)", (
                    iid, item.get("titular"), item.get("publicador"), item.get("enlace"),
                    item.get("fecha", ""), item.get("fecha", "")))
                con.execute("INSERT OR IGNORE INTO media_sightings VALUES(?,?,?,?)",
                            (iid + ":" + path.stem, iid, path.stem, item.get("run_id")))

    con.commit()
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "indexer_version": INDEXER_VERSION,
        "built_at": datetime.now(timezone.utc).isoformat(),
        "inputs": input_hashes(),
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Indice construido: {INDEX.relative_to(ROOT)} — {manifest['built_at']}")
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
