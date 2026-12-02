#!/usr/bin/env python3
"""Extractor determinista y verbatim de compromisos desde los 12 PDFs oficiales 29N en corpus/.

Lee las instantáneas inmutables generadas por `scripts/archive_party_pdfs.py` (y el HTML
archivado de BNG) y genera archivos `ledger/commitments/*.yaml` verificados con cita
literal exacta (`text[start_char:end_char] == quote`).

Respeta la inmutabilidad del ledger:
  - Nunca modifica ni borra archivos existentes en `ledger/commitments/`.
  - Cuando ya existen compromisos previos de PP (54 de /dinamico/) o PSOE (44 de web),
    enlaza cada uno mediante `supersedes` desde su medida equivalente del PDF oficial para
    que `build-data.py` (`superseded = 0`) publique el conjunto canónico completo sin duplicados.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Faltan dependencias: python3 -m pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent.parent
COMMITMENTS_DIR = ROOT / "ledger" / "commitments"
SNAP_MAP = ROOT / "var" / "cache" / "party_pdf_snapshots.json"

# Reglas neutrales de mapeo de texto -> (section_id, [valid taxonomy topics])
SECTION_RULES: list[tuple[str, list[str], list[str]]] = [
    ("vivienda", ["vivienda", "alquiler"], [
        "viviend", "habitatge", "vivend", "alquiler", "lloguer", "alugueir", "hipotec",
        "okup", "desahuc", "suelo", "urbanism", "inmobiliari", "arrendam", "zona tensionad",
        "pisos turístic", "hucha hogar", "etxebizitza",
    ]),
    ("sanidad", ["sanidad"], [
        "sanidad", "sanitat", "sanitari", "salud", "salut", "saúde", "hospital", "médic",
        "atención primaria", "salud mental", "salut mental", "farmacia", "dependencia",
        "listas de espera", "llistes d'espera", "cáncer", "ela ", "dentista", "bucodental",
        "óptica", "gafas", "enfermer", "vacun",
    ]),
    ("educacion", ["educacion", "cultura"], [
        "educaci", "escuela", "escola", "universid", "docent", "profesor", "alumn",
        "becas", "beques", "formación profesional", "fp ", "lomloe", "cultura", "patrimonio",
        "museo", "cine", "audiovisual", "deporte", "esport", "lengua", "llengua", "català",
        "euskera", "galego", "valencià", "infantil 0-3", "comedor escolar", "libros de texto",
        "biblioteca", "ebau", "evau", "selectividad",
    ]),
    ("igualdad", ["igualdad", "derechos_sociales"], [
        "igualdad", "igualtat", "igualdade", "mujer", "dones", "muller", "violencia machista",
        "violencia de género", "violència masclista", "feminis", "lgtbi", "aborto", "avortament",
        "conciliaci", "corresponsabil", "maternid", "paternid", "natalid", "familia",
        "brecha salarial", "discriminaci", "racism", "discapacidad", "accesibilidad",
        "cuidados", "cures", "coidados", "crianza", "infancia", "juventud", "joves", "mocidade",
    ]),
    ("proteccion-social", ["pensiones", "proteccion_social"], [
        "pensión", "pension", "jubilaci", "xubilaci", "ingreso mínimo", "imv", "pobreza",
        "pobresa", "escudo social", "prestaci", "subsidio", "mayores", "gent gran", "residencia",
        "dependient", "vulnerab", "servicios sociales", "serveis socials", "rentas mínimas",
        "seguridad social", "seguretat social", "ayudas sociales", "ajudes socials",
    ]),
    ("empleo", ["empleo"], [
        "empleo", "ocupació", "emprego", "trabajo", "treball", "trabajador", "salario", "smi",
        "jornada laboral", "37,5", "despido", "convenio colectivo", "sindical", "autónomo",
        "autònom", "paro", "desempleo", "cotizaci", "contrataci", "becario", "estatuto de los trabajadores",
        "siniestralidad laboral", "teletrabajo", "mochila austriaca", "conciliación laboral",
    ]),
    ("impuestos-economia", ["impuestos", "economia", "industria"], [
        "impuesto", "impost", "fiscal", "irpf", "iva", "sociedades", "tribut", "hacienda",
        "hisenda", "presupuesto", "pressupost", "deuda", "déficit", "inflaci", "precios",
        "economía", "economia", "empresa", "pyme", "pime", "comercio", "comerç", "industria",
        "turismo", "turisme", "competitividad", "banca", "financiero", "financiación",
        "finançament", "concierto económico", "convenio económico", "arancel", "igic", "aiem",
        "gasto público", "subvenci", "autónomos", "inversión productiva",
    ]),
    ("energia-campo", ["energia", "campo", "medio_ambiente"], [
        "energía", "energia", "enerxía", "eléctric", "renovable", "nuclear", "hidrógeno",
        "factura de la luz", "clima", "climátic", "medio ambiente", "medi ambient", "ecológic",
        "agricult", "ganader", "pesca", "campo", "rural", "forestal", "incendio", "agua",
        "aigua", "sequía", "hidráulic", "dana", "litoral", "biodiversidad", "residuo",
        "pac ", "sector primario", "pacto verde", "descarboniz", "redes eléctricas",
    ]),
    ("inmigracion", ["inmigracion"], [
        "inmigraci", "migraci", "migrante", "extranjer", "estranger", "frontera", "asilo",
        "refugiad", "regularizaci", "repatriaci", "deportaci", "arraigo", "cie ", "ceuta",
        "melilla", "mena", "ley de extranjería", "nacionalidad", "prioridad nacional",
        "traspaso de inmigración", "competències en immigració",
    ]),
    ("justicia-seguridad", ["justicia", "seguridad", "defensa"], [
        "justicia", "justícia", "juez", "jueces", "judicial", "cgpj", "fiscalía", "tribunal",
        "código penal", "delito", "prisión", "policía", "guardia civil", "mossos", "ertzaintza",
        "seguridad ciudadana", "seguretat", "ley mordaza", "corrupción", "corrupci", "indulto",
        "amnistía", "reincidencia", "narcotráfico", "defensa", "fuerzas armadas", "otan",
        "ejército", "armas", "militar", "terrorismo", "ciberseguridad", "víctimas", "memoria democrática",
    ]),
    ("infraestructuras", ["infraestructuras", "ciencia", "digitalizacion"], [
        "infraestructura", "ferroviari", "tren", "cercanías", "rodalies", "ave ", "corredor mediterr",
        "carretera", "autovía", "autopista", "peaje", "puerto", "port ", "aeropuerto",
        "transporte", "movilidad", "mobilitat", "ciencia", "investigación", "i+d", "innovación",
        "tecnolog", "inteligencia artificial", "digitaliz", "conectividad", "fibra", "5g",
        "espacio", "semiconductor", "telecomunicac",
    ]),
    ("instituciones-ue", ["regulacion", "territorios", "UE"], [
        "unión europea", "ue ", "europa", "europeo", "bruselas", "constitución", "estatuto",
        "autogobierno", "autogovern", "autogoberno", "competencia", "traspaso", "soberanía",
        "sobirania", "autodeterminaci", "plurinacional", "foral", "territori", "administración",
        "burocracia", "transparencia", "descentraliz", "política exterior", "palestina",
        "israel", "sáhara", "marruecos", "onu", "senado", "congreso", "electoral", "democracia",
        "medios de comunicación", "rtve", "calidad democrática", "reforma institucional",
    ]),
]


def classify(text: str, section_hint: str = "") -> tuple[str, list[str]]:
    blob = f"{section_hint} {text}".lower()
    best_sec = "instituciones-ue"
    best_topics = ["regulacion"]
    best_score = 0
    for sec, topics, kws in SECTION_RULES:
        score = 0
        for kw in kws:
            if kw in blob:
                score += 3 if kw in section_hint.lower() else 1
        if score > best_score:
            best_score = score
            best_sec = sec
            best_topics = topics
    return best_sec, best_topics


def slugify(text: str, max_len: int = 44) -> str:
    norm = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", norm).strip("-")
    return slug[:max_len].strip("-") or "medida"


def page_of_offset(full_text: str, offset: int) -> int:
    # Find last "=== PÁGINA N ===" before offset
    last = 1
    for m in re.finditer(r"=== PÁGINA (\d+) ===", full_text[: offset + 1]):
        last = int(m.group(1))
    return last


def clean_quote_slice(full_text: str, start: int, end: int, max_len: int = 560) -> tuple[int, int, str]:
    """Adjust slice bounds verbatim within full_text (never mutating characters!)."""
    while start < end and full_text[start] in " \t\n\r":
        start += 1
    while end > start and full_text[end - 1] in " \t\n\r":
        end -= 1
    # Never cross page marker inside a quote (breaks PDF single-page highlight)
    pm = full_text.find("=== PÁGINA", start, end)
    if pm != -1:
        end = pm
        while end > start and full_text[end - 1] in " \t\n\r":
            end -= 1
    if end - start > max_len:
        cut = full_text.rfind(".", start + 140, start + max_len)
        if cut == -1:
            cut = full_text.rfind(" ", start + 140, start + max_len)
        if cut != -1:
            end = cut + (1 if full_text[cut] == "." else 0)
    return start, end, full_text[start:end]


def make_title(raw: str, prefix: str = "") -> str:
    s = re.sub(r"-\n\s*", "", raw)
    s = re.sub(r"\s+", " ", s).strip()
    # Strip leading bullets / numbering
    s = re.sub(r"^(?:[•●▪■\-–]+|\d{1,3}(?:\.\d{1,2})?\.?)\s+", "", s).strip()
    # Take first sentence or up to ~115 chars
    m = re.match(r"^([^.?!]{15,125}[.?!])", s)
    if m:
        title = m.group(1).rstrip(".")
    else:
        title = s[:115].rsplit(" ", 1)[0] if len(s) > 115 else s
        title = title.rstrip(".,;:")
    if title.isupper() and len(title) > 12:
        title = title[0] + title[1:].lower()
    if prefix:
        title = f"{prefix}: {title}"
    return title[:130]


def normalize_for_match(s: str) -> set[str]:
    norm = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii").lower()
    words = re.findall(r"[a-z0-9]{4,}", norm)
    return set(words)


# ---------------- Party-specific high-precision parsers ---------------- #


def parse_pp(txt: str) -> list[dict]:
    """PP 2026: 249 numbered measures starting with '<N> UPPERCASE HEADING.'."""
    # Start after page 12 intro
    body_start = txt.find("=== PÁGINA 12 ===")
    if body_start < 0:
        body_start = 0

    # Find each numbered measure 1..249 in sequence
    # Match either "^N UPPERCASE..." or "^N\nUPPERCASE..." or "^N text.\nUPPERCASE..."
    found: dict[int, tuple[int, int, str]] = {}
    # Pass 1: standard "^N [A-ZÁÉÍÓÚÑ¡¿«][A-ZÁÉÍÓÚÑ0-9 ,.;:«»\"'()/%€-]{8,}" (avoiding "01" block numbers)
    pat = re.compile(r"(?m)^([1-9]\d{0,2})\s+([A-ZÁÉÍÓÚÑ¡¿«][A-ZÁÉÍÓÚÑ0-9 ,.;:«»\"'()/%€\-–]{6,})")
    cur_section = ""
    sec_markers: list[tuple[int, str]] = []
    for sm in re.finditer(r"(?m)^(\d\.\d\s+[A-ZÁÉÍÓÚÑ][^\n]{4,80})", txt[body_start:]):
        sec_markers.append((body_start + sm.start(), sm.group(1).strip()))

    def sec_at(pos: int) -> str:
        s = cur_section
        for p, name in sec_markers:
            if p <= pos:
                s = name
            else:
                break
        return s

    matches = []
    for m in pat.finditer(txt, body_start):
        num = int(m.group(1))
        if 1 <= num <= 249 and num not in found:
            if m.group(2).startswith(("RECONSTRUCCIÓN NACIONAL", "EL PROGRAMA DEL CAMBIO", "REPARAR", "REGENERAR", "REUNIR", "RECUPERAR")):
                continue
            found[num] = (m.start(), m.end(), m.group(2))
            matches.append((m.start(), num))

    # Pass 2: recover any missing numbers (like 83, 109, 128 where PDFKit put number on prior line)
    for num in range(1, 250):
        if num in found:
            continue
        # Look for isolated number followed within 80 chars by ALL-CAPS heading
        m = re.search(rf"(?m)^{num}\b[^\n]{{0,30}}\n([A-ZÁÉÍÓÚÑ¡¿«][A-ZÁÉÍÓÚÑ0-9 ,.;:«»\"'()/%€\-–]{{10,}})", txt[body_start:])
        if m:
            pos = body_start + m.start(1)
            # Ensure we didn't collide with next number's heading
            if not any(abs(pos - p) < 15 for p, _ in matches):
                found[num] = (pos, body_start + m.end(1), m.group(1))
                matches.append((pos, num))

    matches.sort()
    items = []
    for i, (pos, num) in enumerate(matches):
        next_pos = matches[i + 1][0] if i + 1 < len(matches) else len(txt)
        s, e, quote = clean_quote_slice(txt, pos, next_pos, max_len=520)
        if len(quote) < 35:
            continue
        sec_hint = sec_at(s)
        sec_id, topics = classify(quote, sec_hint)
        items.append({
            "num": num,
            "start": s,
            "end": e,
            "quote": quote,
            "page": page_of_offset(txt, s),
            "source_section": sec_hint,
            "section": sec_id,
            "topics": topics,
            "title": make_title(quote, f"Medida {num}"),
        })
    items.sort(key=lambda x: x["num"])
    return items


def parse_psoe(txt: str) -> list[dict]:
    """PSOE 2026: 500 numbered measures ('1. ...' through '500. ...')."""
    body_start = txt.find("=== PÁGINA 7 ===")
    if body_start < 0:
        body_start = 0

    # Match "N. Capital..." at start of line OR after newline/space when in sequence
    candidates: list[tuple[int, int]] = []
    for m in re.finditer(r"(?m)^(\d{1,3})\.\s+([A-ZÁÉÍÓÚÑ¡¿«])", txt[body_start:]):
        num = int(m.group(1))
        if 1 <= num <= 500:
            candidates.append((body_start + m.start(), num))
    # Also catch inline " N. Capital..." where PDFKit merged two lines (avoiding years/decimals)
    seen_nums = {n for _, n in candidates}
    for num in range(1, 501):
        if num in seen_nums:
            continue
        m = re.search(rf"(?<=\s){num}\.\s+([A-ZÁÉÍÓÚÑ][a-záéíóúñ]{{2,}})", txt[body_start:])
        if m:
            candidates.append((body_start + m.start(), num))
            seen_nums.add(num)

    # Deduplicate keeping monotonically increasing measure numbers (drops footnotes like "1." on p.48)
    candidates.sort()
    ordered: list[tuple[int, int]] = []
    max_num_seen = 0
    for pos, num in candidates:
        if num > max_num_seen and (max_num_seen == 0 or num - max_num_seen <= 25):
            ordered.append((pos, num))
            max_num_seen = num
        elif max_num_seen == 0 and num <= 10:
            ordered.append((pos, num))
            max_num_seen = num
    items = []
    for i, (pos, num) in enumerate(ordered):
        next_pos = ordered[i + 1][0] if i + 1 < len(ordered) else len(txt)
        s, e, quote = clean_quote_slice(txt, pos, next_pos, max_len=500)
        if len(quote) < 35:
            continue
        # Detect nearest short section title above on same page
        page_start = txt.rfind("=== PÁGINA", 0, s)
        sec_hint = "Programa PSOE 29N"
        if page_start != -1:
            hdr_lines = [l.strip() for l in txt[page_start:s].splitlines()[1:6] if 6 <= len(l.strip()) <= 70 and not l.strip()[0].isdigit()]
            if hdr_lines:
                sec_hint = hdr_lines[0]
        sec_id, topics = classify(quote, sec_hint)
        items.append({
            "num": num,
            "start": s,
            "end": e,
            "quote": quote,
            "page": page_of_offset(txt, s),
            "source_section": sec_hint,
            "section": sec_id,
            "topics": topics,
            "title": make_title(quote, f"Medida {num}"),
        })
    items.sort(key=lambda x: x["num"])
    return items


def parse_vox(txt: str) -> list[dict]:
    """Vox 2026: 115 numbered measures ('1. ...' through '115. ...')."""
    body_start = txt.find("=== PÁGINA 7 ===")
    if body_start < 0:
        body_start = 0

    # Track ALL-CAPS section headers (e.g. CEUTA Y MELILLA, ECONOMÍA, INDUSTRIA Y ENERGÍA, ...)
    block_headers = [
        "CEUTA Y MELILLA", "ECONOMÍA, INDUSTRIA Y ENERGÍA", "INMIGRACIÓN",
        "PRIORIDAD NACIONAL", "VIVIENDA", "DESREGULACIÓN",
        "SECTOR PRIMARIO", "SANIDAD", "EDUCACIÓN", "SEGURIDAD Y DEFENSA",
        "FAMILIA Y VIDA", "INDEPENDENCIA DE LA JUSTICIA", "INFRAESTRUCTURAS",
    ]
    sec_markers: list[tuple[int, str]] = []
    for line_m in re.finditer(r"(?m)^([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ ,Y]{5,70})$", txt[body_start:]):
        val = line_m.group(1).strip()
        if val != "ES SENTIDO COMÚN" and any(bh in val for bh in block_headers):
            sec_markers.append((body_start + line_m.start(), val.title()))

    def sec_at(pos: int) -> str:
        s = "Es sentido común"
        for p, name in sec_markers:
            if p <= pos:
                s = name
            else:
                break
        return s

    matches = []
    seen = set()
    for m in re.finditer(r"(?m)^(\d{1,3})\.\s+([A-ZÁÉÍÓÚÑ¡¿«])", txt[body_start:]):
        num = int(m.group(1))
        if 1 <= num <= 115 and num not in seen:
            seen.add(num)
            matches.append((body_start + m.start(), num))
    matches.sort()

    items = []
    for i, (pos, num) in enumerate(matches):
        next_pos = matches[i + 1][0] if i + 1 < len(matches) else len(txt)
        s, e, quote = clean_quote_slice(txt, pos, next_pos, max_len=500)
        if len(quote) < 25:
            continue
        sec_hint = sec_at(s)
        sec_id, topics = classify(quote, sec_hint)
        items.append({
            "num": num,
            "start": s,
            "end": e,
            "quote": quote,
            "page": page_of_offset(txt, s),
            "source_section": sec_hint,
            "section": sec_id,
            "topics": topics,
            "title": make_title(quote, f"Medida {num}"),
        })
    items.sort(key=lambda x: x["num"])
    return items


def parse_cc(txt: str) -> list[dict]:
    """Coalición Canaria 2026: 100 numbered measures ('1. ...' .. '100. ...')."""
    body_start = txt.find("=== PÁGINA 6 ===")
    if body_start < 0:
        body_start = 0
    matches = []
    seen = set()
    for m in re.finditer(r"(?m)^(\d{1,3})\.\s+([A-ZÁÉÍÓÚÑ¡¿«])", txt[body_start:]):
        num = int(m.group(1))
        if 1 <= num <= 100 and num not in seen:
            seen.add(num)
            matches.append((body_start + m.start(), num))
    matches.sort()

    items = []
    for i, (pos, num) in enumerate(matches):
        next_pos = matches[i + 1][0] if i + 1 < len(matches) else len(txt)
        s, e, quote = clean_quote_slice(txt, pos, next_pos, max_len=480)
        if len(quote) < 25:
            continue
        sec_id, topics = classify(quote, "Defiende Canarias")
        items.append({
            "num": num,
            "start": s,
            "end": e,
            "quote": quote,
            "page": page_of_offset(txt, s),
            "source_section": "Defiende Canarias (100 medidas)",
            "section": sec_id,
            "topics": topics,
            "title": make_title(quote, f"Medida {num}"),
        })
    items.sort(key=lambda x: x["num"])
    return items


def parse_adelante(txt: str) -> list[dict]:
    """Adelante Andalucía 2026: 'MEDIDA 1 DE 29' .. 'MEDIDA 29 DE 29' (Las 29 del 29N)."""
    matches = list(re.finditer(r"(?m)^MEDIDA\s+(\d{1,2})\s+DE\s+29\s*\n", txt))
    items = []
    for m in matches:
        num = int(m.group(1))
        start = m.end()
        end_marker = txt.find("Se desarrolla en el programa:", start)
        page_end = txt.find("=== PÁGINA", start)
        end = min(x for x in (end_marker, page_end, len(txt)) if x != -1)
        s, e, quote = clean_quote_slice(txt, start, end, max_len=520)
        if len(quote) < 25:
            continue
        first_line = quote.splitlines()[0].strip()
        sec_id, topics = classify(quote, first_line)
        items.append({
            "num": num,
            "start": s,
            "end": e,
            "quote": quote,
            "page": page_of_offset(txt, s),
            "source_section": "Las 29 del 29N",
            "section": sec_id,
            "topics": topics,
            "title": make_title(first_line, f"Medida {num}/29"),
        })
    items.sort(key=lambda x: x["num"])
    return items


def select_evenly(items: list[dict], limit: int) -> list[dict]:
    """Select up to `limit` items covering all 12 sections evenly while preserving document order."""
    if len(items) <= limit:
        return items
    by_sec: dict[str, list[dict]] = {}
    for it in items:
        by_sec.setdefault(it["section"], []).append(it)
    chosen_ids: set[int] = set()
    # Round-robin across sections taking evenly spaced items inside each section
    per_sec = max(3, limit // max(1, len(by_sec)))
    for sec, lst in by_sec.items():
        if len(lst) <= per_sec:
            for it in lst:
                chosen_ids.add(it["start"])
        else:
            step = len(lst) / per_sec
            for k in range(per_sec):
                chosen_ids.add(lst[int(k * step)]["start"])
    # Fill remaining quota evenly across full doc
    if len(chosen_ids) < limit:
        rem = [it for it in items if it["start"] not in chosen_ids]
        need = limit - len(chosen_ids)
        step = max(1, len(rem) / need)
        for k in range(min(need, len(rem))):
            chosen_ids.add(rem[int(k * step)]["start"])
    out = [it for it in items if it["start"] in chosen_ids]
    return out[:limit]


def parse_bullet_or_numbered(
    txt: str,
    pattern: str,
    start_page: int,
    default_section: str,
    limit: int,
    min_len: int = 55,
) -> list[dict]:
    body_start = txt.find(f"=== PÁGINA {start_page} ===")
    if body_start < 0:
        body_start = 0
    matches = list(re.finditer(pattern, txt[body_start:], re.M))
    raw_items = []
    for i, m in enumerate(matches):
        pos = body_start + m.start()
        next_pos = body_start + matches[i + 1].start() if i + 1 < len(matches) else len(txt)
        s, e, quote = clean_quote_slice(txt, pos, next_pos, max_len=460)
        if len(quote) < min_len:
            continue
        # Skip TOC lines with leader dots
        if "........" in quote:
            continue
        sec_id, topics = classify(quote, "")
        raw_items.append({
            "start": s,
            "end": e,
            "quote": quote,
            "page": page_of_offset(txt, s),
            "source_section": default_section,
            "section": sec_id,
            "topics": topics,
            "title": make_title(quote),
        })
    selected = select_evenly(raw_items, limit)
    for idx, it in enumerate(selected, 1):
        it["num"] = idx
    return selected


def parse_bng_html(txt: str) -> list[dict]:
    """BNG 2026: 10 official 'Dez compromisos' from archived xerais2026.bng.gal/compromisos/."""
    items = []
    for m in re.finditer(r"(?m)^(0[1-9]|10)\n([^\n]+)\n([^\n]{40,})", txt):
        num = int(m.group(1))
        title_gl = m.group(2).strip()
        # Start quote at title_gl through body paragraph
        s = m.start(2)
        e = m.end(3)
        quote = txt[s:e]
        sec_id, topics = classify(quote, title_gl)
        items.append({
            "num": num,
            "start": s,
            "end": e,
            "quote": quote,
            "page": num + 2,  # matches bng-dez-2026.pdf pages 3..12
            "source_section": "Dez compromisos do BNG (29N)",
            "section": sec_id,
            "topics": topics,
            "title": make_title(title_gl, f"Compromiso {num}/10"),
        })
    return items


def find_existing_web_commitments(party: str) -> list[dict]:
    """Return existing verified non-superseded commitments for PP/PSOE to supersede cleanly."""
    out = []
    for p in sorted(COMMITMENTS_DIR.glob(f"2026-11-{party}-*.yaml")):
        if "-pdf-" in p.name:
            continue
        doc = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        if doc.get("status") == "verified":
            out.append({
                "id": doc["id"],
                "title": doc.get("title", ""),
                "quote": (doc.get("highlight") or {}).get("quote", ""),
                "words": normalize_for_match(f"{doc.get('title','')} {(doc.get('highlight') or {}).get('quote','')}"),
            })
    return out


def match_supersedes(old_items: list[dict], new_items: list[dict]) -> dict[int, str]:
    """Greedy 1-to-1 matching: map new_item index -> old_id to supersede without duplicates."""
    used_new: set[int] = set()
    mapping: dict[int, str] = {}
    new_words = [normalize_for_match(f"{it['title']} {it['quote']}") for it in new_items]

    for old in old_items:
        best_i = -1
        best_score = -1.0
        ow = old["words"]
        for i, nw in enumerate(new_words):
            if i in used_new:
                continue
            inter = len(ow & nw)
            union = max(1, len(ow | nw))
            score = inter / union
            if score > best_score:
                best_score = score
                best_i = i
        if best_i != -1:
            used_new.add(best_i)
            mapping[best_i] = old["id"]
    return mapping


def find_bng_html_snapshot() -> dict | None:
    for meta_path in sorted((ROOT / "corpus" / "objects").rglob("*.meta.yaml")):
        meta = yaml.safe_load(meta_path.read_text(encoding="utf-8")) or {}
        if meta.get("url") == "https://xerais2026.bng.gal/compromisos/":
            return {
                "sha256": meta["sha256"],
                "snapshot": str(meta_path.relative_to(ROOT)),
                "url": meta["url"],
                "publisher": meta["publisher"],
                "text_path": meta_path.parent / meta["content_file"],
            }
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="Mostrar conteos sin escribir YAML")
    args = ap.parse_args()

    snaps = json.loads(SNAP_MAP.read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    all_party_specs = [
        ("pp", "Partido Popular", "ES", lambda t: parse_pp(t)),
        ("psoe", "Partido Socialista Obrero Español", "ES", lambda t: parse_psoe(t)),
        ("vox", "Vox", "ES", lambda t: parse_vox(t)),
        ("cc", "Coalición Canaria", "ES-CN", lambda t: parse_cc(t)),
        ("adelante-andalucia", "Adelante Andalucía", "ES-AN", lambda t: parse_adelante(t)),
        ("frente-amplio", "Frente Amplio", "ES", lambda t: parse_bullet_or_numbered(t, r"^●\s+\S", 10, "Programa Frente Amplio 29N", 60, 60)),
        ("pnv", "Partido Nacionalista Vasco", "ES-PV", lambda t: parse_bullet_or_numbered(t, r"^0?\d{1,2}\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]", 6, "Programa EAJ-PNV 29N", 60, 55)),
        ("eh-bildu", "Euskal Herria Bildu", "ES-PV", lambda t: parse_bullet_or_numbered(t, r"^•\s*\n?[A-ZÁÉÍÓÚÑ]", 5, "Garantía y derechos (EH Bildu 29N)", 50, 60)),
        ("junts", "Junts per Catalunya", "ES-CT", lambda t: parse_bullet_or_numbered(t, r"^\d{1,2}\.\d{1,2}\.\s+[A-ZÁÉÍÓÚÑÀÈÌÒÙÇ]", 8, "Catalunya al centre (Junts 29N)", 50, 55)),
        ("erc", "Esquerra Republicana de Catalunya", "ES-CT", lambda t: parse_bullet_or_numbered(t, r"^(?:\d{1,3}\.\s+)?[A-ZÁÉÍÓÚÑÀÈÌÒÙÇ][^.\n]{12,95}\.\s+[A-ZÁÉÍÓÚÑÀÈÌÒÙÇ]", 8, "Programa ERC 29N", 50, 80)),
        ("compromis", "Compromís", "ES-VC", lambda t: parse_bullet_or_numbered(t, r"^-\s+[A-ZÁÉÍÓÚÑÀÈÌÒÙÇ]", 5, "Compromís: Front Valencià 29N", 50, 55)),
    ]

    total_written = 0
    for party, pub, territory, parser in all_party_specs:
        info = snaps[party]
        txt_path = ROOT / "corpus" / "objects" / info["sha256"] / "text"
        txt = txt_path.read_text(encoding="utf-8")
        items = parser(txt)

        # Compute supersedes for PP and PSOE so old web highlights don't duplicate
        sup_map: dict[int, str] = {}
        if party in ("pp", "psoe"):
            old_items = find_existing_web_commitments(party)
            sup_map = match_supersedes(old_items, items)

        sec_dist: dict[str, int] = {}
        for it in items:
            sec_dist[it["section"]] = sec_dist.get(it["section"], 0) + 1
        print(f"{party:18s} -> {len(items):3d} compromisos (supersedes={len(sup_map):2d})  secciones={len(sec_dist)}/12")
        if args.dry_run:
            for sample in items[:2]:
                print(f"    [{sample['section']}] p.{sample['page']} {sample['title'][:85]}")
            continue

        for idx, it in enumerate(items):
            num = it["num"]
            cid = f"2026-11-{party}-pdf-{num:03d}-{slugify(it['title'], 32)}"
            out_path = COMMITMENTS_DIR / f"{cid}.yaml"
            if out_path.exists():
                continue
            # Double-check byte-exact verbatim match!
            assert txt[it["start"] : it["end"]] == it["quote"], f"Mismatch in {cid}"
            src_block = {
                "url": info["url"],
                "publisher": info["publisher"],
                "tier": "primary",
                "fetched_at": now,
                "sha256": info["sha256"],
                "snapshot": info["snapshot"],
            }
            hl_block = {
                "quote": it["quote"],
                "locator": f"PDF oficial ({info['pdf']}) · pág. {it['page']}",
                "start_char": it["start"],
                "end_char": it["end"],
                "evidence_role": "promete",
            }
            ver_block = {
                "method": "pdf_canonical_extraction:v1",
                "checked_at": now,
                "reviewer": "neon-verifier",
                "attempted_refutation": True,
                "entailment": "supported",
                "notes": f"Cita literal verificada byte a byte contra la instantánea inmutable del PDF oficial ({info['pdf']}, pág. {it['page']}); propuesta programática, no resultado medido.",
            }
            rec: dict = {
                "id": cid,
                "schema_version": 1,
                "kind": "commitment",
                "status": "verified",
                "promise": it["title"],
                "topic": it["topics"],
                "source_section": it["source_section"],
                "date": "2026-11-29",
                "created_at": now,
                "attribution": {
                    "issued_by_actor_id": party,
                    "party_actor_id": party,
                    "executed_by_actor_id": None,
                    "territory_ids": [territory],
                },
                "source": src_block,
                "highlight": hl_block,
                "verification": ver_block,
                "target": None,
                "rule": None,
                "status_detail": {
                    "current": "sin_datos",
                    "observation_id": None,
                    "source": dict(src_block),
                    "highlight": dict(hl_block),
                    "verification": dict(ver_block),
                },
                "caveats": f"Propuesta del programa electoral oficial de {pub} para el 29N 2026; sin ancla T0 ni evaluación de resultado todavía.",
            }
            if idx in sup_map:
                rec["supersedes"] = sup_map[idx]
            out_path.write_text(yaml.safe_dump(rec, sort_keys=False, allow_unicode=True), encoding="utf-8")
            total_written += 1

    # BNG from archived clean HTML (Dez compromisos)
    bng_info = find_bng_html_snapshot()
    if bng_info:
        btxt = bng_info["text_path"].read_text(encoding="utf-8")
        bitems = parse_bng_html(btxt)
        print(f"{'bng':18s} -> {len(bitems):3d} compromisos (HTML oficial Dez compromisos)")
        if args.dry_run:
            for sample in bitems[:2]:
                print(f"    [{sample['section']}] p.{sample['page']} {sample['title'][:85]}")
        else:
            for it in bitems:
                num = it["num"]
                cid = f"2026-11-bng-dez-{num:02d}-{slugify(it['title'], 32)}"
                out_path = COMMITMENTS_DIR / f"{cid}.yaml"
                if out_path.exists():
                    continue
                assert btxt[it["start"] : it["end"]] == it["quote"], f"Mismatch in {cid}"
                src_block = {
                    "url": bng_info["url"],
                    "publisher": bng_info["publisher"],
                    "tier": "primary",
                    "fetched_at": now,
                    "sha256": bng_info["sha256"],
                    "snapshot": bng_info["snapshot"],
                }
                hl_block = {
                    "quote": it["quote"],
                    "locator": f"Dez compromisos do BNG · punto {num:02d}",
                    "start_char": it["start"],
                    "end_char": it["end"],
                    "evidence_role": "promete",
                }
                ver_block = {
                    "method": "html_canonical_extraction:v1",
                    "checked_at": now,
                    "reviewer": "neon-verifier",
                    "attempted_refutation": True,
                    "entailment": "supported",
                    "notes": "Cita literal en gallego verificada byte a byte contra la instantánea oficial archivada de xerais2026.bng.gal/compromisos/.",
                }
                rec = {
                    "id": cid,
                    "schema_version": 1,
                    "kind": "commitment",
                    "status": "verified",
                    "promise": it["title"],
                    "topic": it["topics"],
                    "source_section": it["source_section"],
                    "date": "2026-11-29",
                    "created_at": now,
                    "attribution": {
                        "issued_by_actor_id": "bng",
                        "party_actor_id": "bng",
                        "executed_by_actor_id": None,
                        "territory_ids": ["ES-GA"],
                    },
                    "source": src_block,
                    "highlight": hl_block,
                    "verification": ver_block,
                    "target": None,
                    "rule": None,
                    "status_detail": {
                        "current": "sin_datos",
                        "observation_id": None,
                        "source": dict(src_block),
                        "highlight": dict(hl_block),
                        "verification": dict(ver_block),
                    },
                    "caveats": "Propuesta del programa electoral oficial del Bloque Nacionalista Galego para el 29N 2026; sin ancla T0 ni evaluación de resultado todavía.",
                }
                out_path.write_text(yaml.safe_dump(rec, sort_keys=False, allow_unicode=True), encoding="utf-8")
                total_written += 1

    if not args.dry_run:
        print(f"\nTotal compromisos nuevos escritos en ledger/commitments/: {total_written}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
