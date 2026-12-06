#!/usr/bin/env python3
"""Construye site/src/data/history_atlas.json exclusivamente desde instantáneas
primarias inmutables archivadas en corpus/objects/:
- Serie macroeconómica OCDE Economic Outlook 1982–2025 (España, 44 años continuos).
- 13 Reales Decretos de nombramiento de Presidentes del Gobierno en el BOE (1982–2023).
- 19 leyes troncales publicadas en el BOE (1985–2023).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

ERAS_META: list[dict[str, Any]] = [
    {
        "id": "gonzalez",
        "president": "Felipe González",
        "party": "PSOE",
        "party_color": "#c51b24",
        "band_tint": "rgba(197, 27, 36, 0.08)",
        "period_label": "1982–1996",
        "start_year": 1982,
        "end_year": 1996,
        "legislatures": "II, III, IV y V Legislaturas (4 mandatos)",
        "agenda": [
            "Integración de España en la Comunidad Económica Europea (1986).",
            "Universalización del Sistema Nacional de Salud y reforma educativa (LODE y LOGSE).",
            "Reconversión industrial y ampliación de la red de infraestructuras y pensiones no contributivas.",
        ],
        "votes_meta": {
            "BOE-A-1982-31635": {"leg": "II Legislatura (1982)", "formula": "Mayoría absoluta PSOE · art. 99 CE"},
            "BOE-A-1986-19914": {"leg": "III Legislatura (1986)", "formula": "Mayoría absoluta PSOE · art. 99 CE"},
            "BOE-A-1989-28901": {"leg": "IV Legislatura (1989)", "formula": "Mayoría absoluta PSOE (175 escaños) · art. 99 CE"},
            "BOE-A-1993-18045": {"leg": "V Legislatura (1993)", "formula": "Mayoría simple con acuerdos parlamentarios · art. 99 CE"},
        },
        "law_labels": {
            "BOE-A-1985-12978": "LODE · Derecho a la Educación",
            "BOE-A-1986-1": "Tratado de Adhesión a la CEE",
            "BOE-A-1986-10499": "Ley General de Sanidad (SNS)",
            "BOE-A-1990-24172": "LOGSE · Ordenación educativa",
        },
    },
    {
        "id": "aznar",
        "president": "José María Aznar",
        "party": "PP",
        "party_color": "#0055a4",
        "band_tint": "rgba(0, 85, 164, 0.08)",
        "period_label": "1996–2004",
        "start_year": 1996,
        "end_year": 2004,
        "legislatures": "VI y VII Legislaturas (2 mandatos)",
        "agenda": [
            "Cumplimiento de los criterios de convergencia y entrada de España en el euro (1999–2002).",
            "Liberalización del suelo y privatización de grandes empresas públicas.",
            "Consolidación fiscal y Ley General de Estabilidad Presupuestaria (déficit cero).",
        ],
        "votes_meta": {
            "BOE-A-1996-9942": {"leg": "VI Legislatura (1996)", "formula": "Mayoría simple con acuerdos (CiU, PNV, CC) · art. 99 CE"},
            "BOE-A-2000-7840": {"leg": "VII Legislatura (2000)", "formula": "Mayoría absoluta PP · art. 99 CE"},
        },
        "law_labels": {
            "BOE-A-1997-15810": "Ley de Consolidación de la Seguridad Social",
            "BOE-A-1998-8788": "Ley sobre Régimen del Suelo",
            "BOE-A-1998-29216": "Ley de Introducción del Euro",
            "BOE-A-2001-23523": "Ley General de Estabilidad Presupuestaria",
        },
    },
    {
        "id": "zapatero",
        "president": "José Luis Rodríguez Zapatero",
        "party": "PSOE",
        "party_color": "#c51b24",
        "band_tint": "rgba(197, 27, 36, 0.08)",
        "period_label": "2004–2011",
        "start_year": 2004,
        "end_year": 2011,
        "legislatures": "VIII y IX Legislaturas (2 mandatos)",
        "agenda": [
            "Ampliación de derechos civiles (violencia de género, matrimonio igualitario) y Sistema de Dependencia.",
            "Gestión del estallido de la burbuja inmobiliaria y la crisis financiera internacional (2008–2011).",
            "Reforma del artículo 135 de la Constitución para fijar estabilidad presupuestaria (2011).",
        ],
        "votes_meta": {
            "BOE-A-2004-6855": {"leg": "VIII Legislatura (2004)", "formula": "Mayoría simple con apoyos parlamentarios · art. 99 CE"},
            "BOE-A-2008-6470": {"leg": "IX Legislatura (2008)", "formula": "Mayoría simple PSOE en segunda votación · art. 99 CE"},
        },
        "law_labels": {
            "BOE-A-2004-21760": "LO contra la Violencia de Género",
            "BOE-A-2005-11364": "Ley de Matrimonio Igualitario",
            "BOE-A-2006-21990": "Ley de Dependencia",
            "BOE-A-2011-15210": "Reforma del art. 135 de la Constitución",
        },
    },
    {
        "id": "rajoy",
        "president": "Mariano Rajoy",
        "party": "PP",
        "party_color": "#0055a4",
        "band_tint": "rgba(0, 85, 164, 0.08)",
        "period_label": "2011–2018",
        "start_year": 2011,
        "end_year": 2018,
        "legislatures": "X y XII Legislaturas (2 mandatos)",
        "agenda": [
            "Ajuste fiscal y desarrollo de la regla de gasto (LO de Estabilidad Presupuestaria).",
            "Reforma del mercado laboral (2012) y reestructuración del sector financiero.",
            "Reforma educativa (LOMCE) y salida de la recesión con reducción del déficit público.",
        ],
        "votes_meta": {
            "BOE-A-2011-19861": {"leg": "X Legislatura (2011)", "formula": "Mayoría absoluta PP · art. 99 CE"},
            "BOE-A-2016-9962": {"leg": "XII Legislatura (2016)", "formula": "Mayoría simple tras abstención del PSOE · art. 99 CE"},
        },
        "law_labels": {
            "BOE-A-2012-5730": "LO de Estabilidad Presupuestaria",
            "BOE-A-2012-9110": "Ley de Reforma Laboral (2012)",
            "BOE-A-2013-12886": "LOMCE · Reforma educativa",
        },
    },
    {
        "id": "sanchez",
        "president": "Pedro Sánchez",
        "party": "PSOE / Coalición",
        "party_color": "#c51b24",
        "band_tint": "rgba(197, 27, 36, 0.08)",
        "period_label": "2018–2026",
        "start_year": 2018,
        "end_year": 2025,
        "legislatures": "XII, XIV y XV Legislaturas (3 etapas)",
        "agenda": [
            "Respuesta a la pandemia (ERTE, Ingreso Mínimo Vital) y ejecución de fondos europeos Next Generation.",
            "Reforma laboral pactada (2021), subidas del SMI y reforma de ingresos de pensiones (2023).",
            "Primera Ley estatal por el Derecho a la Vivienda (2023) y choque inflacionario energético.",
        ],
        "votes_meta": {
            "BOE-A-2018-7400": {"leg": "XII Legislatura (2018)", "formula": "Moción de censura aprobada · art. 113 CE"},
            "BOE-A-2020-231": {"leg": "XIV Legislatura (2020)", "formula": "Coalición PSOE–UP con apoyos parlamentarios · art. 99 CE"},
            "BOE-A-2023-23302": {"leg": "XV Legislatura (2023)", "formula": "Coalición PSOE–Sumar con mayoría parlamentaria · art. 99 CE"},
        },
        "law_labels": {
            "BOE-A-2020-5493": "RDL del Ingreso Mínimo Vital",
            "BOE-A-2021-21788": "RDL de Reforma Laboral (2021)",
            "BOE-A-2023-6967": "RDL de Reforma de Pensiones (2023)",
            "BOE-A-2023-12203": "Ley por el Derecho a la Vivienda",
        },
    },
]


def _parse_oecd_history(raw: dict[str, Any]) -> dict[str, dict[str, float]]:
    struct = raw["data"]["structure"]
    m_vals = [x["id"] for x in struct["dimensions"]["series"][1]["values"]]
    t_vals = [x["id"] for x in struct["dimensions"]["observation"][0]["values"]]
    out: dict[str, dict[str, float]] = {}
    for k, s in raw["data"]["dataSets"][0].get("series", {}).items():
        m = m_vals[int(k.split(":")[1])]
        pts = {
            t_vals[int(ti)]: round(float(v[0]), 1)
            for ti, v in (s.get("observations") or {}).items()
            if v and v[0] is not None
        }
        out[m] = pts
    return out


def _slice_series(series_map: dict[str, float], y0: int, y1: int) -> list[dict[str, Any]]:
    out = []
    for y in range(y0, y1 + 1):
        ys = str(y)
        if ys in series_map:
            out.append({"year": y, "value": series_map[ys]})
    return out


def _stats(pts: list[dict[str, Any]]) -> dict[str, Any]:
    if not pts:
        return {"start": None, "end": None, "avg": None, "min": None, "max": None, "delta": None, "series": []}
    vals = [p["value"] for p in pts]
    return {
        "start": pts[0]["value"],
        "start_year": pts[0]["year"],
        "end": pts[-1]["value"],
        "end_year": pts[-1]["year"],
        "avg": round(sum(vals) / len(vals), 1),
        "min": min(vals),
        "max": max(vals),
        "delta": round(pts[-1]["value"] - pts[0]["value"], 1),
        "series": pts,
    }


def _era_for_pubdate(ymd: str) -> str:
    if ymd < "19960505":
        return "gonzalez"
    if ymd < "20040417":
        return "aznar"
    if ymd < "20111221":
        return "zapatero"
    if ymd < "20180602":
        return "rajoy"
    return "sanchez"


def _load_bulk_laws(root: Path, observations: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    obs_list = [o for o in observations if o.get("indicator_id") == "leyes-boe-1982-2026"]
    if not obs_list:
        return [], None
    obs_list.sort(key=lambda x: (str(x.get("release_date", "")), str(x.get("id", ""))))
    obs = obs_list[-1]
    src = obs.get("source") or {}
    sha = src.get("sha256")
    if not sha:
        return [], None
    p = root / "corpus" / "objects" / sha / "text"
    if not p.is_file():
        return [], None
    raw = json.loads(p.read_text(encoding="utf-8"))
    items = raw.get("data") or []
    laws_out: list[dict[str, Any]] = []
    for x in items:
        bid = x.get("identificador")
        fp = str(x.get("fecha_publicacion") or "")
        if not bid or len(fp) != 8:
            continue
        rango_obj = x.get("rango") or {}
        rcod = str(rango_obj.get("codigo") or "") if isinstance(rango_obj, dict) else ""
        rtxt = str(rango_obj.get("texto") or "") if isinstance(rango_obj, dict) else str(rango_obj)
        vig_agot = str(x.get("vigencia_agotada") or "N").upper() == "S"
        laws_out.append({
            "id": bid,
            "date": f"{fp[:4]}-{fp[4:6]}-{fp[6:8]}",
            "year": int(fp[:4]),
            "era": _era_for_pubdate(fp),
            "rank_code": rcod,
            "rank": rtxt,
            "title": " ".join(str(x.get("titulo") or "").split()),
            "vigente": not vig_agot,
            "url": x.get("url_html_consolidada") or f"https://www.boe.es/buscar/act.php?id={bid}",
        })
    laws_out.sort(key=lambda r: (r["date"], r["id"]), reverse=True)
    meta = {
        "total": len(laws_out),
        "url": src.get("url", ""),
        "release_date": obs.get("release_date", ""),
        "sha256": sha,
        "caveats": obs.get("caveats", ""),
    }
    return laws_out, meta


def build_history_atlas(
    root: Path,
    indicators: list[dict[str, Any]],
    observations: list[dict[str, Any]],
) -> dict[str, Any] | None:
    obs_list = [o for o in observations if o.get("indicator_id") == "historia-macro-ocde-1982-2025"]
    if not obs_list:
        return None
    obs_list.sort(key=lambda x: (str(x.get("periodo", "")), str(x.get("release_date", ""))))
    obs = obs_list[-1]
    sha = (obs.get("source") or {}).get("sha256")
    if not sha:
        return None
    snap_path = root / "corpus" / "objects" / sha / "text"
    if not snap_path.is_file():
        return None

    oecd = _parse_oecd_history(json.loads(snap_path.read_text(encoding="utf-8")))
    all_laws, laws_source = _load_bulk_laws(root, observations)
    laws_by_era: dict[str, list[dict[str, Any]]] = {}
    for lw in all_laws:
        laws_by_era.setdefault(lw["era"], []).append(lw)

    manifest_path = root / "config" / "history_boe_manifest.yaml"
    boe_docs: list[dict[str, Any]] = []
    if manifest_path.is_file():
        boe_docs = (yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}).get("documents") or []
    boe_by_id = {d["boe_id"]: d for d in boe_docs if isinstance(d, dict) and d.get("boe_id")}
    jec_by_era: dict[str, list[dict[str, Any]]] = {}
    for d in boe_docs:
        if isinstance(d, dict) and d.get("kind") == "jec_election":
            jec_by_era.setdefault(d.get("era", ""), []).append({
                "boe_id": d["boe_id"],
                "election_year": d.get("election_year", ""),
                "date": d.get("fecha_publicacion", ""),
                "title": d.get("title", ""),
                "url": d.get("url", ""),
                "sha256": d.get("sha256", ""),
            })

    eras_out = []
    for meta in ERAS_META:
        y0, y1 = meta["start_year"], meta["end_year"]
        decrees = []
        for bid, vinfo in meta["votes_meta"].items():
            doc = boe_by_id.get(bid)
            if not doc:
                continue
            decrees.append({
                "boe_id": bid,
                "leg": vinfo["leg"],
                "formula": vinfo["formula"],
                "date": doc["fecha_publicacion"],
                "title": doc["title"],
                "url": doc["url"],
                "sha256": doc["sha256"],
            })

        laws = []
        for bid, short_label in meta["law_labels"].items():
            doc = boe_by_id.get(bid)
            if not doc:
                continue
            laws.append({
                "boe_id": bid,
                "label": short_label,
                "date": doc["fecha_publicacion"],
                "year": doc["fecha_publicacion"][:4],
                "title": doc["title"],
                "url": doc["url"],
                "sha256": doc["sha256"],
            })

        era_all_laws = laws_by_era.get(meta["id"], [])
        c_lo = sum(1 for x in era_all_laws if x["rank_code"] == "1290")
        c_ley = sum(1 for x in era_all_laws if x["rank_code"] == "1300")
        c_rdleg = sum(1 for x in era_all_laws if x["rank_code"] == "1310")
        c_rdl = sum(1 for x in era_all_laws if x["rank_code"] == "1320")
        c_tot = len(era_all_laws)
        span_yrs = max(1, (2026 if meta["id"] == "sanchez" else y1) - y0)

        eras_out.append({
            "id": meta["id"],
            "president": meta["president"],
            "party": meta["party"],
            "party_color": meta["party_color"],
            "band_tint": meta["band_tint"],
            "period_label": meta["period_label"],
            "start_year": y0,
            "end_year": y1,
            "legislatures": meta["legislatures"],
            "agenda": meta["agenda"],
            "votes": decrees,
            "elections": jec_by_era.get(meta["id"], []),
            "laws": laws,
            "law_counts": {
                "total": c_tot,
                "ley_organica": c_lo,
                "ley": c_ley,
                "rd_legislativo": c_rdleg,
                "rd_ley": c_rdl,
                "rdl_pct": round((c_rdl / c_tot) * 100.0, 1) if c_tot else 0.0,
                "per_year": round(c_tot / span_yrs, 1),
            },
            "economy": {
                "paro": _stats(_slice_series(oecd.get("UNR", {}), y0, y1)),
                "pib_real": _stats(_slice_series(oecd.get("GDPV_ANNPCT", {}), y0, y1)),
                "deuda": _stats(_slice_series(oecd.get("GGFLQ", {}), y0, y1)),
                "inflacion": _stats(_slice_series(oecd.get("PCP_YTYPCT", {}), y0, y1)),
                "deficit": _stats(_slice_series(oecd.get("NLGQ", {}), y0, y1)),
                "gasto": _stats(_slice_series(oecd.get("YPGTQ", {}), y0, y1)),
            },
        })

    timeline = {
        "paro": _slice_series(oecd.get("UNR", {}), 1982, 2025),
        "pib_real": _slice_series(oecd.get("GDPV_ANNPCT", {}), 1982, 2025),
        "deuda": _slice_series(oecd.get("GGFLQ", {}), 1982, 2025),
        "inflacion": _slice_series(oecd.get("PCP_YTYPCT", {}), 1982, 2025),
        "deficit": _slice_series(oecd.get("NLGQ", {}), 1982, 2025),
        "gasto": _slice_series(oecd.get("YPGTQ", {}), 1982, 2025),
    }

    src = obs.get("source") or {}
    return {
        "schema_version": 1,
        "span": "1982–2025",
        "eras": eras_out,
        "timeline": timeline,
        "all_laws": all_laws,
        "laws_source": laws_source,
        "oecd_source": {
            "publisher": src.get("publisher", "OCDE"),
            "title": src.get("title", ""),
            "url": src.get("url", ""),
            "release_date": obs.get("release_date", ""),
            "sha256": sha,
            "caveats": obs.get("caveats", ""),
        },
        "boe_count": len(boe_docs),
    }
