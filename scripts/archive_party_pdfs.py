#!/usr/bin/env python3
"""Archiva el texto canónico de los PDFs oficiales de programas 29N en corpus/objects/.

Lee los PDFs oficiales en var/cache/pdfs/ (descargables con --fetch salvo Vox que exige
descarga manual por 403), extrae el texto verbatim página por página (PDFKit en macOS o
PyMuPDF en Linux) y escribe instantáneas inmutables en corpus/objects/<sha256>/ compatibles
con schema/snapshot.schema.json y scripts/validate.py sin subir binarios >50 MB a Git.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Faltan dependencias: python3 -m pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent.parent
PDF_DIR = ROOT / "var" / "cache" / "pdfs"
OBJECTS = ROOT / "corpus" / "objects"

PARTY_PDFS = [
    {
        "party": "pp",
        "pdf": "pp-2026.pdf",
        "source_id": "programa-pp-2026",
        "url": "https://programaelectoralpp.com/programa-electoral.pdf",
        "publisher": "Partido Popular",
        "title": "La Reconstrucción Nacional — Programa electoral del Partido Popular (29N 2026)",
        "release_date": "2026-11-15",
    },
    {
        "party": "psoe",
        "pdf": "psoe-2026.pdf",
        "source_id": "programa-psoe-2026",
        "url": "https://lafuerzadelagente.es/programa/PROGRAMA_PSOE_29N26.pdf",
        "publisher": "Partido Socialista Obrero Español",
        "title": "La fuerza de seguir avanzando — Programa electoral del PSOE (29N 2026)",
        "release_date": "2026-11-15",
    },
    {
        "party": "vox",
        "pdf": "vox-2026.pdf",
        "source_id": "programa-vox-2026",
        "url": "https://www.voxespana.es/wp-content/uploads/2026/11/Programa-completo-A5-1.pdf",
        "publisher": "Vox",
        "title": "Es sentido común — Programa electoral de Vox (29N 2026)",
        "release_date": "2026-11-15",
    },
    {
        "party": "frente-amplio",
        "pdf": "frente-amplio-2026.pdf",
        "source_id": "programa-frente-amplio-2026",
        "url": "https://frenteamplio.info/pdf/ProgramaFrenteAmplio.pdf",
        "publisher": "Frente Amplio",
        "title": "Programa electoral del Frente Amplio (29N 2026)",
        "release_date": "2026-11-15",
    },
    {
        "party": "erc",
        "pdf": "erc-2026.pdf",
        "source_id": "programa-erc-2026",
        "url": "https://esquerrarepublicana.cat/documents/e2026-programa.pdf",
        "publisher": "Esquerra Republicana de Catalunya",
        "title": "Pel país. Per la gent. Pel futur. — Programa electoral ERC (29N 2026)",
        "release_date": "2026-11-15",
    },
    {
        "party": "eh-bildu",
        "pdf": "eh-bildu-2026.pdf",
        "source_id": "programa-eh-bildu-2026",
        "url": "https://posibleegin.ehbildu.eus/wp-content/uploads/2026/11/PROGRAMA-CAS.pdf",
        "publisher": "Euskal Herria Bildu",
        "title": "Garantía y derechos — Programa electoral de EH Bildu (29N 2026)",
        "release_date": "2026-11-15",
    },
    {
        "party": "junts",
        "pdf": "junts-2026.pdf",
        "source_id": "programa-junts-2026",
        "url": "https://www.tualcentre.cat/app/uploads/2026/11/PROGRAMA-ELECTORAL_JUNTS_29N.pdf",
        "publisher": "Junts per Catalunya",
        "title": "Programa electoral 29N — Junts per Catalunya (2026)",
        "release_date": "2026-11-15",
    },
    {
        "party": "adelante-andalucia",
        "pdf": "adelante-andalucia-2026.pdf",
        "source_id": "programa-adelante-andalucia-2026",
        "url": "https://programa.adelanteandalucia.org/programa-29n-adelante-andalucia.pdf",
        "publisher": "Adelante Andalucía",
        "title": "Programa completo 29N — Adelante Andalucía (2026)",
        "release_date": "2026-11-15",
    },
    {
        "party": "compromis",
        "pdf": "compromis-2026.pdf",
        "source_id": "programa-compromis-2026",
        "url": "https://frontvalencia.org/programa-compromis-front-valencia.pdf",
        "publisher": "Compromís",
        "title": "Programa electoral 29N — Compromís: Front Valencià (2026)",
        "release_date": "2026-11-15",
    },
    {
        "party": "bng",
        "pdf": "bng-2026.pdf",
        "source_id": "programa-bng-2026",
        "url": "https://xerais2026.bng.gal/wp-content/uploads/2026/11/bng-xerais-2026-programa-electoral.pdf",
        "publisher": "Bloque Nacionalista Galego",
        "title": "Programa electoral 29N Xerais 2026 — BNG",
        "release_date": "2026-11-15",
    },
    {
        "party": "pnv",
        "pdf": "pnv-2026.pdf",
        "source_id": "programa-pnv-2026",
        "url": "https://www.eaj-pnv.eus/es/adjuntos-documentos/21765/pdf/programa-electoral-29n",
        "publisher": "Partido Nacionalista Vasco",
        "title": "Programa Elecciones Generales 2026 — EAJ-PNV",
        "release_date": "2026-11-15",
    },
    {
        "party": "cc",
        "pdf": "cc-2026.pdf",
        "source_id": "programa-cc-2026",
        "url": "https://coalicioncanaria.org/wp-content/uploads/2026/11/CCA-26-Programa_Electoral-29NOV.pdf",
        "publisher": "Coalición Canaria",
        "title": "Defiende Canarias — Programa electoral 29N de Coalición Canaria (2026)",
        "release_date": "2026-11-15",
    },
]


def extract_pages_text(pdf_path: Path) -> tuple[list[str], str]:
    try:
        import fitz  # type: ignore

        doc = fitz.open(str(pdf_path))
        pages = [doc[i].get_text("text") for i in range(len(doc))]
        doc.close()
        return pages, "pymupdf_text:v1"
    except ImportError:
        pass

    swift_code = r"""
import Foundation
import PDFKit
let path = CommandLine.arguments[1]
guard let doc = PDFDocument(url: URL(fileURLWithPath: path)) else { exit(1) }
var out: [String] = []
for i in 0..<doc.pageCount {
    out.append(doc.page(at: i)?.string ?? "")
}
let data = try! JSONSerialization.data(withJSONObject: out)
FileHandle.standardOutput.write(data)
"""
    r = subprocess.run(["swift", "-e", swift_code, str(pdf_path)], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"Error extrayendo texto de {pdf_path.name}:\n{r.stderr}")
    return json.loads(r.stdout), "pdfkit_text:v1"


def main() -> int:
    fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    index_out: dict[str, dict] = {}
    for spec in PARTY_PDFS:
        pdf_path = PDF_DIR / spec["pdf"]
        if not pdf_path.is_file():
            print(f"SKIP {spec['party']}: falta {pdf_path}")
            continue
        pdf_bytes = pdf_path.read_bytes()
        pdf_sha = hashlib.sha256(pdf_bytes).hexdigest()
        pages, parser_ver = extract_pages_text(pdf_path)

        chunks = []
        for idx, ptxt in enumerate(pages, 1):
            clean = ptxt.replace("\r\n", "\n").replace("\r", "\n").replace("\ufffc", "")
            chunks.append(f"=== PÁGINA {idx} ===\n{clean.strip()}")
        canonical = "\n\n".join(chunks).strip() + "\n"
        text_bytes = canonical.encode("utf-8")
        sha = hashlib.sha256(text_bytes).hexdigest()

        obj_dir = OBJECTS / sha
        meta_path = obj_dir / f"{sha}.meta.yaml"
        text_path = obj_dir / "text"
        if not obj_dir.exists():
            obj_dir.mkdir(parents=True, exist_ok=True)
            text_path.write_bytes(text_bytes)
            host = urllib.parse.urlsplit(spec["url"]).hostname or ""
            meta = {
                "schema_version": 1,
                "id": sha,
                "url": spec["url"],
                "final_url": spec["url"],
                "host": host,
                "title": spec["title"],
                "publisher": spec["publisher"],
                "tier": "primary",
                "fetched_at": fetched_at,
                "sha256": sha,
                "text_sha256": sha,
                "pdf_sha256": pdf_sha,
                "pdf_bytes": len(pdf_bytes),
                "pdf_pages": len(pages),
                "content_file": "text",
                "raw_file": "text",
                "content_type": "application/pdf",
                "source_id": spec["source_id"],
                "parser_version": parser_ver,
                "run_id": "2026-12-02-party-pdfs-v1",
                "bead_id": "espana2030-aw3.16",
                "release_date": spec["release_date"],
                "notes": (
                    f"Texto canónico extraído página a página del PDF oficial ({spec['pdf']}, "
                    f"{len(pages)} págs., pdf_sha256={pdf_sha})."
                ),
            }
            meta_path.write_text(yaml.safe_dump(meta, sort_keys=False, allow_unicode=True), encoding="utf-8")
            state = "CREATED"
        else:
            state = "EXISTS"

        index_out[spec["party"]] = {
            "sha256": sha,
            "pdf_sha256": pdf_sha,
            "pages": len(pages),
            "chars": len(canonical),
            "snapshot": f"corpus/objects/{sha}/{sha}.meta.yaml",
            "url": spec["url"],
            "publisher": spec["publisher"],
            "source_id": spec["source_id"],
            "pdf": spec["pdf"],
        }
        print(f"{state:7s} {spec['party']:18s} pages={len(pages):3d} text={len(text_bytes)//1024:4d}KB sha={sha[:12]} pdf_sha={pdf_sha[:12]}")

    cache_manifest = ROOT / "var" / "cache" / "party_pdf_snapshots.json"
    cache_manifest.parent.mkdir(parents=True, exist_ok=True)
    cache_manifest.write_text(json.dumps(index_out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nEscrito mapa local en {cache_manifest} ({len(index_out)} partidos)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
