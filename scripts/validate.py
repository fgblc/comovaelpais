#!/usr/bin/env python3
"""Frontera de evidencia: consistencia, inmutabilidad y publicación segura.

Dos modos:
  python3 scripts/validate.py            consistencia interna (gate de commit/build)
  python3 scripts/validate.py --readiness  además exige que exista evidencia operativa
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.parse
from pathlib import Path

try:
    import yaml
    from jsonschema import Draft202012Validator, FormatChecker
    from referencing import Registry, Resource
except ImportError:
    sys.exit("Faltan dependencias: python3 -m pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent.parent
SCHEMAS = ROOT / "schema"
LEDGER = ROOT / "ledger"
CORPUS = ROOT / "corpus"
REPORTS = ROOT / "reports"
PUBLIC_DATA = ROOT / "site" / "src" / "data"

SCHEMA_BY_KIND = {
    "claim": "claim.schema.json",
    "event": "event.schema.json",
    "vote": "vote.schema.json",
    "update": "update.schema.json",
    "baseline": "baseline.schema.json",
    "commitment": "commitment.schema.json",
    "indicator": "indicator.schema.json",
    "observation": "observation.schema.json",
}

errors: list[str] = []
warnings: list[str] = []
counts: dict[str, int] = {}
evidence_index: list[dict] = []
verified_urls: set[str] = set()


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def load_yaml(path: Path):
    try:
        with path.open(encoding="utf-8") as fh:
            return yaml.safe_load(fh)
    except Exception as exc:
        errors.append(f"{rel(path)}: YAML inválido ({exc})")
        return None


def build_registry() -> Registry:
    resources = []
    for path in SCHEMAS.glob("*.json"):
        with path.open(encoding="utf-8") as fh:
            content = json.load(fh)
        if "$id" in content:
            resources.append((content["$id"], Resource.from_contents(content)))
    return Registry().with_resources(resources)


REGISTRY = build_registry()
FORMATS = FormatChecker()


def validator_for(name: str) -> Draft202012Validator:
    with (SCHEMAS / name).open(encoding="utf-8") as fh:
        schema = json.load(fh)
    return Draft202012Validator(schema, registry=REGISTRY, format_checker=FORMATS)


def validate_schema(data: dict, path: Path) -> None:
    kind = data.get("kind")
    name = SCHEMA_BY_KIND.get(kind)
    if not name:
        errors.append(f"{rel(path)}: campo 'kind' ausente o desconocido ({kind!r})")
        return
    for err in sorted(validator_for(name).iter_errors(data), key=lambda e: list(e.path)):
        loc = ".".join(str(p) for p in err.path) or "raíz"
        errors.append(f"{rel(path)}: {loc}: {err.message}")


def registered_sources() -> dict:
    data = load_yaml(ROOT / "config" / "sources.yaml") or {}
    return {s.get("id"): s for s in (data.get("sources") or []) if isinstance(s, dict)}


SOURCES = registered_sources()


def source_endpoint(src: dict):
    discovery = src.get("discovery") or {}
    return discovery.get("endpoint") or src.get("endpoint")


def registry_ids(filename: str, key: str) -> set[str]:
    data = load_yaml(ROOT / "config" / filename) or {}
    return {item.get("id") for item in (data.get(key) or []) if isinstance(item, dict) and item.get("id")}


ACTORS = registry_ids("actors.yaml", "actors")
TERRITORIES = registry_ids("territories.yaml", "territories")
ACTOR_FIELDS = ("issued_by_actor_id", "executed_by_actor_id", "funded_by_actor_id",
                "party_actor_id", "organo_actor_id")
DOC_REF_FIELDS = ("observation_id", "promise_id", "supersedes", "baseline_observation_id")


def host_matches(hostname: str, allowed_host: str) -> bool:
    h = hostname.lower().rstrip(".")
    a = allowed_host.lower().rstrip(".")
    return h == a or h.endswith("." + a)


def url_matches_allowlist(url: str, patterns: list[str]) -> bool:
    if not patterns:
        return True
    parsed = urllib.parse.urlsplit(url)
    host = (parsed.hostname or "").lower()
    path = parsed.path or "/"
    for pat in patterns:
        p = str(pat).strip()
        if not p:
            continue
        # Patrón con dominio explícito (ej. "boe.es/" o "ec.europa.eu/commission/presscorner/")
        head = p.split("/", 1)[0]
        if "." in head:
            pat_host, rest = (p.split("/", 1) + [""])[:2]
            pat_path = "/" + rest
            if host_matches(host, pat_host) and path.startswith(pat_path):
                return True
        else:
            # Fragmento de ruta sin dominio (ej. "bopv2/"): solo se comprueba sobre path, nunca query.
            if p.lstrip("/") in path.lstrip("/"):
                return True
    return False


def check_url_for_source(url: str, registered: dict, label: str) -> None:
    parsed = urllib.parse.urlsplit(str(url or ""))
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        errors.append(f"{label}: URL inválida ({url!r})")
        return
    official_hosts = registered.get("official_hosts") or []
    if official_hosts and not any(host_matches(parsed.hostname, h) for h in official_hosts):
        errors.append(
            f"{label}: host '{parsed.hostname}' no pertenece a official_hosts de '{registered.get('id')}'"
        )
    patterns = (registered.get("document") or {}).get("url_allowlist") or []
    if patterns and not url_matches_allowlist(url, patterns):
        errors.append(
            f"{label}: URL '{url}' fuera de document.url_allowlist de '{registered.get('id')}'"
        )


def resolve_object_file(meta_path: Path, ref: Path) -> Path | None:
    candidate = meta_path.parent / ref
    if candidate.is_file() and str(candidate.resolve()).startswith(str(CORPUS.resolve())):
        return candidate
    # Soporte opcional de almacén CAS externo (sin salir del directorio autorizado).
    ext_root = os.environ.get("CORPUS_OBJECTS_DIR")
    if ext_root:
        ext_base = Path(ext_root).resolve()
        sha_dir = meta_path.parent.name
        ext_candidate = (ext_base / sha_dir / ref).resolve()
        if ext_candidate.is_file() and str(ext_candidate).startswith(str(ext_base)):
            return ext_candidate
    return None


def meta_path_for(source: dict, label: str) -> Path | None:
    ref = source.get("snapshot", "")
    if not isinstance(ref, str) or not ref.startswith("corpus/") or ".." in Path(ref).parts:
        errors.append(f"{label}: snapshot debe ser una ruta relativa dentro de corpus/ ({ref!r})")
        return None
    if not ref.endswith(".meta.yaml"):
        errors.append(f"{label}: snapshot debe apuntar al .meta.yaml de la instantánea")
        return None
    path = ROOT / ref
    if not path.is_file():
        errors.append(f"{label}: no existe la instantánea {ref}")
        return None
    return path


def read_snapshot(meta_path: Path, source: dict, label: str) -> tuple[dict, str] | None:
    meta = load_yaml(meta_path)
    if not isinstance(meta, dict):
        return None
    for err in validator_for("snapshot.schema.json").iter_errors(meta):
        loc = ".".join(str(p) for p in err.path) or "raíz"
        errors.append(f"{rel(meta_path)}: {loc}: {err.message}")

    content = Path(str(meta.get("content_file", "")))
    raw = Path(str(meta.get("raw_file") or content))
    for name, ref in (("content_file", content), ("raw_file", raw)):
        if ref.is_absolute() or ".." in ref.parts:
            errors.append(f"{rel(meta_path)}: {name} debe estar dentro de corpus/")
            return None
    content_path = resolve_object_file(meta_path, content)
    raw_path = resolve_object_file(meta_path, raw)
    if content_path is None:
        errors.append(f"{rel(meta_path)}: content_file no existe o sale de corpus/")
        return None
    if raw_path is None:
        errors.append(f"{rel(meta_path)}: raw_file no existe o sale de corpus/")
        return None

    # El hash declarado es de los BYTES originales; la cita se comprueba sobre
    # el texto canónico inmutable (content_file).
    actual = hashlib.sha256(raw_path.read_bytes()).hexdigest()
    if actual != meta.get("sha256"):
        errors.append(f"{rel(meta_path)}: hash recalculado {actual} != hash declarado {meta.get('sha256')}")
    if actual != source.get("sha256"):
        errors.append(f"{label}: source.sha256 {source.get('sha256')} != hash real {actual}")
    if meta.get("text_sha256"):
        text_hash = hashlib.sha256(content_path.read_bytes()).hexdigest()
        if text_hash != meta["text_sha256"]:
            errors.append(f"{rel(meta_path)}: text_sha256 no coincide con el texto canónico")

    for field in ("url", "publisher", "tier"):
        if source.get(field) != meta.get(field):
            errors.append(f"{label}: source.{field} no coincide con la instantánea")

    source_id = meta.get("source_id")
    registered = SOURCES.get(source_id)
    if not registered:
        errors.append(f"{label}: source_id '{source_id}' no está en config/sources.yaml")
    elif registered.get("status") != "verified":
        errors.append(f"{label}: fuente '{source_id}' no está verificada")
    elif registered.get("tier") != source.get("tier"):
        errors.append(f"{label}: tier declarado no coincide con el registro de fuentes")
    elif registered.get("evidence_eligible", True) is False:
        errors.append(f"{label}: fuente '{source_id}' NO es elegible como evidencia (backlog mediático)")
    else:
        check_url_for_source(meta.get("url", ""), registered, label)
        if meta.get("final_url"):
            check_url_for_source(meta["final_url"], registered, f"{label}(final_url)")

    return meta, content_path.read_text(encoding="utf-8", errors="replace")


def check_evidence(source: dict, highlight: dict, verification, label: str, is_verified: bool) -> dict | None:
    meta_path = meta_path_for(source, label)
    if meta_path is None:
        return None
    snap = read_snapshot(meta_path, source, label)
    if snap is None:
        return None
    meta, text = snap
    quote = highlight.get("quote", "")
    if quote and quote not in text:
        errors.append(f"{label}: highlight.quote no aparece literalmente en {rel(meta_path)}")
    start, end = highlight.get("start_char"), highlight.get("end_char")
    if start is not None and end is not None and text[start:end] != quote:
        errors.append(f"{label}: start_char/end_char no coinciden con highlight.quote")
    bbox = highlight.get("bbox")
    if bbox is not None and len(bbox) != 4:
        errors.append(f"{label}: bbox debe tener 4 números")

    if is_verified:
        if not isinstance(verification, dict):
            errors.append(f"{label}: hecho verificado sin bloque verification")
        else:
            required = ("method", "checked_at", "reviewer", "attempted_refutation", "entailment")
            for field in required:
                if not verification.get(field):
                    errors.append(f"{label}: verification.{field} ausente")
            if verification.get("attempted_refutation") is not True:
                errors.append(f"{label}: verification.attempted_refutation debe ser true")
            if verification.get("entailment") != "supported":
                errors.append(f"{label}: verified requiere verification.entailment=supported "
                              "(la cita debe implicar la afirmación)")

    if source.get("tier") != "primary":
        errors.append(f"{label}: fuente no oficial (tier != primary) en el ledger")
    return meta


def check_financing(item: dict, label: str) -> None:
    status = item.get("amount_status")
    importe = item.get("importe")
    if status == "documented":
        if not importe or not item.get("moneda"):
            errors.append(f"{label}: financiación documentada sin importe o moneda")
    elif status == "not_documented":
        if importe is not None:
            errors.append(f"{label}: importe presente con amount_status=not_documented (usar ausencia, no cero)")
    if item.get("origen") == "mixto":
        errors.append(f"{label}: origen 'mixto' prohibido; usar varias aportaciones atómicas")


def walk_evidence(node, doc: dict, label: str, do_check: bool) -> None:
    if isinstance(node, dict):
        if "phase" in node and "origen" in node and do_check:
            check_financing(node, label)
        if isinstance(node.get("source"), dict) and isinstance(node.get("highlight"), dict):
            src, hl = node["source"], node["highlight"]
            evidence_index.append({"source": src, "highlight": hl, "label": label})
            # La verificación pertenece a la AFIRMACIÓN (el documento), no a cada
            # enlace de evidencia anidado (target, financiación, historial...).
            es_afirmacion = node is doc
            verificado = es_afirmacion and doc.get("status") == "verified"
            if verificado or node.get("status") == "verified":
                verified_urls.add(src.get("url", ""))
            if do_check:
                check_evidence(src, hl, node.get("verification"), label, verificado)
        for key, value in node.items():
            walk_evidence(value, doc, f"{label}.{key}", do_check)
    elif isinstance(node, list):
        for i, value in enumerate(node):
            walk_evidence(value, doc, f"{label}[{i}]", do_check)


def check_references(node, label: str, known_ids: set[str], known_indicators: set[str]) -> None:
    if isinstance(node, dict):
        for field in ACTOR_FIELDS:
            value = node.get(field)
            if value is not None and value not in ACTORS:
                errors.append(f"{label}: {field} '{value}' no existe en config/actors.yaml")
        for territory in node.get("territory_ids") or []:
            if territory not in TERRITORIES:
                errors.append(f"{label}: territorio '{territory}' no existe en config/territories.yaml")
        for field in DOC_REF_FIELDS:
            value = node.get(field)
            if value and value not in known_ids:
                errors.append(f"{label}: {field} '{value}' no existe en el ledger")
        for cid in node.get("related_commitments") or []:
            if cid not in known_ids:
                errors.append(f"{label}: related_commitments '{cid}' no existe en el ledger")
        rule = node.get("rule")
        if isinstance(rule, dict) and rule.get("indicator_id") not in known_indicators:
            errors.append(f"{label}: rule.indicator_id '{rule.get('indicator_id')}' no existe")
        for value in node.values():
            check_references(value, label, known_ids, known_indicators)
    elif isinstance(node, list):
        for value in node:
            check_references(value, label, known_ids, known_indicators)


def check_supersedes(documents: list[tuple[Path, dict]]) -> None:
    by_id = {d.get("id"): (p, d) for p, d in documents if d.get("id")}
    successors: dict[str, list[str]] = {}
    for path, d in documents:
        target = d.get("supersedes")
        if not target:
            continue
        label = rel(path)
        if target == d.get("id"):
            errors.append(f"{label}: supersedes autorreferencial")
            continue
        if target not in by_id:
            errors.append(f"{label}: supersedes '{target}' no existe")
            continue
        old_path, old = by_id[target]
        if old.get("kind") != d.get("kind"):
            errors.append(f"{label}: supersedes cambia de kind {old.get('kind')} → {d.get('kind')}")
        if d.get("status") == "verified":
            successors.setdefault(target, []).append(d["id"])
        old_created = str(old.get("created_at") or "")
        new_created = str(d.get("created_at") or "")
        if old_created and new_created and new_created < old_created:
            errors.append(f"{label}: created_at del sucesor anterior al del predecesor")
        seen, cur = {d.get("id")}, target
        for _ in range(len(by_id) + 1):
            node = by_id.get(cur)
            if node is None:
                break
            nxt = node[1].get("supersedes")
            if not nxt:
                break
            if nxt in seen:
                errors.append(f"{label}: ciclo en supersedes")
                break
            seen.add(nxt)
            cur = nxt
    for target, succ in successors.items():
        if len(succ) > 1:
            errors.append(f"supersedes: múltiples sucesores verificados para {target}: {succ}")
    for target, succ in successors.items():
        old = by_id[target][1]
        if old.get("status") != "verified":
            errors.append(f"supersedes: predecesor {target} no estaba verificado")


def check_ledger() -> None:
    if not LEDGER.exists():
        return
    documents = []
    for path in sorted(LEDGER.rglob("*.yaml")):
        data = load_yaml(path)
        if not isinstance(data, dict):
            continue
        documents.append((path, data))
        kind = data.get("kind", "sin_kind")
        counts[kind] = counts.get(kind, 0) + 1
        validate_schema(data, path)

    for path, data in documents:
        walk_evidence(data, data, rel(path), do_check=False)
    for path, data in documents:
        walk_evidence(data, data, rel(path), do_check=True)

    seen: set[str] = set()
    for path, data in documents:
        doc_id = data.get("id")
        if doc_id:
            if doc_id in seen:
                errors.append(f"{rel(path)}: id duplicado ({doc_id})")
            seen.add(doc_id)

    known_indicators = {d.get("id") for _, d in documents if d.get("kind") == "indicator"}
    for path, data in documents:
        check_references(data, rel(path), seen, known_indicators)
    check_supersedes(documents)


def check_mission() -> None:
    mission = load_yaml(ROOT / "config" / "mission.yaml")
    if not isinstance(mission, dict):
        return
    for err in validator_for("mission.schema.json").iter_errors(mission):
        loc = ".".join(str(p) for p in err.path) or "raíz"
        errors.append(f"config/mission.yaml: {loc}: {err.message}")
    sugerencias = mission.get("sugerencias") or {}
    if sugerencias.get("habilitado") and not sugerencias.get("url"):
        errors.append("config/mission.yaml: sugerencias habilitadas sin URL verificada")
    for block in mission.get("bloques") or []:
        if not isinstance(block, dict):
            continue
        ref = block.get("respaldo")
        if not isinstance(ref, dict):
            continue
        path = Path(str(ref.get("path", "")))
        target = ROOT / path
        if path.is_absolute() or ".." in path.parts or not target.is_file():
            errors.append(f"config/mission.yaml: respaldo de '{block.get('id')}' con path inválido")
            continue
        content = target.read_text(encoding="utf-8")
        if hashlib.sha256(content.encode("utf-8")).hexdigest() != ref.get("sha256"):
            errors.append(f"config/mission.yaml: sha256 de '{block.get('id')}' no coincide con {ref.get('path')}")
        if ref.get("quote") not in content:
            errors.append(f"config/mission.yaml: cita de '{block.get('id')}' no aparece en {ref.get('path')}")


def check_sources() -> None:
    required = ("official", "evidence_eligible", "tier", "publisher_actor_id",
                "official_hosts", "discovery", "document", "status", "verified_at")
    allowed_methods = {"api", "rss", "sitemap", "html_index", "manual_official"}
    for src in SOURCES.values():
        label = f"config/sources.yaml:{src.get('id')}"
        missing = [k for k in required if k not in src]
        if missing:
            errors.append(f"{label}: faltan campos {missing}")
            continue
        if src["status"] not in ("candidate", "verified"):
            errors.append(f"{label}: status inválido")
        if src["status"] == "verified" and not source_endpoint(src):
            errors.append(f"{label}: verificada sin discovery.endpoint")
        if src["status"] == "verified" and not src["verified_at"]:
            errors.append(f"{label}: verificada sin verified_at")
        discovery = src["discovery"]
        if not isinstance(discovery, dict) or discovery.get("method") not in allowed_methods:
            errors.append(f"{label}: discovery.method inválido")
        for field in ("parser", "pagination", "auth", "cost"):
            if field not in discovery:
                errors.append(f"{label}: discovery.{field} ausente")
        if not isinstance(src["document"], dict) or "url_allowlist" not in src["document"]:
            errors.append(f"{label}: document.url_allowlist ausente")
        if src["official"]:
            if src["tier"] != "primary" or src["evidence_eligible"] is not True:
                errors.append(f"{label}: fuente oficial declarada incorrectamente")
            if not src["official_hosts"]:
                errors.append(f"{label}: sin official_hosts")
            if src["publisher_actor_id"] not in ACTORS:
                errors.append(f"{label}: publisher_actor_id no existe en config/actors.yaml")
        else:
            if (src["tier"] != "secondary" or src["evidence_eligible"] is not False
                    or src.get("purpose") != "media_backlog"):
                errors.append(f"{label}: fuente no oficial debe ser backlog mediático")


def check_explainer() -> None:
    path = ROOT / "config" / "explainer.yaml"
    if not path.is_file():
        return
    cfg = load_yaml(path)
    if not isinstance(cfg, dict):
        return
    for err in validator_for("explainer.schema.json").iter_errors(cfg):
        loc = ".".join(str(p) for p in err.path) or "raíz"
        errors.append(f"config/explainer.yaml: {loc}: {err.message}")
    tax = load_yaml(ROOT / "config" / "taxonomy.yaml") or {}
    canonical = set(tax.get("temas") or [])
    ids = set()
    for tema in cfg.get("temas") or []:
        if not isinstance(tema, dict):
            continue
        tid = tema.get("id")
        if tid in ids:
            errors.append(f"config/explainer.yaml: tema duplicado {tid}")
        ids.add(tid)
        for topic in tema.get("topics") or []:
            if topic not in canonical:
                errors.append(f"config/explainer.yaml: tema {tid} usa '{topic}' fuera de la taxonomía canónica")
    programas = cfg.get("programas") or {}
    if programas.get("habilitado") and not programas.get("documentos"):
        errors.append("config/explainer.yaml: yuxtaposición habilitada sin documentos verificados")
    if programas.get("habilitado") and programas.get("orden") != sorted(programas.get("orden") or []):
        errors.append("config/explainer.yaml: el orden de partidos debe ser alfabético")
    for key in ("cumplido", "incumplido", "sin_datos"):
        if not (cfg.get("etiquetas_estado") or {}).get(key):
            errors.append(f"config/explainer.yaml: falta etiqueta neutra para {key}")


def check_corpus_meta() -> None:
    if not CORPUS.exists():
        return
    v = validator_for("snapshot.schema.json")
    for meta in CORPUS.rglob("*.meta.yaml"):
        data = load_yaml(meta)
        if not isinstance(data, dict):
            continue
        for err in v.iter_errors(data):
            loc = ".".join(str(p) for p in err.path) or "raíz"
            errors.append(f"{rel(meta)}: {loc}: {err.message}")
        content = Path(str(data.get("content_file", "")))
        if content.is_absolute() or ".." in content.parts:
            errors.append(f"{rel(meta)}: content_file debe ser relativo y estar en corpus/")
            continue
        raw = Path(str(data.get("raw_file") or content))
        p = resolve_object_file(meta, raw)
        if p is not None and hashlib.sha256(p.read_bytes()).hexdigest() != data.get("sha256"):
            errors.append(f"{rel(meta)}: hash del contenido no coincide con metadata")


def check_t0() -> None:
    gov = load_yaml(ROOT / "config" / "government.yaml") or {}
    government = gov.get("government") or {}
    for key in ("toma_de_posesion", "investidura"):
        anchor = government.get(key) or {}
        if not anchor.get("date"):
            continue
        label = f"config/government.yaml:{key}"
        if not anchor.get("source") or not anchor.get("highlight"):
            errors.append(f"{label}: fecha sin source/highlight")
            continue
        check_evidence(anchor["source"], anchor["highlight"], anchor.get("verification"), label, True)


def check_elections() -> None:
    path = ROOT / "config" / "elections.yaml"
    if not path.is_file():
        return
    cfg = load_yaml(path) or {}
    conv = cfg.get("convocatoria") or {}
    if not conv.get("fecha"):
        return
    label = "config/elections.yaml:convocatoria"
    if not conv.get("source") or not conv.get("highlight"):
        errors.append(f"{label}: fecha de votación sin source/highlight verificados")
        return
    meta = check_evidence(conv["source"], conv["highlight"], conv.get("verification"), label, True)
    if meta and meta.get("source_id") != "boe":
        errors.append(f"{label}: la convocatoria electoral debe proceder de un Real Decreto en el BOE")


def check_reports() -> None:
    if not REPORTS.exists():
        return
    marker = re.compile(r"\b(TODO|PENDIENTE|TBD|FIXME)\b")
    url_re = re.compile(r"https?://[^\s)\]>]+")
    for report in REPORTS.rglob("*.md"):
        for lineno, line in enumerate(report.read_text(encoding="utf-8").splitlines(), 1):
            if marker.search(line):
                errors.append(f"{rel(report)}:{lineno}: marcador sin resolver")
            for url in url_re.findall(line):
                if url not in verified_urls:
                    errors.append(f"{rel(report)}:{lineno}: URL no respaldada por un hecho verificado ({url})")


def check_public_data() -> None:
    if not PUBLIC_DATA.exists():
        return
    media = PUBLIC_DATA / "media.json"
    if media.is_file():
        try:
            records = json.loads(media.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"site/src/data/media.json: JSON inválido ({exc})")
            records = []
        for i, record in enumerate(records):
            if isinstance(record, dict) and record.get("evidencia") is not False:
                errors.append(f"site/src/data/media.json[{i}]: backlog marcado como evidencia")

    timeline = PUBLIC_DATA / "timeline.json"
    if timeline.is_file():
        try:
            dto = json.loads(timeline.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"site/src/data/timeline.json: JSON inválido ({exc})")
            dto = {}
        if isinstance(dto, dict):
            entries = dto.get("entradas") or []
            for i, entry in enumerate(entries):
                if not isinstance(entry, dict) or entry.get("estado") != "verificada":
                    errors.append(f"site/src/data/timeline.json:entradas[{i}]: entrada no verificada")
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(entry.get("fecha", ""))):
                    errors.append(f"site/src/data/timeline.json:entradas[{i}]: fecha incompleta o ausente")
            vot = dto.get("votacion")
            if vot is not None:
                if not isinstance(vot, dict) or vot.get("estado") != "verificada":
                    errors.append("site/src/data/timeline.json:votacion: convocatoria no verificada")

    for path in PUBLIC_DATA.glob("*.json"):
        if path.name in ("summary.json", "media.json", "mission.json", "explainer.json", "timeline.json", "actors.json", "parties.json", "proofs.json", "macro_atlas.json", "history_atlas.json", "votes_atlas.json", "compare_atlas.json"):
            continue
        try:
            records = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{rel(path)}: JSON inválido ({exc})")
            continue
        if not isinstance(records, list):
            continue
        for i, record in enumerate(records):
            if isinstance(record, dict) and record.get("status") != "verified":
                errors.append(f"{rel(path)}[{i}]: estado público no verificado ({record.get('status')})")


def check_readiness() -> None:
    def verified(kind: str) -> int:
        ids = set()
        if LEDGER.exists():
            for path in LEDGER.rglob("*.yaml"):
                data = load_yaml(path) or {}
                if (data.get("kind") == kind and data.get("status") == "verified"
                        and data.get("id")):
                    ids.add(data["id"])
        return len(ids)

    gov = (load_yaml(ROOT / "config" / "government.yaml") or {}).get("government") or {}
    if not (gov.get("toma_de_posesion") or {}).get("date"):
        errors.append("READINESS: T0 sin fecha verificada")
    official = [
        s for s in SOURCES.values()
        if s.get("tier") == "primary"
        and s.get("evidence_eligible", True) is True
        and s.get("purpose") != "media_backlog"
        and s.get("status") == "verified"
        and source_endpoint(s)
    ]
    if not official:
        errors.append("READINESS: ninguna fuente OFICIAL verificada con endpoint")
    if verified("baseline") == 0:
        errors.append("READINESS: ningún baseline verificado")
    if verified("claim") + verified("event") == 0:
        errors.append("READINESS: ningún hecho verificado")
    if verified("commitment") == 0:
        errors.append("READINESS: ningún compromiso con regla ejecutable verificado")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--readiness", action="store_true")
    args = ap.parse_args()

    check_ledger()
    check_mission()
    check_sources()
    check_explainer()
    check_corpus_meta()
    check_t0()
    check_elections()
    check_reports()
    check_public_data()
    if args.readiness:
        check_readiness()

    print("=== Validación de evidencia ===")
    for kind, n in sorted(counts.items()):
        print(f"  {kind}: {n}")
    print(f"  instantáneas: {len(list(CORPUS.rglob('*.meta.yaml'))) if CORPUS.exists() else 0}")
    print(f"  evidencia recorrida: {len(evidence_index)} (verificada: {len(verified_urls)})")
    for w in warnings:
        print(f"AVISO: {w}")
    for e in errors:
        print(f"ERROR: {e}", file=sys.stderr)
    if errors:
        print(f"\nFALLO: {len(errors)} error(es). El build NO puede continuar.", file=sys.stderr)
        return 1
    mode = "consistencia + preparación" if args.readiness else "consistencia"
    print(f"\nOK ({mode}): regla de evidencia cumplida.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
