#!/usr/bin/env python3
"""Genera recortes visuales verificados con resaltado sobre los PDF oficiales.

Lee únicamente los registros `verified` de `ledger/` y los PDF oficiales en
`var/cache/pdfs/`, invoca el binario nativo Swift PDFKit (`render_proofs.swift`)
y escribe:
  - `site/public/proofs/<id>.jpg` (recorte Retina 2x con resaltado dorado)
  - `site/src/data/proofs.json` (metadatos: imagen, página, pdf_url, pdf_sha256)
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Faltan dependencias: python3 -m pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent.parent
PDF_DIR = ROOT / "var" / "cache" / "pdfs"
PROOFS_DIR = ROOT / "site" / "public" / "proofs"
MANIFEST_OUT = ROOT / "site" / "src" / "data" / "proofs.json"
SWIFT_SRC = ROOT / "scripts" / "render_proofs.swift"
SWIFT_BIN = ROOT / "var" / "cache" / "render_proofs"

PP_SHA = "a8711ba05ffdb5519132a0ad291379c676dcedcbcea18bb270a3a5807510188c"

PDF_URLS = {
    "BOE-A-2026-25185.pdf": "https://www.boe.es/boe/dias/2026/12/01/pdfs/BOE-A-2026-25185.pdf",
    "BOE-A-2026-25083.pdf": "https://www.boe.es/boe/dias/2026/11/30/pdfs/BOE-A-2026-25083.pdf",
    "BOE-A-2026-25082.pdf": "https://www.boe.es/boe/dias/2026/11/30/pdfs/BOE-A-2026-25082.pdf",
    "pp-2026.pdf": "https://programaelectoralpp.com/programa-electoral.pdf",
    "psoe-2026.pdf": "https://lafuerzadelagente.es/programa/PROGRAMA_PSOE_29N26.pdf",
}


def load_pp_programme_lookup() -> dict[str, dict]:
    p = ROOT / "corpus" / "objects" / PP_SHA / "text"
    if not p.is_file():
        return {}
    txt = p.read_text(encoding="utf-8")
    idx = txt.find('{"source":')
    if idx < 0:
        return {}
    data, _ = json.JSONDecoder().raw_decode(txt[idx:])
    out = {}
    for i, meas in enumerate(data.get("measures") or [], 1):
        slug = re.sub(r"[^a-z0-9]+", "-", meas["id"].lower()).strip("-")
        cid = f"2026-11-pp-{i:02d}-{slug}"
        out[cid] = meas
    return out


def split_queries(text: str) -> list[str]:
    clean = re.sub(r"\s+", " ", (text or "")).strip()
    if not clean:
        return []
    out: list[str] = []
    # Strip trailing merged measure numbers from PSOE scraped snippets (e.g. " 38 38. Movilizar...")
    trimmed = re.split(r"\s+\d{1,3}\s+\d{1,3}\.\s+", clean)[0].strip()
    # Keep full first sentence (up to 260 chars) so multi-line sentences highlight completely
    sentences = [s.strip() for s in re.split(r"(?<=[.;])\s+", trimmed) if len(s.strip()) >= 18]
    if sentences:
        out.append(sentences[0][:260])
        if len(sentences[0]) > 140:
            out.append(sentences[0][:140])
    out.append(trimmed[:220])
    out.append(trimmed[:110])
    # Also strip leading measure number like "37. "
    no_num = re.sub(r"^\d{1,3}\.\s+", "", trimmed)
    if no_num != trimmed:
        out.append(no_num[:120])
        out.append(no_num[:65])
    # Shorter reliable prefixes (helps when PDF hyphenates across lines)
    words = no_num.split()
    for n in (10, 7, 5):
        if len(words) >= n:
            out.append(" ".join(words[:n]))
    # Deduplicate preserving order
    seen: set[str] = set()
    uniq: list[str] = []
    for q in out:
        q = q.strip(" .,;:")
        if len(q) >= 12 and q.lower() not in seen:
            seen.add(q.lower())
            uniq.append(q)
    return uniq


def compile_swift() -> None:
    SWIFT_BIN.parent.mkdir(parents=True, exist_ok=True)
    if SWIFT_BIN.is_file() and SWIFT_BIN.stat().st_mtime >= SWIFT_SRC.stat().st_mtime:
        return
    r = subprocess.run(
        ["swiftc", "-O", str(SWIFT_SRC), "-o", str(SWIFT_BIN)],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        sys.exit(f"Error compilando render_proofs.swift:\n{r.stderr}")


def main() -> int:
    compile_swift()
    pp_lookup = load_pp_programme_lookup()
    PROOFS_DIR.mkdir(parents=True, exist_ok=True)

    pdf_hashes: dict[str, str] = {}
    for fname in PDF_URLS:
        p = PDF_DIR / fname
        if p.is_file():
            pdf_hashes[fname] = hashlib.sha256(p.read_bytes()).hexdigest()

    jobs: list[dict] = []
    meta_by_id: dict[str, dict] = {}

    for path in sorted((ROOT / "ledger").rglob("*.yaml")):
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(doc, dict) or doc.get("status") != "verified":
            continue
        rid = doc.get("id")
        if not rid:
            continue
        url = str((doc.get("source") or {}).get("url") or "")
        quote = str((doc.get("highlight") or {}).get("quote") or "")

        pdf_name: str | None = None
        page_hint: int | None = None
        queries: list[str] = []

        # BOE documents
        m_boe = re.search(r"id=(BOE-A-\d{4}-\d+)", url)
        if m_boe:
            cand = f"{m_boe.group(1)}.pdf"
            if (PDF_DIR / cand).is_file():
                pdf_name = cand
                page_hint = 1
                queries = split_queries(quote)

        # PP 29N programme commitments
        elif "programaelectoralpp.com" in url and (PDF_DIR / "pp-2026.pdf").is_file():
            pdf_name = "pp-2026.pdf"
            meas = pp_lookup.get(rid) or {}
            src_info = meas.get("source") or {}
            page_hint = src_info.get("pdfPage") or src_info.get("page")
            pt = meas.get("programmeText") or []
            if isinstance(pt, list) and pt:
                first_pt = pt[0]
                if isinstance(first_pt, dict):
                    if first_pt.get("pdfPage"):
                        page_hint = first_pt["pdfPage"]
                    if first_pt.get("heading"):
                        queries.extend(split_queries(str(first_pt["heading"])))
                    if first_pt.get("body"):
                        queries.extend(split_queries(str(first_pt["body"])))
            queries.extend(split_queries(quote))
            if meas.get("label"):
                queries.extend(split_queries(str(meas["label"])))

        # PSOE 29N programme commitments
        elif "lafuerzadelagente.es" in url and (PDF_DIR / "psoe-2026.pdf").is_file():
            pdf_name = "psoe-2026.pdf"
            queries = split_queries(quote)

        if not pdf_name or not queries:
            continue

        out_file = PROOFS_DIR / f"{rid}.jpg"
        jobs.append({
            "id": rid,
            "pdf": str(PDF_DIR / pdf_name),
            "page_hint": int(page_hint) if isinstance(page_hint, int) else None,
            "queries": queries,
            "out": str(out_file),
        })
        meta_by_id[rid] = {
            "image": f"/proofs/{rid}.jpg",
            "pdf_url": PDF_URLS.get(pdf_name, url),
            "pdf_sha256": pdf_hashes.get(pdf_name, ""),
            "pdf_file": pdf_name,
        }

    jobs_file = ROOT / "var" / "cache" / "proof_jobs.json"
    jobs_file.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")

    r = subprocess.run([str(SWIFT_BIN), str(jobs_file)], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"Error ejecutando render_proofs:\n{r.stderr}")

    results = json.loads(r.stdout)
    manifest: dict[str, dict] = {}
    ok_count = 0
    miss: list[str] = []
    for res in results:
        rid = res["id"]
        if res.get("ok"):
            ok_count += 1
            entry = dict(meta_by_id[rid])
            entry["page"] = res.get("page")
            entry["width"] = res.get("width")
            entry["height"] = res.get("height")
            entry["matched"] = res.get("matched")
            manifest[rid] = entry
        else:
            miss.append(f"{rid}: {res.get('error')}")

    MANIFEST_OUT.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_OUT.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (PROOFS_DIR / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Generados {ok_count}/{len(jobs)} recortes visuales en site/public/proofs/ ({len(miss)} sin localizar)")
    for m in miss[:15]:
        print("  MISS:", m)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
