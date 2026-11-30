#!/usr/bin/env python3
"""Recolector: descarga fuentes verificadas, guarda instantánea + metadata + watermark.

Reglas: solo fuentes oficiales verificadas y elegibles; sin endpoint explícito no descarga;
estado atómico con bloqueo; logs append-only; códigos de salida 0/1/2. Sin bypass de candidatas.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Faltan dependencias: python3 -m pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "config" / "sources.yaml"
CORPUS = ROOT / "corpus"
STATE = ROOT / "scripts" / "_state"
MAX_BYTES = 20 * 1024 * 1024


def source_endpoint(src: dict):
    discovery = src.get("discovery") or {}
    return discovery.get("endpoint") or src.get("endpoint")


def load_sources() -> list[dict]:
    with SOURCES.open(encoding="utf-8") as fh:
        return (yaml.safe_load(fh) or {}).get("sources", []) or []


def read_state(path: Path, default) -> dict:
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        # Nunca tratar un estado corrupto como estado vacío.
        raise SystemExit(f"Estado corrupto: {path}. Repararlo manualmente antes de continuar.")


def write_state_atomic(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def fetch(url: str) -> tuple[bytes, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "espana2030-agent/0.1"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = resp.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError("documento demasiado grande")
    return body, resp.headers.get("Content-Type", "text/plain")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", help="limitar a un id (solo fuentes oficiales verificadas)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    run_id = uuid.uuid4().hex[:12]
    today = datetime.now(timezone.utc).date().isoformat()
    STATE.mkdir(parents=True, exist_ok=True)
    state_path = STATE / "watermarks.json"
    state = read_state(state_path, {})
    log: list[dict] = []
    attempted = ok = unchanged = new_docs = errors = 0

    for src in load_sources():
        if args.source and src.get("id") != args.source:
            continue
        # Plano oficial únicamente: nunca se recogen fuentes de backlog mediático.
        if (
            src.get("status") != "verified"
            or src.get("tier") != "primary"
            or src.get("official") is not True
            or src.get("evidence_eligible", True) is not True
            or src.get("purpose") == "media_backlog"
            or not source_endpoint(src)
        ):
            continue
        endpoint = source_endpoint(src)
        attempted += 1
        entry = {"run_id": run_id, "source_id": src.get("id"), "url": endpoint,
                 "status": "ok", "new": False}
        try:
            body, content_type = fetch(endpoint)
            sha = hashlib.sha256(body).hexdigest()
            entry["sha256"] = sha
            previous = state.get(src["id"], {})
            seen = set(previous.get("seen", []))
            if sha in seen:
                entry["status"] = "unchanged"
                unchanged += 1
            elif not args.dry_run:
                day_dir = CORPUS / today
                day_dir.mkdir(parents=True, exist_ok=True)
                raw = day_dir / f"{src['id']}-{sha[:12]}.raw"
                raw.write_bytes(body)
                fetched_at = datetime.now(timezone.utc).isoformat()
                meta = {
                    "schema_version": 1,
                    "id": f"{src['id']}-{sha[:12]}",
                    "url": endpoint,
                    "title": src.get("name"),
                    "publisher": src.get("name"),
                    "tier": src.get("tier", "secondary"),
                    "fetched_at": fetched_at,
                    "sha256": sha,
                    "content_file": raw.name,
                    "content_type": content_type,
                    "source_id": src.get("id"),
                    "run_id": run_id,
                }
                (raw.parent / f"{raw.name}.meta.yaml").write_text(
                    yaml.safe_dump(meta, allow_unicode=True, sort_keys=False), encoding="utf-8"
                )
                seen.add(sha)
                state[src["id"]] = {"url": endpoint, "sha256": sha, "seen": sorted(seen)[-200:],
                                    "fetched_at": fetched_at}
                entry["new"] = True
                new_docs += 1
            else:
                entry["status"] = "dry-run"
        except Exception as exc:
            entry["status"] = "error"
            entry["error"] = str(exc)[:300]
            errors += 1
        log.append(entry)
        print(f"{src.get('id')}: {entry['status']}")

    if not args.dry_run:
        with state_path.open("a+", encoding="utf-8") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            lock.seek(0)
            lock.truncate(0)
            lock.write(json.dumps(state, indent=2))
            lock.flush()
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
        runs = CORPUS / "_runs"
        runs.mkdir(parents=True, exist_ok=True)
        with (runs / f"{today}.jsonl").open("a", encoding="utf-8") as fh:
            fh.writelines(json.dumps(e, ensure_ascii=False) + "\n" for e in log)

    print(f"run {run_id}: {attempted} intentadas, {new_docs} nuevas, {unchanged} sin cambios, {errors} errores")
    if errors and errors == attempted:
        return 2
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
