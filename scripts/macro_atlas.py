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

OECD_ORDER = ["ESP", "EA17", "USA", "CHN", "GBR", "JPN"]
OECD_LABELS = {
    "ESP": "España",
    "EA17": "Eurozona",
    "USA": "EE. UU.",
    "CHN": "China",
    "GBR": "Reino Unido",
    "JPN": "Japón",
}

CUM_PRICE_ITEMS = [
    ("CP01", "Alimentos y bebidas"),
    ("CP045", "Electricidad, gas y combustibles"),
    ("CP00", "Cesta general (IPCA)"),
    ("CP041", "Alquileres efectivos"),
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


def _load_snapshot_raw(root: Path, obs: dict[str, Any] | None) -> dict[str, Any] | None:
    if not obs:
        return None
    sha = (obs.get("source") or {}).get("sha256")
    if not sha:
        return None
    p = root / "corpus" / "objects" / sha / "text"
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def _parse_oecd_global(raw: dict[str, Any] | None) -> dict[str, Any] | None:
    if not raw or "data" not in raw:
        return None
    struct = raw["data"]["structure"]
    c_vals = [x["id"] for x in struct["dimensions"]["series"][0]["values"]]
    m_vals = [x["id"] for x in struct["dimensions"]["series"][1]["values"]]
    t_vals = [x["id"] for x in struct["dimensions"]["observation"][0]["values"]]

    grid: dict[str, dict[str, dict[str, float]]] = {}
    for k, s in raw["data"]["dataSets"][0].get("series", {}).items():
        parts = [int(x) for x in k.split(":")]
        c, m = c_vals[parts[0]], m_vals[parts[1]]
        obs = s.get("observations", {})
        pts = {t_vals[int(ti)]: round(float(v[0]), 1) for ti, v in obs.items() if v and v[0] is not None}
        if pts:
            grid.setdefault(m, {})[c] = pts

    def rows_for(measure: str, fallback_measure: str | None = None, year: str = "2025") -> list[dict[str, Any]]:
        out = []
        for c in OECD_ORDER:
            val = (grid.get(measure, {}).get(c) or {}).get(year)
            if val is None and fallback_measure:
                val = (grid.get(fallback_measure, {}).get(c) or {}).get(year)
            if val is not None:
                out.append({
                    "geo": c,
                    "label": OECD_LABELS[c],
                    "value": val,
                    "is_es": c == "ESP",
                    "is_eu": c == "EA17",
                })
        return out

    return {
        "period": "2025",
        "pib_pc_ppa": rows_for("GDPVD_CAP"),
        "pib_crecimiento": rows_for("GDPV_ANNPCT"),
        "inflacion": rows_for("CPIH_YTYPCT", "CPI_YTYPCT"),
        "paro": rows_for("UNR"),
        "gasto_publico": rows_for("YPGTQ"),
        "deficit": rows_for("NLGQ"),
        "deuda_bruta": rows_for("GGFLQ"),
        "ahorro_hogares": rows_for("SRATIO"),
    }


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
    ind_nom, obs_nom, js_nom = load("pib-nominal-es-eurostat")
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
    ind_deb_m, obs_deb_m, js_deb_m = load("deuda-publica-meur")
    ind_gov_m, obs_gov_m, js_gov_m = load("cuentas-publicas-meur")
    ind_int, obs_int, js_int = load("intereses-deuda-pib")

    # 2B. Financiación del gasto público (impuestos/ingresos vs déficit financiado con deuda)
    #     y comparativa anual Δ PIB (M€) vs Δ Deuda pública bruta (M€) (2019-2025).
    financiacion_anual = []
    if js_gov_m:
        for yr in ["2019", "2020", "2021", "2022", "2023", "2024", "2025"]:
            te = js_gov_m.get({"geo": "ES", "na_item": "TE", "time": yr})
            tr = js_gov_m.get({"geo": "ES", "na_item": "TR", "time": yr})
            b9 = js_gov_m.get({"geo": "ES", "na_item": "B9", "time": yr})
            d41 = js_gov_m.get({"geo": "ES", "na_item": "D41PAY", "time": yr})
            te_pct = js_gov.get({"geo": "ES", "na_item": "TE", "time": yr}) if js_gov else None
            tr_pct = js_gov.get({"geo": "ES", "na_item": "TR", "time": yr}) if js_gov else None
            b9_pct = js_gov.get({"geo": "ES", "na_item": "B9", "time": yr}) if js_gov else None
            if te is not None and tr is not None and b9 is not None:
                debt_funded = max(0.0, round(-b9, 1))
                debt_share_of_spending = round((debt_funded / te) * 100.0, 1) if te > 0 else 0.0
                financiacion_anual.append({
                    "year": yr,
                    "gasto_meur": te,
                    "ingresos_meur": tr,
                    "deficit_meur": debt_funded,
                    "intereses_meur": d41,
                    "gasto_pib": te_pct,
                    "ingresos_pib": tr_pct,
                    "deficit_pib": round(-b9_pct, 2) if b9_pct is not None else None,
                    "pct_gasto_con_deuda": debt_share_of_spending,
                    "pct_gasto_con_ingresos": round(100.0 - debt_share_of_spending, 1),
                })

    pib_vs_deuda = []
    if js_nom and js_deb_m:
        for yr in ["2019", "2020", "2021", "2022", "2023", "2024", "2025"]:
            prev = str(int(yr) - 1)
            gdp_now = js_nom.get({"geo": "ES", "na_item": "B1GQ", "time": yr})
            gdp_prev = js_nom.get({"geo": "ES", "na_item": "B1GQ", "time": prev})
            deb_now = js_deb_m.get({"geo": "ES", "na_item": "GD", "time": yr})
            deb_prev = js_deb_m.get({"geo": "ES", "na_item": "GD", "time": prev})
            def_m = js_gov_m.get({"geo": "ES", "na_item": "B9", "time": yr}) if js_gov_m else None
            if None not in (gdp_now, gdp_prev, deb_now, deb_prev):
                pib_vs_deuda.append({
                    "year": yr,
                    "delta_pib_bn": round((gdp_now - gdp_prev) / 1000.0, 1),
                    "delta_deuda_bn": round((deb_now - deb_prev) / 1000.0, 1),
                    "deficit_bn": round((-def_m) / 1000.0, 1) if def_m is not None else None,
                    "pib_bn": round(gdp_now / 1000.0, 1),
                    "deuda_bn": round(deb_now / 1000.0, 1),
                })

    int_eu_period, int_eu = js_int.eu_comparison({"na_item": "D41PAY"}) if js_int else (None, [])
    int_series = js_int.series({"geo": "ES", "na_item": "D41PAY"}) if js_int else []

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

    # 5. ECONOMÍA DE LOS HOGARES (Renta real, salarios, precios acumulados, vivienda y estrés financiero)
    ind_rd, obs_rd, js_rd = load("renta-disponible-real-pc")
    ind_rpps, obs_rpps, js_rpps = load("renta-disponible-pps")
    ind_med, obs_med, js_med = load("renta-mediana-neta")
    ind_sal, obs_sal, js_sal = load("salario-neto-anual")
    ind_tax, obs_tax, js_tax = load("cuna-fiscal-salario")
    ind_smi, obs_smi, js_smi = load("salario-minimo-smi")
    ind_sav, obs_sav, js_sav = load("ahorro-hogares")
    ind_cum, obs_cum, js_cum = load("precios-acumulados-2019")
    ind_rent, obs_rent, js_rent = load("sobreesfuerzo-alquiler")
    ind_eman, obs_eman, js_eman = load("edad-emancipacion")
    ind_ends, obs_ends, js_ends = load("dificultad-fin-de-mes")
    ind_unex, obs_unex, js_unex = load("sin-colchon-imprevistos")
    ind_wp, obs_wp, js_wp = load("trabajadores-pobres")
    ind_ar, obs_ar, js_ar = load("riesgo-pobreza-arope")

    rd_series = js_rd.series({"geo": "ES"}) if js_rd else []
    rd_eu_period, rd_eu = js_rd.eu_comparison({}) if js_rd else (None, [])

    rpps_series = js_rpps.series({"geo": "ES"}) if js_rpps else []
    rpps_eu_period, rpps_eu = js_rpps.eu_comparison({}) if js_rpps else (None, [])

    med_eur_series = js_med.series({"geo": "ES", "unit": "EUR"}) if js_med else []
    med_eur_eu_period, med_eur_eu = js_med.eu_comparison({"unit": "EUR"}) if js_med else (None, [])
    med_pps_eu_period, med_pps_eu = js_med.eu_comparison({"unit": "PPS"}) if js_med else (None, [])
    med_pps_es = next((r["value"] for r in med_pps_eu if r["geo"] == "ES"), None)

    sal_series = js_sal.series({"geo": "ES"}) if js_sal else []
    sal_eu_period, sal_eu = js_sal.eu_comparison({}) if js_sal else (None, [])

    tax_series = js_tax.series({"geo": "ES"}) if js_tax else []
    tax_eu_period, tax_eu = js_tax.eu_comparison({}) if js_tax else (None, [])

    smi_series = js_smi.series({"geo": "ES"}) if js_smi else []
    smi_eu_period, smi_eu = js_smi.eu_comparison({}) if js_smi else (None, [])

    sav_series = js_sav.series({"geo": "ES", "sector": "S14_S15"}) if js_sav else []
    sav_eu_period, sav_eu = js_sav.eu_comparison({"sector": "S14_S15"}) if js_sav else (None, [])

    # Cumulative price jump since 2019 average (= 100) for Spain & UE-27
    cum_items = []
    cum_latest_period = None
    if js_cum:
        t_2019 = [t for t in js_cum.times if t.startswith("2019-")]
        for code, label in CUM_PRICE_ITEMS:
            es_pts = js_cum.series({"geo": "ES", "coicop": code})
            eu_pts = js_cum.series({"geo": "EU27_2020", "coicop": code})
            es_19_vals = [js_cum.get({"geo": "ES", "coicop": code, "time": t}) for t in t_2019]
            es_19_vals = [v for v in es_19_vals if v is not None]
            eu_19_vals = [js_cum.get({"geo": "EU27_2020", "coicop": code, "time": t}) for t in t_2019]
            eu_19_vals = [v for v in eu_19_vals if v is not None]
            if es_pts and es_19_vals:
                es_base = sum(es_19_vals) / len(es_19_vals)
                es_last = es_pts[-1]
                cum_latest_period = es_last["period"]
                es_pct = round(((es_last["value"] / es_base) - 1.0) * 100.0, 1)
                eu_pct = None
                if eu_pts and eu_19_vals:
                    eu_base = sum(eu_19_vals) / len(eu_19_vals)
                    eu_last = next((p for p in reversed(eu_pts) if p["period"] == es_last["period"]), eu_pts[-1])
                    eu_pct = round(((eu_last["value"] / eu_base) - 1.0) * 100.0, 1)
                # Yearly Dec / latest snapshots rebased to 2019=100 for clean trend line
                yearly = []
                for yr in ["2019", "2020", "2021", "2022", "2023", "2024", "2025"]:
                    yr_vals = [p["value"] for p in es_pts if p["period"].startswith(yr + "-")]
                    if yr_vals:
                        yearly.append({"period": yr, "value": round((sum(yr_vals) / len(yr_vals) / es_base) * 100.0, 1)})
                cum_items.append({
                    "code": code,
                    "label": label,
                    "es_pct_since_2019": es_pct,
                    "eu_pct_since_2019": eu_pct,
                    "yearly_index_2019": yearly,
                })

    rent_series = js_rent.series({"geo": "ES", "tenure": "RENT_MKT"}) if js_rent else []
    rent_eu_period, rent_eu = js_rent.eu_comparison({"tenure": "RENT_MKT"}) if js_rent else (None, [])

    eman_series = js_eman.series({"geo": "ES"}) if js_eman else []
    eman_eu_period, eman_eu = js_eman.eu_comparison({}) if js_eman else (None, [])

    # Difficulty making ends meet = GRT ("con mucha dificultad") + DIF ("con dificultad")
    ends_series = []
    ends_eu_period = None
    ends_eu = []
    if js_ends:
        for t in js_ends.times:
            grt = js_ends.get({"geo": "ES", "lev_diff": "GRT", "time": t})
            dif = js_ends.get({"geo": "ES", "lev_diff": "DIF", "time": t})
            if grt is not None and dif is not None:
                ends_series.append({"period": t, "value": round(grt + dif, 1), "great": grt, "some": dif})
        for t in reversed(js_ends.times):
            rows = []
            for g in GEO_ORDER:
                grt = js_ends.get({"geo": g, "lev_diff": "GRT", "time": t})
                dif = js_ends.get({"geo": g, "lev_diff": "DIF", "time": t})
                if grt is not None and dif is not None:
                    rows.append({"geo": g, "label": GEO_LABELS[g], "value": round(grt + dif, 1), "great": grt, "is_es": g == "ES", "is_eu": g == "EU27_2020"})
            if any(r["geo"] == "ES" for r in rows) and len(rows) >= 4:
                ends_eu_period = t
                ends_eu = rows
                break

    unex_series = js_unex.series({"geo": "ES"}) if js_unex else []
    unex_eu_period, unex_eu = js_unex.eu_comparison({}) if js_unex else (None, [])

    wp_series = js_wp.series({"geo": "ES"}) if js_wp else []
    wp_eu_period, wp_eu = js_wp.eu_comparison({}) if js_wp else (None, [])

    ar_series = js_ar.series({"geo": "ES", "age": "TOTAL"}) if js_ar else []
    ar_eu_period, ar_eu = js_ar.eu_comparison({"age": "TOTAL"}) if js_ar else (None, [])
    ar_ages = []
    if js_ar and ar_eu_period:
        for code, lbl in [("Y_LT18", "Menores de 18 años"), ("Y18-64", "Adultos (18–64 años)"), ("Y_GE65", "Mayores de 65 años")]:
            es_v = js_ar.get({"geo": "ES", "age": code, "time": ar_eu_period})
            eu_v = js_ar.get({"geo": "EU27_2020", "age": code, "time": ar_eu_period})
            if es_v is not None:
                ar_ages.append({"code": code, "label": lbl, "es": es_v, "eu27": eu_v})

    # 6. PENSIONES Y DEMOGRAFÍA
    ind_pen, obs_pen, js_pen = load("gasto-pensiones-total")
    ind_rep, obs_rep, js_rep = load("tasa-sustitucion-pensiones")
    ind_rel, obs_rel, js_rel = load("renta-mayores-vs-menores")
    ind_dep, obs_dep, js_dep = load("dependencia-mayores")
    ind_prj, obs_prj, js_prj = load("proyeccion-dependencia-2050")

    pen_gdp_series = js_pen.series({"geo": "ES", "unit": "PC_GDP"}) if js_pen else []
    pen_eur_series = js_pen.series({"geo": "ES", "unit": "MIO_EUR"}) if js_pen else []
    pen_eu_period, pen_eu = js_pen.eu_comparison({"unit": "PC_GDP"}) if js_pen else (None, [])
    pen_eur_latest = pen_eur_series[-1] if pen_eur_series else None

    rep_series = [{"period": p["period"], "value": round(p["value"] * 100.0, 1)} for p in (js_rep.series({"geo": "ES"}) if js_rep else [])]
    rep_eu_period, rep_eu_raw = js_rep.eu_comparison({}) if js_rep else (None, [])
    rep_eu = [{**r, "value": round(r["value"] * 100.0, 1)} for r in rep_eu_raw]

    rel_series = js_rel.series({"geo": "ES"}) if js_rel else []
    rel_eu_period, rel_eu = js_rel.eu_comparison({}) if js_rel else (None, [])

    dep_series = js_dep.series({"geo": "ES", "indic_de": "OLDDEP1"}) if js_dep else []
    dep_eu_period, dep_eu = js_dep.eu_comparison({"indic_de": "OLDDEP1"}) if js_dep else (None, [])
    pop65_es = js_dep.get({"geo": "ES", "indic_de": "PC_Y65_MAX", "time": dep_eu_period}) if (js_dep and dep_eu_period) else None
    pop65_eu = js_dep.get({"geo": "EU27_2020", "indic_de": "PC_Y65_MAX", "time": dep_eu_period}) if (js_dep and dep_eu_period) else None

    prj_milestones = []
    prj_2050_eu = []
    if js_prj:
        for yr in ["2025", "2030", "2035", "2040", "2045", "2050"]:
            es_v = js_prj.get({"geo": "ES", "indic_de": "OLDDEP1", "time": yr})
            eu_v = js_prj.get({"geo": "EU27_2020", "indic_de": "OLDDEP1", "time": yr})
            if es_v is not None:
                prj_milestones.append({
                    "year": yr,
                    "es": es_v,
                    "eu27": eu_v,
                    "es_activos_por_mayor": round(100.0 / es_v, 2) if es_v > 0 else None,
                    "eu_activos_por_mayor": round(100.0 / eu_v, 2) if (eu_v and eu_v > 0) else None,
                })
        _, prj_2050_eu = js_prj.eu_comparison({"indic_de": "OLDDEP1"}, "2050")

    # 7. COMPARATIVA GLOBAL OCDE (España vs Eurozona, EE. UU., China, Reino Unido y Japón)
    ind_oecd = ind_map.get("comparativa-global-ocde")
    obs_oecd = latest_obs.get("comparativa-global-ocde")
    oecd_global = _parse_oecd_global(_load_snapshot_raw(root, obs_oecd))
    if oecd_global:
        oecd_global["prov"] = _prov(ind_oecd, obs_oecd)

    return {
        "schema_version": 1,
        "hogares": {
            "renta_real_pc": {
                "value": (obs_rd or {}).get("valor"),
                "period": (obs_rd or {}).get("periodo"),
                "eu_period": rd_eu_period,
                "eu_comparison": rd_eu,
                "series": rd_series,
                "prov": _prov(ind_rd, obs_rd),
            },
            "renta_pps": {
                "value": (obs_rpps or {}).get("valor"),
                "period": (obs_rpps or {}).get("periodo"),
                "eu_period": rpps_eu_period,
                "eu_comparison": rpps_eu,
                "series": rpps_series,
                "prov": _prov(ind_rpps, obs_rpps),
            },
            "renta_mediana": {
                "value_eur": (obs_med or {}).get("valor"),
                "value_pps": med_pps_es,
                "period": (obs_med or {}).get("periodo"),
                "eu_period": med_pps_eu_period or med_eur_eu_period,
                "eu_comparison_pps": med_pps_eu,
                "eu_comparison_eur": med_eur_eu,
                "series_eur": med_eur_series,
                "prov": _prov(ind_med, obs_med),
            },
            "salarios": {
                "neto_anual": {
                    "value": (obs_sal or {}).get("valor"),
                    "period": (obs_sal or {}).get("periodo"),
                    "eu_period": sal_eu_period,
                    "eu_comparison": sal_eu,
                    "series": sal_series,
                    "prov": _prov(ind_sal, obs_sal),
                },
                "cuna_fiscal": {
                    "value": (obs_tax or {}).get("valor"),
                    "period": (obs_tax or {}).get("periodo"),
                    "eu_period": tax_eu_period,
                    "eu_comparison": tax_eu,
                    "series": tax_series,
                    "prov": _prov(ind_tax, obs_tax),
                },
                "smi": {
                    "value": (obs_smi or {}).get("valor"),
                    "period": (obs_smi or {}).get("periodo"),
                    "eu_period": smi_eu_period,
                    "eu_comparison": smi_eu,
                    "series": smi_series,
                    "prov": _prov(ind_smi, obs_smi),
                },
            },
            "ahorro": {
                "value": (obs_sav or {}).get("valor"),
                "period": (obs_sav or {}).get("periodo"),
                "eu_period": sav_eu_period,
                "eu_comparison": sav_eu,
                "series": sav_series,
                "prov": _prov(ind_sav, obs_sav),
            },
            "precios_acumulados": {
                "period": cum_latest_period,
                "items": cum_items,
                "prov": _prov(ind_cum, obs_cum),
            },
            "alquiler_sobreesfuerzo": {
                "value": (obs_rent or {}).get("valor"),
                "period": (obs_rent or {}).get("periodo"),
                "eu_period": rent_eu_period,
                "eu_comparison": rent_eu,
                "series": rent_series,
                "prov": _prov(ind_rent, obs_rent),
            },
            "emancipacion": {
                "value": (obs_eman or {}).get("valor"),
                "period": (obs_eman or {}).get("periodo"),
                "eu_period": eman_eu_period,
                "eu_comparison": eman_eu,
                "series": eman_series,
                "prov": _prov(ind_eman, obs_eman),
            },
            "fin_de_mes": {
                "value": ends_series[-1]["value"] if ends_series else None,
                "great_difficulty": ends_series[-1]["great"] if ends_series else None,
                "period": ends_series[-1]["period"] if ends_series else None,
                "eu_period": ends_eu_period,
                "eu_comparison": ends_eu,
                "series": ends_series,
                "prov": _prov(ind_ends, obs_ends),
            },
            "imprevistos": {
                "value": (obs_unex or {}).get("valor"),
                "period": (obs_unex or {}).get("periodo"),
                "eu_period": unex_eu_period,
                "eu_comparison": unex_eu,
                "series": unex_series,
                "prov": _prov(ind_unex, obs_unex),
            },
            "trabajadores_pobres": {
                "value": (obs_wp or {}).get("valor"),
                "period": (obs_wp or {}).get("periodo"),
                "eu_period": wp_eu_period,
                "eu_comparison": wp_eu,
                "series": wp_series,
                "prov": _prov(ind_wp, obs_wp),
            },
            "arope": {
                "value": (obs_ar or {}).get("valor"),
                "period": (obs_ar or {}).get("periodo"),
                "eu_period": ar_eu_period,
                "eu_comparison": ar_eu,
                "series": ar_series,
                "by_age": ar_ages,
                "prov": _prov(ind_ar, obs_ar),
            },
        },
        "pensiones": {
            "gasto_total": {
                "value_gdp": (obs_pen or {}).get("valor"),
                "value_meur": pen_eur_latest["value"] if pen_eur_latest else None,
                "period": (obs_pen or {}).get("periodo"),
                "eu_period": pen_eu_period,
                "eu_comparison": pen_eu,
                "series_gdp": pen_gdp_series,
                "series_meur": pen_eur_series,
                "prov": _prov(ind_pen, obs_pen),
            },
            "sustitucion": {
                "value_pct": round(float(obs_rep["valor"]) * 100.0, 1) if (obs_rep and obs_rep.get("valor") is not None) else None,
                "period": (obs_rep or {}).get("periodo"),
                "eu_period": rep_eu_period,
                "eu_comparison": rep_eu,
                "series": rep_series,
                "prov": _prov(ind_rep, obs_rep),
            },
            "renta_relativa": {
                "value": (obs_rel or {}).get("valor"),
                "period": (obs_rel or {}).get("periodo"),
                "eu_period": rel_eu_period,
                "eu_comparison": rel_eu,
                "series": rel_series,
                "prov": _prov(ind_rel, obs_rel),
            },
            "arope_por_edad": {
                "period": ar_eu_period,
                "items": ar_ages,
                "prov": _prov(ind_ar, obs_ar),
            },
            "demografia": {
                "olddep_es": (obs_dep or {}).get("valor"),
                "activos_por_mayor_es": round(100.0 / float(obs_dep["valor"]), 2) if (obs_dep and obs_dep.get("valor")) else None,
                "pop65_es": pop65_es,
                "pop65_eu": pop65_eu,
                "period": (obs_dep or {}).get("periodo"),
                "eu_period": dep_eu_period,
                "eu_comparison": dep_eu,
                "series": dep_series,
                "prov": _prov(ind_dep, obs_dep),
            },
            "proyeccion": {
                "milestones": prj_milestones,
                "eu_2050": prj_2050_eu,
                "prov": _prov(ind_prj, obs_prj),
            },
        },
        "global_ocde": oecd_global,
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
                "value_meur": (obs_deb_m or {}).get("valor"),
                "period": (obs_deb or {}).get("periodo"),
                "eu_period": deb_eu_period,
                "eu_comparison": deb_eu,
                "series": deb_series,
                "prov": _prov(ind_deb, obs_deb),
                "prov_meur": _prov(ind_deb_m, obs_deb_m),
            },
            "financiacion": {
                "latest": financiacion_anual[-1] if financiacion_anual else None,
                "annual": financiacion_anual,
                "prov": _prov(ind_gov_m, obs_gov_m),
            },
            "pib_vs_deuda": {
                "annual": pib_vs_deuda,
                "prov_debt": _prov(ind_deb_m, obs_deb_m),
                "prov_gdp": _prov(ind_nom, obs_nom),
            },
            "intereses": {
                "value": (obs_int or {}).get("valor"),
                "period": (obs_int or {}).get("periodo"),
                "eu_period": int_eu_period,
                "eu_comparison": int_eu,
                "series": int_series,
                "prov": _prov(ind_int, obs_int),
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
