#!/usr/bin/env python3
"""Genera recortes visuales verificados con resaltado sobre los PDF oficiales.

Multiplataforma (Linux/Docker/servidor y macOS):
  - Backend preferido (Linux y macOS): PyMuPDF (`pip install -r requirements-proofs.txt`)
  - Backend de respaldo en macOS sin pip extra: Swift + PDFKit (`scripts/render_proofs.swift`)

Uso:
  python3 scripts/build_proofs.py           # usa PDFs ya cacheados en var/cache/pdfs/
  python3 scripts/build_proofs.py --fetch   # descarga primero los PDFs oficiales que falten

Escribe:
  - `site/public/proofs/<id>.jpg` (recorte con resaltado dorado sobre el PDF real)
  - `site/public/proofs/manifest.json` (versionado junto a los recortes)
  - `site/src/data/proofs.json` (copia consumida por Astro)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import urllib.request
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
    trimmed = re.split(r"\s+\d{1,3}\s+\d{1,3}\.\s+", clean)[0].strip()
    sentences = [s.strip() for s in re.split(r"(?<=[.;])\s+", trimmed) if len(s.strip()) >= 18]
    if sentences:
        out.append(sentences[0][:260])
        if len(sentences[0]) > 140:
            out.append(sentences[0][:140])
    out.append(trimmed[:220])
    out.append(trimmed[:110])
    no_num = re.sub(r"^\d{1,3}\.\s+", "", trimmed)
    if no_num != trimmed:
        out.append(no_num[:120])
        out.append(no_num[:65])
    words = no_num.split()
    for n in (10, 7, 5):
        if len(words) >= n:
            out.append(" ".join(words[:n]))
    seen: set[str] = set()
    uniq: list[str] = []
    for q in out:
        q = q.strip(" .,;:")
        if len(q) >= 12 and q.lower() not in seen:
            seen.add(q.lower())
            uniq.append(q)
    return uniq


def fetch_missing_pdfs() -> None:
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    for fname, url in PDF_URLS.items():
        dest = PDF_DIR / fname
        if dest.is_file() and dest.stat().st_size > 0:
            continue
        req = urllib.request.Request(url, headers={"User-Agent": "espana2030-monitor/0.1 (+https://comovaelpais.es)"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            dest.write_bytes(resp.read())
        print(f"Descargado {fname} ({dest.stat().st_size // 1024} KB)")


def render_with_pymupdf(jobs: list[dict]) -> list[dict]:
    import fitz  # type: ignore

    doc_cache: dict[str, fitz.Document] = {}
    results: list[dict] = []

    for job in jobs:
        pdf_path = job["pdf"]
        doc = doc_cache.get(pdf_path)
        if doc is None:
            try:
                doc = fitz.open(pdf_path)
                doc_cache[pdf_path] = doc
            except Exception as exc:
                results.append({"id": job["id"], "ok": False, "error": f"No se pudo abrir PDF: {exc}"})
                continue

        hint = job.get("page_hint")
        page_order = list(range(len(doc)))
        if isinstance(hint, int) and 1 <= hint <= len(doc):
            nearby = [p for p in range(max(0, hint - 3), min(len(doc), hint + 2))]
            rest = [p for p in page_order if p not in nearby]
            page_order = nearby + rest

        matched_page = None
        matched_rects = None
        matched_query = None

        for raw_q in job["queries"]:
            q = re.sub(r"\s+", " ", raw_q).strip()
            if len(q) < 8:
                continue
            for pidx in page_order:
                page = doc[pidx]
                rects = page.search_for(q)
                if rects:
                    matched_page = pidx
                    matched_rects = rects
                    matched_query = q
                    break
            if matched_page is not None:
                break

        if matched_page is None or not matched_rects:
            results.append({"id": job["id"], "ok": False, "error": "Text not found in PDF"})
            continue

        page = doc[matched_page]
        pr = page.rect  # PyMuPDF origin: top-left (y increases downward)
        union = fitz.Rect(matched_rects[0])
        for r in matched_rects[1:]:
            union |= r

        pad_top, pad_bottom = 115.0, 105.0
        min_h, max_h = 250.0, 460.0
        y0 = max(pr.y0 + 18.0, union.y0 - pad_top)
        y1 = min(pr.y1 - 18.0, union.y1 + pad_bottom)
        if y1 - y0 < min_h:
            extra = (min_h - (y1 - y0)) / 2.0
            y0 = max(pr.y0 + 18.0, y0 - extra)
            y1 = min(pr.y1 - 18.0, y1 + extra)
        if y1 - y0 > max_h:
            y0 = max(pr.y0 + 18.0, union.y0 - 85.0)
            y1 = min(pr.y1 - 18.0, y0 + max_h)

        margin_x = min(28.0, pr.width * 0.045)
        x0 = max(pr.x0, min(pr.x0 + margin_x, union.x0 - 24.0))
        x1 = min(pr.x1, max(pr.x1 - margin_x, union.x1 + 24.0))
        clip = fitz.Rect(x0, y0, x1, y1)

        # Draw translucent butter-gold highlighter annotations temporarily, render, then remove
        annots = []
        for r in matched_rects:
            padded = fitz.Rect(r.x0 - 2.0, r.y0 - 1.2, r.x1 + 2.0, r.y1 + 1.2)
            a = page.add_highlight_annot(padded)
            a.set_colors(stroke=(0.96, 0.80, 0.34))
            a.set_opacity(0.72)
            a.update()
            annots.append(a)

        pix = page.get_pixmap(matrix=fitz.Matrix(1.6, 1.6), clip=clip, alpha=False)
        out_path = Path(job["out"])
        out_path.parent.mkdir(parents=True, exist_ok=True)
        pix.save(str(out_path), jpg_quality=82)

        for a in annots:
            page.delete_annot(a)

        results.append({
            "id": job["id"],
            "ok": True,
            "page": matched_page + 1,
            "width": pix.width,
            "height": pix.height,
            "matched": matched_query,
        })

    for doc in doc_cache.values():
        doc.close()
    return results


def render_with_swift(jobs: list[dict]) -> list[dict]:
    SWIFT_BIN.parent.mkdir(parents=True, exist_ok=True)
    if not (SWIFT_BIN.is_file() and SWIFT_BIN.stat().st_mtime >= SWIFT_SRC.stat().st_mtime):
        r = subprocess.run(["swiftc", "-O", str(SWIFT_SRC), "-o", str(SWIFT_BIN)], capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit(f"Error compilando render_proofs.swift:\n{r.stderr}")
    jobs_file = ROOT / "var" / "cache" / "proof_jobs.json"
    jobs_file.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")
    r = subprocess.run([str(SWIFT_BIN), str(jobs_file)], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"Error ejecutando render_proofs:\n{r.stderr}")
    return json.loads(r.stdout)


def select_backend(forced: str | None) -> str:
    if forced in ("pymupdf", "swift"):
        return forced
    try:
        import fitz  # noqa: F401
        return "pymupdf"
    except ImportError:
        pass
    if sys.platform == "darwin" and shutil.which("swiftc") and SWIFT_SRC.is_file():
        return "swift"
    sys.exit(
        "No hay motor de renderizado PDF disponible.\n"
        "En Linux/servidor instala: python3 -m pip install -r requirements-proofs.txt\n"
        "(En macOS también funciona sin instalar nada mediante swiftc/PDFKit.)"
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="Generar recortes visuales PDF resaltados (Linux/macOS).")
    ap.add_argument("--fetch", action="store_true", help="Descargar PDFs oficiales faltantes a var/cache/pdfs/")
    ap.add_argument("--backend", choices=["pymupdf", "swift"], default=None, help="Forzar motor de renderizado")
    args = ap.parse_args()

    if args.fetch:
        fetch_missing_pdfs()

    backend = select_backend(args.backend)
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

        m_boe = re.search(r"id=(BOE-A-\d{4}-\d+)", url)
        if m_boe:
            cand = f"{m_boe.group(1)}.pdf"
            if (PDF_DIR / cand).is_file():
                pdf_name = cand
                page_hint = 1
                queries = split_queries(quote)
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

    results = render_with_pymupdf(jobs) if backend == "pymupdf" else render_with_swift(jobs)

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
    print(f"[{backend}] Generados {ok_count}/{len(jobs)} recortes visuales en site/public/proofs/ ({len(miss)} sin localizar)")
    for m in miss[:15]:
        print("  MISS:", m)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
