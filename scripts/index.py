#!/usr/bin/env python3
"""Construye el indice SQLite derivado (sin red). Borrable y reconstruible.

Entradas: config/, corpus/, ledger/, media/, var/state/coverage/.
Salida: var/index/espana2030.sqlite y var/index/manifest.json con hashes de
entrada, schema_version y version del indexador.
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
INDEXER_VERSION = "index:v1.1"

DDL = """
PRAGMA foreign_keys=ON;
DROP TABLE IF EXISTS search_official;
DROP TABLE IF EXISTS search_media;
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
CREATE TABLE records(id TEXT PRIMARY KEY, kind TEXT, status TEXT, title TEXT, data TEXT, file TEXT, superseded INTEGER DEFAULT 0);
CREATE TABLE supersedes(record_id TEXT PRIMARY KEY REFERENCES records(id), supersedes_id TEXT NOT NULL REFERENCES records(id));
CREATE TABLE evidence(id INTEGER PRIMARY KEY AUTOINCREMENT, record_id TEXT REFERENCES records(id), source_sha TEXT, quote TEXT, role TEXT, path TEXT);
CREATE TABLE financing(id TEXT PRIMARY KEY, record_id TEXT REFERENCES records(id), origen TEXT, phase TEXT, funded_by TEXT REFERENCES actors(id), amount_status TEXT, importe TEXT, moneda TEXT);
CREATE TABLE observations(id TEXT PRIMARY KEY, indicator_id TEXT REFERENCES records(id), periodo TEXT, release_date TEXT, vintage TEXT, valor TEXT);
CREATE TABLE media_items(id TEXT PRIMARY KEY, feed_id TEXT, titular TEXT, publicador TEXT, url TEXT UNIQUE, first_seen TEXT, last_seen TEXT, evidencia INTEGER DEFAULT 0);
CREATE TABLE media_sightings(id TEXT PRIMARY KEY, item_id TEXT REFERENCES media_items(id), dia TEXT, run_id TEXT);
CREATE TABLE coverage(source_id TEXT REFERENCES sources(id), day TEXT, status TEXT, errors INTEGER, PRIMARY KEY(source_id, day));
CREATE VIRTUAL TABLE search_official USING fts5(record_id UNINDEXED, kind UNINDEXED, title, quote);
CREATE VIRTUAL TABLE search_media USING fts5(item_id UNINDEXED, titular, publicador);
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


def input_hashes(root: Path = ROOT) -> dict[str, str]:
    files: list[Path] = []
    for folder in ("config", "ledger"):
        d = root / folder
        if d.exists():
            files.extend(d.rglob("*.yaml"))
    corpus = root / "corpus"
    if corpus.exists():
        files.extend(corpus.rglob("*.meta.yaml"))
        cov = corpus / "coverage"
        if cov.exists():
            files.extend(cov.glob("*.json"))
    state_cov = root / "var" / "state" / "coverage"
    if state_cov.exists():
        files.extend(state_cov.glob("*.json"))
    media = root / "media"
    if media.exists():
        files.extend(media.glob("*.jsonl"))
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(set(files))
        if p.is_file()
    }


def index_freshness(root: Path = ROOT) -> tuple[bool, str]:
    manifest_path = root / "var" / "index" / "manifest.json"
    db_path = root / "var" / "index" / "espana2030.sqlite"
    if not db_path.is_file() or not manifest_path.is_file():
        return False, "sin índice o manifiesto: ejecuta python3 scripts/index.py"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return False, "manifiesto corrupto: ejecuta python3 scripts/index.py"
    if manifest.get("indexer_version") != INDEXER_VERSION:
        return False, "versión de índice obsoleta: ejecuta python3 scripts/index.py"
    expected = manifest.get("inputs", {})
    actual = input_hashes(root)
    if expected != actual:
        return False, "DESACTUALIZADO: ejecuta python3 scripts/index.py"
    return True, "actual"


def build_index(root: Path = ROOT) -> dict:
    db_path = root / "var" / "index" / "espana2030.sqlite"
    manifest_path = root / "var" / "index" / "manifest.json"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.executescript(DDL)

    for t in load_yaml(root / "config" / "territories.yaml").get("territories", []):
        con.execute("INSERT OR REPLACE INTO territories VALUES(?,?,?,?)",
                    (t.get("id"), t.get("name"), t.get("type"), t.get("parent")))
    for a in load_yaml(root / "config" / "actors.yaml").get("actors", []):
        con.execute("INSERT OR REPLACE INTO actors VALUES(?,?,?,?,?)",
                    (a.get("id"), a.get("name"), a.get("jurisdiction"), a.get("territory_id"), a.get("parent")))
    for s in load_yaml(root / "config" / "sources.yaml").get("sources", []):
        con.execute("INSERT OR REPLACE INTO sources VALUES(?,?,?,?,?,?,?,?,?)", (
            s.get("id"), s.get("name"), s.get("scope"), s.get("tier"),
            int(bool(s.get("official"))), int(bool(s.get("evidence_eligible"))),
            s.get("status"), (s.get("discovery") or {}).get("endpoint"), s.get("publisher_actor_id")))

    corpus = root / "corpus"
    if corpus.exists():
        for meta_path in sorted(corpus.rglob("*.meta.yaml")):
            m = load_yaml(meta_path)
            if not m.get("sha256"):
                continue
            con.execute("INSERT OR REPLACE INTO snapshots VALUES(?,?,?,?,?,?)", (
                m["sha256"], m.get("source_id"), m.get("url"), m.get("fetched_at"),
                m.get("official_id"), str(meta_path.relative_to(root))))

    ledger = root / "ledger"
    docs: list[tuple[Path, dict]] = []
    if ledger.exists():
        for path in sorted(ledger.rglob("*.yaml")):
            d = load_yaml(path)
            if isinstance(d, dict) and d.get("id"):
                docs.append((path, d))

    # Pasada 1: insertar todos los registros antes de relaciones FK (supersedes, observations).
    known_ids: set[str] = set()
    for path, d in docs:
        title = d.get("claim") or d.get("promise") or d.get("nombre") or d.get("texto") or ""
        con.execute("INSERT OR REPLACE INTO records VALUES(?,?,?,?,?,?,?)", (
            d["id"], d.get("kind"), d.get("status"), title,
            json.dumps(d, ensure_ascii=False), str(path.relative_to(root)), 0))
        known_ids.add(d["id"])

    # Pasada 2: supersedes, evidencia, financiación, observaciones e índice FTS oficial.
    superseded_by_verified: set[str] = set()
    for path, d in docs:
        target = d.get("supersedes")
        if target and target in known_ids:
            con.execute("INSERT OR REPLACE INTO supersedes VALUES(?,?)", (d["id"], target))
            # Sección 16: solo un sucesor VERIFICADO retira la versión vigente.
            if d.get("status") == "verified":
                superseded_by_verified.add(target)

        quotes: list[str] = []

        def walk(node):
            if isinstance(node, dict):
                if node.get("phase") and node.get("origen"):
                    con.execute("INSERT OR REPLACE INTO financing VALUES(?,?,?,?,?,?,?,?)", (
                        str(d["id"]) + ":f" + hashlib.sha256(
                            json.dumps(node, sort_keys=True, default=str).encode()).hexdigest()[:12],
                        d["id"], node.get("origen"), node.get("phase"), node.get("funded_by_actor_id"),
                        node.get("amount_status"), node.get("importe"), node.get("moneda")))
                if isinstance(node.get("source"), dict) and isinstance(node.get("highlight"), dict):
                    q = node["highlight"].get("quote") or ""
                    if q:
                        quotes.append(str(q))
                    con.execute("INSERT INTO evidence(record_id,source_sha,quote,role,path) VALUES(?,?,?,?,?)", (
                        d["id"], node["source"].get("sha256"), q,
                        node["highlight"].get("evidence_role"), str(path.relative_to(root))))
                for v in node.values():
                    walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)

        walk(d)

        if d.get("kind") == "observation":
            ind_id = d.get("indicator_id")
            if ind_id in known_ids:
                con.execute("INSERT OR REPLACE INTO observations VALUES(?,?,?,?,?,?)", (
                    d["id"], ind_id, d.get("periodo"), d.get("release_date"),
                    d.get("vintage"), json.dumps(d.get("valor"), ensure_ascii=False)))

        if d.get("status") == "verified":
            title = d.get("claim") or d.get("promise") or d.get("nombre") or d.get("texto") or ""
            con.execute("INSERT INTO search_official(record_id,kind,title,quote) VALUES(?,?,?,?)",
                        (d["id"], d.get("kind"), title, " ".join(quotes)))

    for sid in superseded_by_verified:
        con.execute("UPDATE records SET superseded=1 WHERE id=?", (sid,))
        con.execute("DELETE FROM search_official WHERE record_id=?", (sid,))

    # Cobertura: primero corpus/coverage (histórico inmutable), luego var/state/coverage (mutable).
    for cov_dir in (corpus / "coverage", root / "var" / "state" / "coverage"):
        if cov_dir.exists():
            for path in sorted(cov_dir.glob("*.json")):
                source_id = path.stem
                try:
                    payload = json.loads(path.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    continue
                for day, info in payload.items():
                    con.execute("INSERT OR REPLACE INTO coverage VALUES(?,?,?,?)",
                                (source_id, day, info.get("status"), info.get("errors", 0)))

    media = root / "media"
    indexed_media: set[str] = set()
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
                con.execute(
                    "INSERT OR IGNORE INTO media_items(id,feed_id,titular,publicador,url,first_seen,last_seen,evidencia) VALUES(?,?,?,?,?,?,?,?)",
                    (iid, item.get("feed_id"), item.get("titular"), item.get("publicador"),
                     item.get("enlace"), item.get("fecha", ""), item.get("fecha", ""),
                     int(bool(item.get("evidencia", False)))))
                con.execute("INSERT OR IGNORE INTO media_sightings VALUES(?,?,?,?)",
                            (iid + ":" + path.stem, iid, path.stem, item.get("run_id")))
                if iid not in indexed_media:
                    con.execute("INSERT INTO search_media(item_id,titular,publicador) VALUES(?,?,?)",
                                (iid, item.get("titular") or "", item.get("publicador") or ""))
                    indexed_media.add(iid)

    con.commit()
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "indexer_version": INDEXER_VERSION,
        "built_at": datetime.now(timezone.utc).isoformat(),
        "inputs": input_hashes(root),
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    con.close()
    return manifest


def main() -> int:
    manifest = build_index(ROOT)
    print(f"Indice construido: {INDEX.relative_to(ROOT)} — {manifest['built_at']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
