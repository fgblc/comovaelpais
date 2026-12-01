#!/usr/bin/env python3
"""Consulta SOLO LECTURA del indice derivado. Sin reinterpretar YAML.

Por defecto: solo registros verified y no superados. `--include-superseded`
lo hace explicito. Salida determinista en json, csv o tabla.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sqlite3
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.index import index_freshness

DB = ROOT / "var" / "index" / "espana2030.sqlite"


def connect():
    if not DB.is_file():
        sys.exit("Indice ausente: ejecuta python3 scripts/index.py")
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def emit(rows, fmt: str, columns: list[str]) -> None:
    data = [dict(r) for r in rows]
    if fmt == "json":
        print(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True))
    elif fmt == "csv":
        out = io.StringIO()
        w = csv.DictWriter(out, fieldnames=columns or (data[0].keys() if data else []))
        w.writeheader()
        w.writerows(data)
        print(out.getvalue(), end="")
    else:
        if not data:
            print("(sin resultados)")
            return
        cols = columns or list(data[0].keys())
        widths = {c: max(len(c), *(len(str(r.get(c, ""))) for r in data)) for c in cols}
        print(" | ".join(c.ljust(widths[c]) for c in cols))
        print("-+-".join("-" * widths[c] for c in cols))
        for r in data:
            print(" | ".join(str(r.get(c, "") or "").ljust(widths[c]) for c in cols))


def freshness() -> str:
    _, msg = index_freshness(ROOT)
    return msg


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--format", choices=["json", "csv", "table"], default="table")
    ap.add_argument("--include-superseded", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("estado")
    sub.add_parser("cobertura").add_argument("--incompleta", action="store_true")
    f = sub.add_parser("fuentes")
    f.add_argument("--oficiales", action="store_true")
    a = sub.add_parser("actuaciones")
    a.add_argument("--actor")
    a.add_argument("--territorio")
    a.add_argument("--origen")
    a.add_argument("--desde")
    a.add_argument("--hasta")
    fin = sub.add_parser("financiacion")
    fin.add_argument("--origen")
    fin.add_argument("--fase")
    fin.add_argument("--group-by", choices=["origen", "territorio", "fase"])
    ind = sub.add_parser("indicador")
    ind.add_argument("id")
    ind.add_argument("--conocido-en")
    m = sub.add_parser("media")
    m.add_argument("--publicador")
    m.add_argument("--desde")
    b = sub.add_parser("buscar")
    b.add_argument("texto")
    b.add_argument("--plano", choices=["oficial", "media"], default="oficial")

    for parser in sub.choices.values():
        parser.add_argument("--format", choices=["json", "csv", "table"], default=argparse.SUPPRESS)

    args = ap.parse_args()
    con = connect()

    if args.cmd == "estado":
        rows = con.execute("SELECT kind, status, COUNT(*) AS n FROM records GROUP BY kind, status ORDER BY kind, status").fetchall()
        emit(rows, args.format, ["kind", "status", "n"])
        print(f"indice: {freshness()}", file=sys.stderr)

    elif args.cmd == "cobertura":
        sql = "SELECT source_id, day, status, errors FROM coverage"
        params = []
        if args.incompleta:
            sql += " WHERE status != 'complete'"
        sql += " ORDER BY day DESC, source_id"
        emit(con.execute(sql, params).fetchall(), args.format,
             ["source_id", "day", "status", "errors"])

    elif args.cmd == "fuentes":
        sql = "SELECT id, name, scope, tier, official, evidence_eligible, status, endpoint FROM sources"
        if args.oficiales:
            sql += " WHERE official=1"
        sql += " ORDER BY id"
        emit(con.execute(sql).fetchall(), args.format,
             ["id", "name", "scope", "tier", "official", "evidence_eligible", "status", "endpoint"])

    elif args.cmd == "actuaciones":
        sql = """SELECT r.id, r.kind, r.status,
                        COALESCE(json_extract(r.data,'$.date_of_fact'), json_extract(r.data,'$.date')) AS date_of_fact,
                        r.title
                 FROM records r WHERE r.kind IN ('event','claim')"""
        params = []
        if not args.include_superseded:
            sql += " AND r.superseded=0 AND r.status='verified'"
        if args.desde:
            sql += " AND COALESCE(json_extract(r.data,'$.date_of_fact'), json_extract(r.data,'$.date')) >= ?"
            params.append(args.desde)
        if args.hasta:
            sql += " AND COALESCE(json_extract(r.data,'$.date_of_fact'), json_extract(r.data,'$.date')) <= ?"
            params.append(args.hasta)
        if args.actor:
            sql += " AND (json_extract(r.data,'$.attribution.issued_by_actor_id') = ? OR json_extract(r.data,'$.attribution.executed_by_actor_id') = ? OR EXISTS (SELECT 1 FROM json_each(json_extract(r.data,'$.actor_ids')) WHERE value=?))"
            params.extend([args.actor, args.actor, args.actor])
        if args.territorio:
            sql += " AND (EXISTS (SELECT 1 FROM json_each(json_extract(r.data,'$.attribution.territory_ids')) WHERE value=?) OR EXISTS (SELECT 1 FROM json_each(json_extract(r.data,'$.territory_ids')) WHERE value=?))"
            params.extend([args.territorio, args.territorio])
        if args.origen:
            sql += " AND EXISTS (SELECT 1 FROM financing f WHERE f.record_id=r.id AND f.origen=?)"
            params.append(args.origen)
        sql += " ORDER BY date_of_fact, r.id"
        emit(con.execute(sql, params).fetchall(), args.format, ["id", "kind", "status", "date_of_fact", "title"])

    elif args.cmd == "financiacion":
        sql = """SELECT f.id, f.record_id, f.origen, f.phase, f.funded_by, f.amount_status,
                        f.importe, f.moneda, a.territory_id
                 FROM financing f
                 JOIN records r ON r.id = f.record_id
                 LEFT JOIN actors a ON a.id = f.funded_by
                 WHERE 1=1"""
        params = []
        if not args.include_superseded:
            sql += " AND r.superseded=0 AND r.status='verified'"
        if args.origen:
            sql += " AND f.origen=?"; params.append(args.origen)
        if args.fase:
            sql += " AND f.phase=?"; params.append(args.fase)
        rows = con.execute(sql, params).fetchall()
        if args.group_by:
            col_map = {"origen": "origen", "territorio": "territory_id", "fase": "phase"}
            col = col_map[args.group_by]
            # Sección 6: nunca se suman fases distintas ni monedas distintas.
            totals: dict[tuple[str, str, str], Decimal] = {}
            for r in rows:
                gval = r[col] or "(sin dato)"
                phase = r["phase"] or "(sin fase)"
                currency = r["moneda"] or "(sin moneda)"
                key = (gval, phase, currency)
                totals.setdefault(key, Decimal("0"))
                if r["amount_status"] == "documented" and r["importe"]:
                    try:
                        totals[key] += Decimal(str(r["importe"]))
                    except InvalidOperation:
                        pass
            out_rows = [
                {args.group_by: k[0], "phase": k[1], "moneda": k[2], "total": str(v)}
                for k, v in sorted(totals.items())
            ]
            emit(out_rows, args.format, [args.group_by, "phase", "moneda", "total"])
        else:
            emit(rows, args.format, ["id", "record_id", "origen", "phase", "funded_by",
                                     "amount_status", "importe", "moneda", "territory_id"])

    elif args.cmd == "indicador":
        sql = """SELECT o.id, o.periodo, o.release_date, o.vintage, o.valor
                 FROM observations o
                 JOIN records r ON r.id = o.id
                 WHERE o.indicator_id=?"""
        params = [args.id]
        if not args.include_superseded:
            sql += " AND r.superseded=0 AND r.status='verified'"
        if args.conocido_en:
            sql += " AND o.release_date <= ?"; params.append(args.conocido_en)
        sql += " ORDER BY o.release_date, o.vintage, o.id"
        emit(con.execute(sql, params).fetchall(), args.format,
             ["id", "periodo", "release_date", "vintage", "valor"])

    elif args.cmd == "media":
        sql = "SELECT id, titular, publicador, url, first_seen, last_seen FROM media_items WHERE 1=1"
        params = []
        if args.publicador:
            sql += " AND publicador=?"; params.append(args.publicador)
        if args.desde:
            sql += " AND last_seen >= ?"; params.append(args.desde)
        sql += " ORDER BY last_seen DESC, id"
        emit(con.execute(sql, params).fetchall(), args.format,
             ["id", "titular", "publicador", "url", "first_seen", "last_seen"])

    elif args.cmd == "buscar":
        if args.plano == "oficial":
            rows = con.execute(
                "SELECT record_id, kind, title, snippet(search_official, 3, '[', ']', '…', 16) AS extracto "
                "FROM search_official WHERE search_official MATCH ? ORDER BY rank, record_id",
                (args.texto,),
            ).fetchall()
            emit(rows, args.format, ["record_id", "kind", "title", "extracto"])
        else:
            rows = con.execute(
                "SELECT item_id, titular, publicador FROM search_media "
                "WHERE search_media MATCH ? ORDER BY rank, item_id",
                (args.texto,),
            ).fetchall()
            emit(rows, args.format, ["item_id", "titular", "publicador"])

    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
