#!/usr/bin/env python3
"""Triaje determinista de referencias oficiales (no genera evidencia ni escribe en ledger/).

Separa disposiciones normativas, actos de gobierno, inversiones, subvenciones y series
estadísticas (`prioridad_alta`) del ruido administrativo ordinario (`ruido_administrativo`:
oposiciones, concursos de traslados, libre designación, jubilaciones individuales, edictos
y subastas) para que los agentes de extracción trabajen sobre documentos relevantes.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DISCOVERY = ROOT / "corpus" / "_discovery"

NOISE_PATTERNS = [
    (re.compile(r"\b(libre designaci[oó]n|concurso espec[ií]fico|concurso de traslados|otorga(?:n)? destino)\b", re.I), "gestion_personal"),
    (re.compile(r"\b(declara la jubilaci[oó]n|jubilaci[oó]n forzosa|excedencia voluntaria)\b", re.I), "jubilacion_individual"),
    (re.compile(r"\b(tribunal calificador|proceso selectivo|pruebas selectivas|lista de admitidos|bolsa de empleo|oposici[oó]n)\b", re.I), "oposiciones"),
    (re.compile(r"^(anuncio de (licitaci[oó]n|formalizaci[oó]n|notificaci[oó]n|subasta|extrav[ií]o|informaci[oó]n p[uú]blica|correcci[oó]n de errores de:))", re.I), "anuncio_contratacion_o_tramite"),
    (re.compile(r"\b(edicto|notificaci[oó]n por comparecencia|extrav[ií]o de t[ií]tulo|anuncio de subasta)\b", re.I), "edicto_o_subasta"),
    (re.compile(r"\b(corrigen errores en la de .* concurso|se emplaza a los interesados|cese y nombramiento de miembros|nombran vocales|cese del coronel)\b", re.I), "tramite_menor"),
    (re.compile(r"^sumario$", re.I), "sumario_no_documento"),
]

HIGH_SIGNAL_PATTERNS = [
    (re.compile(r"\b(presidente del gobierno|ministros|gobierno en funciones|convocatoria de elecciones|disoluci[oó]n de las cortes)\b", re.I), "institucional_gobierno"),
    (re.compile(r"\b(ley org[aá]nica|ley\s+\d+/\d{4}|real decreto-ley|real decreto legislativo|real decreto\s+\d+/\d{4}|orden\s+[A-Z]{2,4}/\d+/\d{4})\b", re.I), "norma_estatal"),
    (re.compile(r"\b(reglamento \(ue\)|directiva \(ue\)|decisi[oó]n \(ue\)|comisi[oó]n europea)\b", re.I), "acto_ue"),
    (re.compile(r"\b(presupuestos generales|cr[eé]dito extraordinario|subvenciones|ayudas|plan estrat[eé]gico|vivienda|alquiler|energ[ií]a el[eé]ctrica|impuesto|salario m[ií]nimo|sanidad)\b", re.I), "politica_publica_o_financiacion"),
    (re.compile(r"^release\s+", re.I), "serie_estadistica"),
]


def classify(titulo: str, source_id: str = "") -> tuple[str, str]:
    t = (titulo or "").strip()
    if source_id in ("eurostat", "ine", "bde", "bce"):
        return "prioridad_alta", "fuente_estadistica"
    # Primero comprobar señales institucionales de primer nivel (ej. cese/nombramiento del Presidente)
    if HIGH_SIGNAL_PATTERNS[0][0].search(t):
        return "prioridad_alta", HIGH_SIGNAL_PATTERNS[0][1]
    for rx, reason in NOISE_PATTERNS:
        if rx.search(t):
            return "ruido_administrativo", reason
    for rx, reason in HIGH_SIGNAL_PATTERNS[1:]:
        if rx.search(t):
            return "prioridad_alta", reason
    return "revisar", "sin_regla_especifica"


def load_discovery(day: str | None) -> list[dict]:
    if not DISCOVERY.exists():
        return []
    out = []
    for path in sorted(DISCOVERY.glob("*.jsonl")):
        if day and path.stem != day:
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(item, dict) and item.get("url"):
                cat, reason = classify(item.get("titulo", ""), item.get("source_id", ""))
                out.append({
                    "dia": path.stem,
                    "source_id": item.get("source_id"),
                    "ref_id": item.get("ref_id"),
                    "official_id": item.get("official_id"),
                    "categoria": cat,
                    "motivo": reason,
                    "titulo": item.get("titulo", ""),
                    "url": item.get("url"),
                })
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", help="YYYY-MM-DD")
    ap.add_argument("--only", choices=["prioridad_alta", "revisar", "ruido_administrativo"])
    ap.add_argument("--format", choices=["json", "summary", "table"], default="summary")
    args = ap.parse_args()

    items = load_discovery(args.day)
    if args.only:
        items = [x for x in items if x["categoria"] == args.only]

    if args.format == "json":
        print(json.dumps(items, ensure_ascii=False, indent=2))
    elif args.format == "table":
        for x in items:
            print(f"[{x['categoria']}:{x['motivo']}] ({x['source_id']}) {x['titulo'][:110]} -> {x['url']}")
    else:
        counts: dict[str, int] = {}
        for x in items:
            counts[x["categoria"]] = counts.get(x["categoria"], 0) + 1
        print(json.dumps({"total": len(items), "por_categoria": counts}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
