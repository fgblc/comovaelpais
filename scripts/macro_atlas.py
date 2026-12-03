#!/usr/bin/env python3
"""Genera site/src/data/macro_atlas.json exclusivamente desde observaciones verified + corpus/.

Lee las observaciones verificadas de indicadores desde SQLite/buckets, abre las
instantáneas JSON-stat inmutables de Eurostat en corpus/objects/<sha256>/text y
construye series históricas, desgloses por componentes y comparativas armonizadas
con la UE-27, Alemania, Francia, Italia y Portugal sin inventar ni un solo dato.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

GEO_ORDER = ["ES", "EU27_2020", "DE", "FR", "IT", "PT"]
GEO_LABELS = {
    "ES": "España",
    "EU27_2020": "UE-27",
    "DE": "Alemania",
    "FR": "Francia",
    "IT": "Italia",
    "PT": "Portugal",
}

GDP_COMPONENTS = [
    ("P31_S14_S15", "Consumo de hogares", "Lo que gastan las familias en bienes y servicios."),
    ("P3_S13", "Gasto público", "Consumo final de las Administraciones Públicas."),
    ("P51G", "Inversión (FBCF)", "Maquinaria, vivienda, infraestructuras y capital productivo."),
    ("P6", "Exportaciones", "Bienes y servicios vendidos al exterior (incluye turismo)."),
    ("P7", "Importaciones", "Bienes y servicios comprados al exterior (resta al PIB)."),
]

COFOG_LABELS = [
    ("GF10", "Protección social y pensiones"),
    ("GF07", "Sanidad"),
    ("GF01", "Servicios generales y deuda"),
    ("GF04", "Asuntos económicos e infraestructuras"),
    ("GF09", "Educación"),
    ("GF03", "Orden público y seguridad"),
    ("GF02", "Defensa"),
]

HICP_BASKET = [
    ("TOTAL", "Índice general (IPCA)"),
    ("CP-HI01", "Alimentos y bebidas no alcohólicas"),
    ("CP-HI04", "Vivienda, agua, luz y gas"),
    ("CP-HI07", "Transporte"),
]


class JsonStat:
    def __init__(self, data: dict[str, Any]) -> None:
        self.data = data
        self.dims: list[str] = list(data["id"])
        self.sizes: list[int] = list(data["size"])
        self.dim_meta: dict[str, Any] = data["dimension"]
        self.values: dict[str, Any] = data.get("value") or {}
        self.strides: dict[str, int] = {}
        acc = 1
        for d, sz in reversed(list(zip(self.dims, self.sizes))):
            self.strides[d] = acc
            acc *= sz
        t_idx = self.dim_meta["time"]["category"]["index"]
        self.times: list[str] = [k for k, _ in sorted(t_idx.items(), key=lambda kv: kv[1])]

    def get(self, coords: dict[str, str]) -> float | None:
        flat = 0
        for d in self.dims:
            cat_idx = self.dim_meta[d]["category"]["index"]
            if d in coords:
                if coords[d] not in cat_idx:
                    return None
                pos = cat_idx[coords[d]]
            else:
                pos = next(iter(cat_idx.values()))
            flat += pos * self.strides[d]
        val = self.values.get(str(flat))
        return None if val is None else round(float(val), 2)

    def series(self, fixed: dict[str, str]) -> list[dict[str, Any]]:
        out = []
        for t in self.times:
            v = self.get({**fixed, "time": t})
            if v is not None:
                out.append({"period": t, "value": v})
        return out

    def eu_comparison(self, fixed: dict[str, str], prefer_period: str | None = None) -> tuple[str | None, list[dict[str, Any]]]:
        """Devuelve el periodo más reciente con España y la mayoría de socios UE."""
        candidates = [prefer_period] + list(reversed(self.times)) if prefer_period else list(reversed(self.times))
        chosen_period = None
        chosen_rows: list[dict[str, Any]] = []
        for t in candidates:
            if not t:
                continue
            rows = []
            for g in GEO_ORDER:
                v = self.get({**fixed, "geo": g, "time": t})
                if v is not None:
                    rows.append({"geo": g, "label": GEO_LABELS[g], "value": v, "is_es": g == "ES", "is_eu": g == "EU27_2020"})
            has_es = any(r["geo"] == "ES" for r in rows)
            if has_es and len(rows) >= 4:
                chosen_period = t
                chosen_rows = rows
                break
            if has_es and not chosen_rows:
                chosen_period = t
                chosen_rows = rows
        return chosen_period, chosen_rows


def _load_snapshot_json(root: Path, obs: dict[str, Any] | None) -> JsonStat | None:
    if not obs:
        return None
    sha = (obs.get("source") or {}).get("sha256")
    if not sha:
        return None
    p = root / "corpus" / "objects" / sha / "text"
    if not p.is_file():
        return None
    return JsonStat(json.loads(p.read_text(encoding="utf-8")))


def _prov(ind: dict[str, Any] | None, obs: dict[str, Any] | None) -> dict[str, Any]:
    src = (obs or {}).get("source") or {}
    hl = (obs or {}).get("highlight") or {}
    return {
        "indicator_id": (ind or {}).get("id", ""),
        "observation_id": (obs or {}).get("id", ""),
        "serie": (ind or {}).get("serie", ""),
        "publisher": src.get("publisher", "Eurostat"),
        "url": src.get("url", ""),
        "release_date": (obs or {}).get("release_date", ""),
        "periodo": (obs or {}).get("periodo", ""),
        "sha256": src.get("sha256", ""),
        "quote": hl.get("quote", ""),
        "locator": hl.get("locator", ""),
        "caveats": (obs or {}).get("caveats") or (ind or {}).get("caveats") or "",
    }


def build_macro_atlas(
    root: Path,
    indicators: list[dict[str, Any]],
    observations: list[dict[str, Any]],
) -> dict[str, Any]:
    ind_map = {i.get("id"): i for i in indicators if i.get("id")}
    obs_by_ind: dict[str, list[dict[str, Any]]] = {}
    for o in observations:
        iid = o.get("indicator_id")
        if iid:
            obs_by_ind.setdefault(iid, []).append(o)
    latest_obs: dict[str, dict[str, Any]] = {}
    for iid, lst in obs_by_ind.items():
        lst.sort(key=lambda x: (str(x.get("periodo", "")), str(x.get("release_date", ""))))
        latest_obs[iid] = lst[-1]

    def load(iid: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None, JsonStat | None]:
        ind = ind_map.get(iid)
        obs = latest_obs.get(iid)
        return ind, obs, _load_snapshot_json(root, obs)

    # 1. CRECIMIENTO Y PIB
    ind_nom, obs_nom, _ = load("pib-nominal-es-eurostat")
    ind_q, obs_q, js_q = load("pib-crecimiento-real-trimestral")
    ind_a, obs_a, js_a = load("pib-crecimiento-real-anual")
    ind_w, obs_w, js_w = load("pib-componentes-peso")
    ind_cg, obs_cg, js_cg = load("pib-componentes-crecimiento")
    ind_pps, obs_pps, js_pps = load("pib-per-capita-pps")

    q_series = js_q.series({"geo": "ES", "na_item": "B1GQ"})[-12:] if js_q else []
    q_eu_period, q_eu = js_q.eu_comparison({"na_item": "B1GQ"}) if js_q else (None, [])

    a_series = js_a.series({"geo": "ES", "na_item": "B1GQ"}) if js_a else []
    a_eu_period, a_eu = js_a.eu_comparison({"na_item": "B1GQ"}) if js_a else (None, [])

    pps_series = js_pps.series({"geo": "ES"}) if js_pps else []
    pps_eu_period, pps_eu = js_pps.eu_comparison({}) if js_pps else (None, [])

    comp_period = (obs_w or {}).get("periodo") or "2025"
    comp_rows = []
    if js_w or js_cg:
        for code, label, desc in GDP_COMPONENTS:
            share = js_w.get({"geo": "ES", "na_item": code, "time": comp_period}) if js_w else None
            growth = js_cg.get({"geo": "ES", "na_item": code, "time": comp_period}) if js_cg else None
            if share is not None or growth is not None:
                comp_rows.append({
                    "code": code,
                    "label": label,
                    "desc": desc,
                    "share_pct": share,
                    "real_growth_pct": growth,
                })

    # 2. CUENTAS PÚBLICAS
    ind_gov, obs_gov, js_gov = load("gasto-publico-pib")
    ind_cof, obs_cof, js_cof = load("gasto-publico-cofog")
    ind_deb, obs_deb, js_deb = load("deuda-publica-pib")

    gov_period = (obs_gov or {}).get("periodo") or "2025"
    gov_te_es = js_gov.get({"geo": "ES", "na_item": "TE", "time": gov_period}) if js_gov else None
    gov_tr_es = js_gov.get({"geo": "ES", "na_item": "TR", "time": gov_period}) if js_gov else None
    gov_b9_es = js_gov.get({"geo": "ES", "na_item": "B9", "time": gov_period}) if js_gov else None
    gov_te_series = js_gov.series({"geo": "ES", "na_item": "TE"}) if js_gov else []
    gov_b9_series = js_gov.series({"geo": "ES", "na_item": "B9"}) if js_gov else []
    gov_te_eu_period, gov_te_eu = js_gov.eu_comparison({"na_item": "TE"}, gov_period) if js_gov else (None, [])
    gov_b9_eu_period, gov_b9_eu = js_gov.eu_comparison({"na_item": "B9"}, gov_period) if js_gov else (None, [])

    cof_period = (obs_cof or {}).get("periodo") or "2024"
    cofog_rows = []
    if js_cof:
        for code, label in COFOG_LABELS:
            es_v = js_cof.get({"geo": "ES", "cofog99": code, "time": cof_period})
            eu_v = js_cof.get({"geo": "EU27_2020", "cofog99": code, "time": cof_period})
            if es_v is not None:
                cofog_rows.append({"code": code, "label": label, "es": es_v, "eu27": eu_v})
        cofog_rows.sort(key=lambda r: -(r["es"] or 0))

    deb_series = js_deb.series({"geo": "ES", "na_item": "GD"}) if js_deb else []
    deb_eu_period, deb_eu = js_deb.eu_comparison({"na_item": "GD"}) if js_deb else (None, [])

    # 3. PRECIOS Y VIVIENDA
    ind_inf, obs_inf, js_inf = load("inflacion-ipca-interanual")
    ind_hpi, obs_hpi, js_hpi = load("precio-vivienda-hpi")

    inf_series = js_inf.series({"geo": "ES", "indic": "TOTAL"})[-18:] if js_inf else []
    inf_eu_period, inf_eu = js_inf.eu_comparison({"indic": "TOTAL"}) if js_inf else (None, [])
    inf_basket_period = None
    inf_basket = []
    if js_inf:
        for t in reversed(js_inf.times):
            rows = []
            for code, label in HICP_BASKET:
                es_v = js_inf.get({"geo": "ES", "indic": code, "time": t})
                eu_v = js_inf.get({"geo": "EU27_2020", "indic": code, "time": t})
                if es_v is not None:
                    rows.append({"code": code, "label": label, "es": es_v, "eu27": eu_v})
            if len(rows) >= 3:
                inf_basket_period = t
                inf_basket = rows
                break

    hpi_series = js_hpi.series({"geo": "ES", "purchase": "TOTAL"})[-14:] if js_hpi else []
    hpi_eu_period, hpi_eu = js_hpi.eu_comparison({"purchase": "TOTAL"}) if js_hpi else (None, [])

    # 4. EMPLEO
    ind_un, obs_un, js_un = load("paro-armonizado")
    un_series = js_un.series({"geo": "ES", "age": "TOTAL"})[-18:] if js_un else []
    un_eu_period, un_eu = js_un.eu_comparison({"age": "TOTAL"}) if js_un else (None, [])
    un_youth_period, un_youth_eu = js_un.eu_comparison({"age": "Y_LT25"}) if js_un else (None, [])
    un_youth_es = next((r["value"] for r in un_youth_eu if r["geo"] == "ES"), None)

    return {
        "schema_version": 1,
        "crecimiento": {
            "pib_nominal": {
                "value_meur": (obs_nom or {}).get("valor"),
                "period": (obs_nom or {}).get("periodo"),
                "prov": _prov(ind_nom, obs_nom),
            },
            "pib_real_trimestral": {
                "value": (obs_q or {}).get("valor"),
                "period": (obs_q or {}).get("periodo"),
                "eu_period": q_eu_period,
                "eu_comparison": q_eu,
                "series": q_series,
                "prov": _prov(ind_q, obs_q),
            },
            "pib_real_anual": {
                "value": (obs_a or {}).get("valor"),
                "period": (obs_a or {}).get("periodo"),
                "eu_period": a_eu_period,
                "eu_comparison": a_eu,
                "series": a_series,
                "prov": _prov(ind_a, obs_a),
            },
            "pib_per_capita_pps": {
                "value": (obs_pps or {}).get("valor"),
                "period": (obs_pps or {}).get("periodo"),
                "eu_period": pps_eu_period,
                "eu_comparison": pps_eu,
                "series": pps_series,
                "prov": _prov(ind_pps, obs_pps),
            },
            "componentes": {
                "period": comp_period,
                "items": comp_rows,
                "prov_share": _prov(ind_w, obs_w),
                "prov_growth": _prov(ind_cg, obs_cg),
            },
        },
        "cuentas_publicas": {
            "resumen": {
                "period": gov_period,
                "gasto_pib": gov_te_es,
                "ingresos_pib": gov_tr_es,
                "deficit_pib": gov_b9_es,
                "gasto_series": gov_te_series,
                "deficit_series": gov_b9_series,
                "gasto_eu_period": gov_te_eu_period,
                "gasto_eu": gov_te_eu,
                "deficit_eu_period": gov_b9_eu_period,
                "deficit_eu": gov_b9_eu,
                "prov": _prov(ind_gov, obs_gov),
            },
            "cofog": {
                "period": cof_period,
                "items": cofog_rows,
                "prov": _prov(ind_cof, obs_cof),
            },
            "deuda": {
                "value": (obs_deb or {}).get("valor"),
                "period": (obs_deb or {}).get("periodo"),
                "eu_period": deb_eu_period,
                "eu_comparison": deb_eu,
                "series": deb_series,
                "prov": _prov(ind_deb, obs_deb),
            },
        },
        "precios_vivienda": {
            "inflacion": {
                "value": (obs_inf or {}).get("valor"),
                "period": (obs_inf or {}).get("periodo"),
                "eu_period": inf_eu_period,
                "eu_comparison": inf_eu,
                "series": inf_series,
                "basket_period": inf_basket_period,
                "basket": inf_basket,
                "prov": _prov(ind_inf, obs_inf),
            },
            "vivienda": {
                "value": (obs_hpi or {}).get("valor"),
                "period": (obs_hpi or {}).get("periodo"),
                "eu_period": hpi_eu_period,
                "eu_comparison": hpi_eu,
                "series": hpi_series,
                "prov": _prov(ind_hpi, obs_hpi),
            },
        },
        "empleo": {
            "paro_total": {
                "value": (obs_un or {}).get("valor"),
                "period": (obs_un or {}).get("periodo"),
                "eu_period": un_eu_period,
                "eu_comparison": un_eu,
                "series": un_series,
                "prov": _prov(ind_un, obs_un),
            },
            "paro_juvenil": {
                "value": un_youth_es,
                "period": un_youth_period,
                "eu_comparison": un_youth_eu,
            },
        },
    }
