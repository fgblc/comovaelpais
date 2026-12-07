#!/usr/bin/env python3
"""Construye site/src/data/compare_atlas.json cruzando los 4 pilares del archivo
por tema ciudadano (10 áreas):
1. Promesas 29N (ledger/commitments, 12 partidos) + Compromisos Cumpliendo (XIV–XV).
2. Votaciones nominales del Congreso (XV Legislatura, 2.168 votaciones por grupo).
3. Leyes estatales consolidadas aprobadas en el BOE (1982–2026, 1.238 normas).
4. Indicadores oficiales verificados (Eurostat / OCDE, macro_atlas.json).
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

TOPICS_SPEC: list[dict[str, Any]] = [
    {
        "id": "vivienda",
        "titulo": "Vivienda y alquiler",
        "descripcion": "Acceso a la vivienda, regulación del alquiler, suelo, hipotecas y vivienda pública.",
        "commitment_topics": ["vivienda"],
        "keywords": ["vivienda", "alquiler", "arrendamiento", "hipoteca", "suelo", "inmobiliari", "desahucio", "okupa", "emancipacion", "rehabilitacion residencial"],
        "macro_keys": ["precios_vivienda"],
    },
    {
        "id": "pensiones",
        "titulo": "Pensiones y mayores",
        "descripcion": "Sostenibilidad del sistema público de pensiones, revalorización, jubilación y dependencia.",
        "commitment_topics": ["proteccion-social", "pensiones"],
        "keywords": ["pension", "jubilacion", "seguridad social", "dependencia", "mayores", "envejecimiento", "cotizacion", "ingreso minimo vital"],
        "macro_keys": ["pensiones_demografia"],
    },
    {
        "id": "empleo",
        "titulo": "Empleo, salarios y autónomos",
        "descripcion": "Mercado laboral, salario mínimo, jornada, contratación, paro y trabajadores autónomos.",
        "commitment_topics": ["empleo"],
        "keywords": ["empleo", "laboral", "salario", "smi", "jornada", "trabajador", "autonomo", "despido", "erte", "paro", "desempleo", "sindicat", "estatuto de los trabajadores"],
        "macro_keys": ["empleo_salarios"],
    },
    {
        "id": "impuestos",
        "titulo": "Impuestos, gasto y deuda",
        "descripcion": "IRPF, IVA, Sociedades, Presupuestos Generales del Estado, déficit y deuda pública.",
        "commitment_topics": ["impuestos-economia", "fiscalidad", "economia"],
        "keywords": ["impuesto", "irpf", "iva", "fiscal", "tributar", "presupuestos generales", "hacienda", "deuda publica", "deficit", "patrimonio", "sucesiones", "sociedades"],
        "macro_keys": ["cuentas_publicas", "crecimiento"],
    },
    {
        "id": "sanidad",
        "titulo": "Sanidad pública",
        "descripcion": "Sistema Nacional de Salud, atención primaria, listas de espera, farmacia y salud mental.",
        "commitment_topics": ["sanidad"],
        "keywords": ["sanidad", "salud", "hospital", "medic", "farmac", "atencion primaria", "salud mental", "vacun", "enfermer", "sistema nacional de salud"],
        "macro_keys": [],
    },
    {
        "id": "educacion",
        "titulo": "Educación y universidad",
        "descripcion": "Enseñanza obligatoria, formación profesional, becas, universidades e I+D.",
        "commitment_topics": ["educacion"],
        "keywords": ["educacion", "educativ", "universidad", "beca", "formacion profesional", "docente", "profesor", "escuela", "colegio", "ciencia", "investigacion", "lomloe", "lomce"],
        "macro_keys": [],
    },
    {
        "id": "energia",
        "titulo": "Energía, clima y campo",
        "descripcion": "Factura eléctrica, renovables, nuclear, transición ecológica, agua y sector agrario.",
        "commitment_topics": ["energia-campo", "energia", "medio-ambiente", "agricultura"],
        "keywords": ["energia", "electric", "renovable", "nuclear", "climatic", "emision", "agricult", "ganader", "pesca", "agua", "hidrolog", "hidrogeno", "combustible", "campo"],
        "macro_keys": ["precios_vivienda"],
    },
    {
        "id": "inmigracion",
        "titulo": "Inmigración y fronteras",
        "descripcion": "Política migratoria, extranjería, asilo, fronteras y acogida.",
        "commitment_topics": ["inmigracion"],
        "keywords": ["inmigracion", "migracion", "migrant", "extranjer", "asilo", "frontera", "regularizacion", "menores no acompanados", "proteccion internacional"],
        "macro_keys": [],
    },
    {
        "id": "justicia",
        "titulo": "Justicia, derechos y seguridad",
        "descripcion": "Poder judicial, Código Penal, seguridad ciudadana, transparencia, igualdad y violencia.",
        "commitment_topics": ["justicia-seguridad", "igualdad", "justicia"],
        "keywords": ["justicia", "penal", "judicial", "cgpj", "amnistia", "seguridad ciudadana", "policia", "guardia civil", "violencia", "igualdad", "corrupcion", "delito", "jueces"],
        "macro_keys": [],
    },
    {
        "id": "infraestructuras",
        "titulo": "Infraestructuras y transporte",
        "descripcion": "Ferrocarril, Cercanías, carreteras, puertos, aeropuertos y movilidad.",
        "commitment_topics": ["infraestructuras"],
        "keywords": ["transporte", "ferroviari", "cercanias", "tren", "renfe", "adif", "carretera", "autopista", "aeropuerto", "movilidad", "infraestructura", "corredor mediterraneo"],
        "macro_keys": [],
    },
]

# Map Congreso group name -> canonical party slug used in commitments
GROUP_TO_PARTY: dict[str, str] = {
    "PSOE": "psoe",
    "PP": "pp",
    "VOX": "vox",
    "SUMAR": "frente-amplio",
    "ERC": "erc",
    "Junts": "junts",
    "EH Bildu": "eh-bildu",
    "PNV": "pnv",
    "Mixto": "mixto",
}

PARTIES_ORDER = [
    {"id": "psoe", "name": "PSOE", "group": "PSOE", "color": "#c51b24"},
    {"id": "pp", "name": "PP", "group": "PP", "color": "#0055a4"},
    {"id": "vox", "name": "Vox", "group": "VOX", "color": "#4f8a2b"},
    {"id": "frente-amplio", "name": "Sumar / FA", "group": "SUMAR", "color": "#b81d6a"},
    {"id": "erc", "name": "ERC", "group": "ERC", "color": "#d49a1a"},
    {"id": "junts", "name": "Junts", "group": "Junts", "color": "#0f768a"},
    {"id": "eh-bildu", "name": "EH Bildu", "group": "EH Bildu", "color": "#188577"},
    {"id": "pnv", "name": "PNV", "group": "PNV", "color": "#2e7d32"},
]


def _norm(s: str) -> str:
    nfkd = unicodedata.normalize("NFD", (s or "").lower())
    return "".join(ch for ch in nfkd if unicodedata.category(ch) != "Mn")


def _matches_keywords(text_norm: str, kws: list[str]) -> bool:
    for kw in kws:
        if kw in text_norm:
            return True
    return False


def _fmt_es(v: float, digits: int = 1) -> str:
    return f"{v:,.{digits}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _extract_topic_metrics(macro: dict[str, Any] | None, topic_id: str) -> list[dict[str, str]]:
    if not macro:
        return []
    out: list[dict[str, str]] = []
    try:
        if topic_id == "vivienda":
            pv = macro.get("precios_vivienda") or {}
            v = pv.get("vivienda") or {}
            if v.get("value") is not None:
                sign = "+" if v["value"] > 0 else ""
                out.append({"label": "Precio vivienda (interanual)", "value": f"{sign}{_fmt_es(v['value'])} %", "period": str(v.get("period", "")), "source": "Eurostat"})
            hog = macro.get("hogares") or {}
            sc = hog.get("alquiler_sobreesfuerzo") or {}
            if sc.get("value") is not None:
                out.append({"label": "Sobreesfuerzo alquiler (>40%)", "value": f"{_fmt_es(sc['value'])} %", "period": str(sc.get("period", "")), "source": "Eurostat"})
            em = hog.get("emancipacion") or {}
            if em.get("value") is not None:
                out.append({"label": "Edad media emancipación", "value": f"{_fmt_es(em['value'])} años", "period": str(em.get("period", "")), "source": "Eurostat"})
        elif topic_id == "pensiones":
            pen = macro.get("pensiones") or {}
            gt = pen.get("gasto_total") or {}
            if gt.get("value") is not None:
                out.append({"label": "Gasto en pensiones (% PIB)", "value": f"{_fmt_es(gt['value'])} %", "period": str(gt.get("period", "")), "source": "Eurostat"})
            su = pen.get("sustitucion") or {}
            if su.get("value") is not None:
                out.append({"label": "Tasa de sustitución", "value": f"{_fmt_es(su['value'])} %", "period": str(su.get("period", "")), "source": "Eurostat"})
            dm = pen.get("demografia") or {}
            if dm.get("value") is not None:
                out.append({"label": "Población 65+ (% total)", "value": f"{_fmt_es(dm['value'])} %", "period": str(dm.get("period", "")), "source": "Eurostat"})
        elif topic_id == "empleo":
            emp = macro.get("empleo") or {}
            pa = emp.get("paro_total") or {}
            if pa.get("value") is not None:
                out.append({"label": "Tasa de paro", "value": f"{_fmt_es(pa['value'])} %", "period": str(pa.get("period", "")), "source": "Eurostat"})
            pj = emp.get("paro_juvenil") or {}
            if pj.get("value") is not None:
                out.append({"label": "Paro juvenil (<25)", "value": f"{_fmt_es(pj['value'])} %", "period": str(pj.get("period", "")), "source": "Eurostat"})
            sal = (macro.get("hogares") or {}).get("salarios") or {}
            if sal.get("value") is not None:
                out.append({"label": "Salario medio anual", "value": f"{_fmt_es(sal['value'], 0)} €", "period": str(sal.get("period", "")), "source": "Eurostat"})
        elif topic_id == "impuestos":
            cp = macro.get("cuentas_publicas") or {}
            d = cp.get("deuda") or {}
            if d.get("value") is not None:
                out.append({"label": "Deuda pública (% PIB)", "value": f"{_fmt_es(d['value'])} %", "period": str(d.get("period", "")), "source": "Eurostat"})
            r = cp.get("resumen") or {}
            if r.get("gasto_pib") is not None:
                out.append({"label": "Gasto público (% PIB)", "value": f"{_fmt_es(r['gasto_pib'])} %", "period": str(r.get("period", "")), "source": "Eurostat"})
            if r.get("deficit_pib") is not None:
                out.append({"label": "Déficit público (% PIB)", "value": f"{_fmt_es(r['deficit_pib'])} %", "period": str(r.get("period", "")), "source": "Eurostat"})
        elif topic_id == "energia":
            pv = macro.get("precios_vivienda") or {}
            inf = pv.get("inflacion") or {}
            if inf.get("value") is not None:
                out.append({"label": "Inflación armonizada (IPCA)", "value": f"{_fmt_es(inf['value'])} %", "period": str(inf.get("period", "")), "source": "Eurostat"})
    except Exception:
        pass
    return out


def build_compare_atlas(
    root: Path,
    commitments: list[dict[str, Any]],
    macro_atlas: dict[str, Any] | None,
    history_atlas: dict[str, Any] | None,
    votes_atlas: dict[str, Any] | None,
) -> dict[str, Any]:
    verified_commitments = [c for c in commitments if c.get("status") == "verified"]
    all_laws = (history_atlas or {}).get("all_laws") or []
    all_votes = (votes_atlas or {}).get("votes") or []
    cumpliendo_list = ((history_atlas or {}).get("cumpliendo") or {}).get("commitments") or []

    # Pre-normalize text for fast deterministic topic matching
    norm_votes = [(v, _norm(f"{v.get('titulo','')} {v.get('tipo','')}")) for v in all_votes]
    norm_laws = [(lw, _norm(lw.get("title", ""))) for lw in all_laws]
    norm_cump = [(c, _norm(f"{c.get('text','')} {c.get('theme','')}")) for c in cumpliendo_list]

    topics_out: list[dict[str, Any]] = []

    for spec in TOPICS_SPEC:
        tid = spec["id"]
        ct_set = set(spec["commitment_topics"])
        kws = spec["keywords"]

        # 1. Verified 29N promises matching topic
        t_proms = []
        prom_by_party: Counter[str] = Counter()
        for c in verified_commitments:
            c_topics = set(c.get("topic") or [])
            pid = (c.get("attribution") or {}).get("party_actor_id") or ""
            txt = c.get("promise") or c.get("claim") or ""
            if (c_topics & ct_set) or _matches_keywords(_norm(txt), kws):
                prom_by_party[pid] += 1
                t_proms.append({
                    "id": c.get("id", ""),
                    "party": pid,
                    "text": txt,
                    "quote": ((c.get("highlight") or {}).get("quote") or "")[:180],
                    "url": (c.get("source") or {}).get("url", ""),
                })

        # Keep balanced top promises ordered by major parliamentary parties first (PSOE, PP, Vox, Sumar, ERC, Junts, Bildu, PNV...)
        party_rank = {p["id"]: i for i, p in enumerate(PARTIES_ORDER)}
        t_proms.sort(key=lambda p: (party_rank.get(p["party"], 99), p["party"], p["id"]))
        proms_sample: list[dict[str, Any]] = []
        per_p: Counter[str] = Counter()
        for p in t_proms:
            if per_p[p["party"]] < 4:
                per_p[p["party"]] += 1
                proms_sample.append(p)

        # Cumpliendo government promises matching topic
        t_cump = [c for c, nt in norm_cump if _matches_keywords(nt, kws)]

        # 2. Congress XV-Legislature roll-call votes matching topic
        t_votes = [v for v, nt in norm_votes if _matches_keywords(nt, kws)]
        party_vote_stats: dict[str, dict[str, Any]] = {}
        for pinfo in PARTIES_ORDER:
            g = pinfo["group"]
            si_n = no_n = ab_n = 0
            for v in t_votes:
                st = (v.get("grupos") or {}).get(g)
                if not st:
                    continue
                if st[0] == "S":
                    si_n += 1
                elif st[0] == "N":
                    no_n += 1
                elif st[0] == "A":
                    ab_n += 1
            tot_g = si_n + no_n + ab_n
            party_vote_stats[pinfo["id"]] = {
                "group": g,
                "votes": tot_g,
                "si": si_n,
                "no": no_n,
                "abst": ab_n,
                "pct_si": round((si_n / tot_g) * 100.0, 1) if tot_g else 0.0,
                "pct_no": round((no_n / tot_g) * 100.0, 1) if tot_g else 0.0,
            }

        # Prioritize RDL & Law votes first, then newest
        cat_prio = {"rdl": 0, "ley": 1, "pnl": 2, "otros": 3}
        t_votes_sorted = sorted(
            t_votes,
            key=lambda v: (cat_prio.get(v.get("cat", "otros"), 3), -int(v.get("fecha", "0000-00-00").replace("-", "") or 0)),
        )
        votes_sample = [
            {
                "id": v["id"],
                "fecha": v["fecha"],
                "sesion": v["sesion"],
                "cat": v["cat"],
                "titulo": v["titulo"],
                "resultado": v["resultado"],
                "si": v["si"],
                "no": v["no"],
                "abst": v["abst"],
                "pdf_url": v.get("pdf_url", ""),
                "fuente_url": v.get("fuente_url", ""),
                "grupos": {k: val[0] for k, val in (v.get("grupos") or {}).items()},
            }
            for v in t_votes_sorted[:18]
        ]

        # 3. Enacted BOE consolidated laws matching topic (total 44y + scoped by XV and XIV legislatures)
        t_laws = [lw for lw, nt in norm_laws if _matches_keywords(nt, kws)]
        t_laws_rdl = sum(1 for lw in t_laws if lw.get("rank_code") == "1320")
        t_laws_xv = [lw for lw in t_laws if lw.get("legislature") == "XV"]
        t_laws_xiv = [lw for lw in t_laws if lw.get("legislature") == "XIV"]

        def _fmt_law(lw: dict[str, Any]) -> dict[str, Any]:
            return {
                "id": lw["id"],
                "date": lw["date"],
                "era": lw["era"],
                "legislature": lw.get("legislature", ""),
                "rank": lw["rank"],
                "rank_code": lw["rank_code"],
                "title": lw["title"],
                "vigente": lw["vigente"],
                "url": lw["url"],
            }

        laws_sample = [_fmt_law(lw) for lw in t_laws[:16]]
        laws_xv_sample = [_fmt_law(lw) for lw in t_laws_xv[:14]]
        laws_xiv_sample = [_fmt_law(lw) for lw in t_laws_xiv[:14]]

        t_cump_xv = [c for c in t_cump if c.get("leg") == "XV"]
        t_cump_xiv = [c for c in t_cump if c.get("leg") == "XIV"]

        # 4. Official Eurostat / OCDE metrics
        metrics = _extract_topic_metrics(macro_atlas, tid)

        topics_out.append({
            "id": tid,
            "titulo": spec["titulo"],
            "descripcion": spec["descripcion"],
            "counts": {
                "promises_29n": len(t_proms),
                "promises_cumpliendo": len(t_cump),
                "promises_cump_xv": len(t_cump_xv),
                "promises_cump_xiv": len(t_cump_xiv),
                "votes_xv": len(t_votes),
                "laws_boe": len(t_laws),
                "laws_rdl": t_laws_rdl,
                "laws_xv": len(t_laws_xv),
                "laws_xv_rdl": sum(1 for lw in t_laws_xv if lw.get("rank_code") == "1320"),
                "laws_xiv": len(t_laws_xiv),
                "laws_xiv_rdl": sum(1 for lw in t_laws_xiv if lw.get("rank_code") == "1320"),
            },
            "promises_by_party": dict(prom_by_party),
            "party_vote_stats": party_vote_stats,
            "promises_sample": proms_sample,
            "cumpliendo_sample": [
                {"leg": c["leg"], "text": c["text"], "status": c["status"], "origin": c["origin"]}
                for c in t_cump[:10]
            ],
            "cumpliendo_xv_sample": [
                {"leg": c["leg"], "text": c["text"], "status": c["status"], "origin": c["origin"]}
                for c in t_cump_xv[:12]
            ],
            "cumpliendo_xiv_sample": [
                {"leg": c["leg"], "text": c["text"], "status": c["status"], "origin": c["origin"]}
                for c in t_cump_xiv[:14]
            ],
            "votes_sample": votes_sample,
            "laws_sample": laws_sample,
            "laws_xv_sample": laws_xv_sample,
            "laws_xiv_sample": laws_xiv_sample,
            "metrics": metrics,
        })

    return {
        "schema_version": 1,
        "parties": PARTIES_ORDER,
        "totals": {
            "promises_29n": len(verified_commitments),
            "promises_cumpliendo": len(cumpliendo_list),
            "votes_xv": len(all_votes),
            "laws_boe": len(all_laws),
        },
        "topics": topics_out,
    }
