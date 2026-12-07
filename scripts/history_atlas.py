#!/usr/bin/env python3
"""Construye site/src/data/history_atlas.json exclusivamente desde instantáneas
primarias inmutables archivadas en corpus/objects/:
- Serie macroeconómica OCDE Economic Outlook 1982–2025 (España, 44 años continuos).
- 13 Reales Decretos de nombramiento de Presidentes del Gobierno en el BOE (1982–2023).
- 19 leyes troncales y 1.238 leyes estatales consolidadas en el BOE (1982–2026).
- 13 resoluciones oficiales de la Junta Electoral Central (JEC) en el BOE (1986–2023),
  con desglose exacto de 350 escaños parseado directamente del XML oficial (1996–2023).
- 14 fichas oficiales de Gobiernos por legislaturas (II–XV) y 1.716 compromisos
  oficiales en CSV abierto del informe Cumpliendo (XIV y XV Legislaturas) de La Moncloa.
"""
from __future__ import annotations

import csv
import io
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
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

LEGISLATURES_META: list[dict[str, Any]] = [
    {
        "id": "II",
        "label": "II Legislatura",
        "period": "1982–1986",
        "start_ymd": "19821201",
        "end_ymd": "19860723",
        "start_year": 1982,
        "end_year": 1986,
        "era": "gonzalez",
        "president": "Felipe González",
        "party": "PSOE",
        "party_color": "#c51b24",
        "formula": "Mayoría absoluta PSOE · art. 99 CE",
        "decree_ids": ["BOE-A-1982-31635"],
        "election_year": None,
        "law_ids": ["BOE-A-1985-12978", "BOE-A-1986-1", "BOE-A-1986-10499"],
        "agenda": [
            "Adhesión de España a la Comunidad Económica Europea (Tratado de 1985–1986).",
            "Creación del Sistema Nacional de Salud (Ley General de Sanidad) y reforma educativa (LODE).",
        ],
    },
    {
        "id": "III",
        "label": "III Legislatura",
        "period": "1986–1989",
        "start_ymd": "19860724",
        "end_ymd": "19891205",
        "start_year": 1986,
        "end_year": 1989,
        "era": "gonzalez",
        "president": "Felipe González",
        "party": "PSOE",
        "party_color": "#c51b24",
        "formula": "Mayoría absoluta PSOE · art. 99 CE",
        "decree_ids": ["BOE-A-1986-19914"],
        "election_year": "1986",
        "law_ids": [],
        "agenda": [
            "Integración económica en el mercado común europeo y ciclo expansivo de empleo e inversión.",
            "Desarrollo de infraestructuras y ampliación de la cobertura social.",
        ],
    },
    {
        "id": "IV",
        "label": "IV Legislatura",
        "period": "1989–1993",
        "start_ymd": "19891206",
        "end_ymd": "19930709",
        "start_year": 1989,
        "end_year": 1993,
        "era": "gonzalez",
        "president": "Felipe González",
        "party": "PSOE",
        "party_color": "#c51b24",
        "formula": "Mayoría absoluta PSOE (175 escaños) · art. 99 CE",
        "decree_ids": ["BOE-A-1989-28901"],
        "election_year": "1989",
        "law_ids": ["BOE-A-1990-24172"],
        "agenda": [
            "Reforma educativa (LOGSE) y extensión de pensiones no contributivas.",
            "Inversiones de 1992 (AVE, Sevilla, Barcelona) y crisis recesiva de 1992–1993.",
        ],
    },
    {
        "id": "V",
        "label": "V Legislatura",
        "period": "1993–1996",
        "start_ymd": "19930710",
        "end_ymd": "19960504",
        "start_year": 1993,
        "end_year": 1996,
        "era": "gonzalez",
        "president": "Felipe González",
        "party": "PSOE",
        "party_color": "#c51b24",
        "formula": "Mayoría simple con acuerdos parlamentarios (CiU) · art. 99 CE",
        "decree_ids": ["BOE-A-1993-18045"],
        "election_year": "1993",
        "law_ids": [],
        "agenda": [
            "Salida de la recesión de 1993, reforma laboral de 1994 y Pacto de Toledo (1995).",
            "Aprobación del Código Penal de 1995 y preparación de la convergencia europea.",
        ],
    },
    {
        "id": "VI",
        "label": "VI Legislatura",
        "period": "1996–2000",
        "start_ymd": "19960505",
        "end_ymd": "20000426",
        "start_year": 1996,
        "end_year": 2000,
        "era": "aznar",
        "president": "José María Aznar",
        "party": "PP",
        "party_color": "#0055a4",
        "formula": "Mayoría simple PP con acuerdos (CiU, PNV, CC) · art. 99 CE",
        "decree_ids": ["BOE-A-1996-9942"],
        "election_year": "1996",
        "law_ids": ["BOE-A-1997-15810", "BOE-A-1998-8788", "BOE-A-1998-29216"],
        "agenda": [
            "Cumplimiento de los criterios de Maastricht y entrada de España en el euro.",
            "Liberalización del suelo (Ley 6/1998), consolidación de la Seguridad Social y privatizaciones.",
        ],
    },
    {
        "id": "VII",
        "label": "VII Legislatura",
        "period": "2000–2004",
        "start_ymd": "20000427",
        "end_ymd": "20040416",
        "start_year": 2000,
        "end_year": 2004,
        "era": "aznar",
        "president": "José María Aznar",
        "party": "PP",
        "party_color": "#0055a4",
        "formula": "Mayoría absoluta PP · art. 99 CE",
        "decree_ids": ["BOE-A-2000-7840"],
        "election_year": "2000",
        "law_ids": ["BOE-A-2001-23523"],
        "agenda": [
            "Ley General de Estabilidad Presupuestaria (objetivo de déficit cero) y reducción de deuda.",
            "Puesta en circulación física del euro (2002) y reformas educativa y de extranjería.",
        ],
    },
    {
        "id": "VIII",
        "label": "VIII Legislatura",
        "period": "2004–2008",
        "start_ymd": "20040417",
        "end_ymd": "20080411",
        "start_year": 2004,
        "end_year": 2008,
        "era": "zapatero",
        "president": "José Luis Rodríguez Zapatero",
        "party": "PSOE",
        "party_color": "#c51b24",
        "formula": "Mayoría simple PSOE con apoyos parlamentarios · art. 99 CE",
        "decree_ids": ["BOE-A-2004-6855"],
        "election_year": "2004",
        "law_ids": ["BOE-A-2004-21760", "BOE-A-2005-11364", "BOE-A-2006-21990"],
        "agenda": [
            "Ampliación de derechos civiles (violencia de género, matrimonio igualitario, igualdad).",
            "Creación del Sistema de Dependencia en fase de expansión económica y superávit fiscal.",
        ],
    },
    {
        "id": "IX",
        "label": "IX Legislatura",
        "period": "2008–2011",
        "start_ymd": "20080412",
        "end_ymd": "20111220",
        "start_year": 2008,
        "end_year": 2011,
        "era": "zapatero",
        "president": "José Luis Rodríguez Zapatero",
        "party": "PSOE",
        "party_color": "#c51b24",
        "formula": "Mayoría simple PSOE en segunda votación · art. 99 CE",
        "decree_ids": ["BOE-A-2008-6470"],
        "election_year": "2008",
        "law_ids": ["BOE-A-2011-15210"],
        "agenda": [
            "Estallido de la burbuja inmobiliaria y crisis financiera internacional (repunte del paro y déficit).",
            "Recorte fiscal de 2010, reforma de pensiones de 2011 y reforma del art. 135 de la Constitución.",
        ],
    },
    {
        "id": "X",
        "label": "X Legislatura",
        "period": "2011–2015",
        "start_ymd": "20111221",
        "end_ymd": "20151220",
        "start_year": 2011,
        "end_year": 2015,
        "era": "rajoy",
        "president": "Mariano Rajoy",
        "party": "PP",
        "party_color": "#0055a4",
        "formula": "Mayoría absoluta PP · art. 99 CE",
        "decree_ids": ["BOE-A-2011-19861"],
        "election_year": "2011",
        "law_ids": ["BOE-A-2012-5730", "BOE-A-2012-9110", "BOE-A-2013-12886"],
        "agenda": [
            "LO de Estabilidad Presupuestaria, reforma laboral de 2012 y reestructuración bancaria.",
            "Reforma educativa (LOMCE), ajuste fiscal y cambio de ciclo hacia crecimiento en 2014–2015.",
        ],
    },
    {
        "id": "XI",
        "label": "XI Legislatura",
        "period": "2015–2016",
        "start_ymd": "20151221",
        "end_ymd": "20161030",
        "start_year": 2015,
        "end_year": 2016,
        "era": "rajoy",
        "president": "Mariano Rajoy (en funciones)",
        "party": "PP",
        "party_color": "#0055a4",
        "formula": "Legislatura fallida sin investidura · repetición electoral",
        "decree_ids": [],
        "election_year": "2015",
        "law_ids": [],
        "agenda": [
            "Fin del bipartidismo clásico en el Congreso (entrada de Podemos y Ciudadanos) sin mayoría de investidura.",
            "Gobierno en funciones y disolución automática de las Cortes (art. 99.5 CE).",
        ],
    },
    {
        "id": "XII",
        "label": "XII Legislatura",
        "period": "2016–2019",
        "start_ymd": "20161031",
        "end_ymd": "20190428",
        "start_year": 2016,
        "end_year": 2019,
        "era": "rajoy",
        "president": "Mariano Rajoy (2016–18) → Pedro Sánchez (2018–19)",
        "party": "PP → PSOE",
        "party_color": "#5c616a",
        "formula": "Investidura Rajoy (2016, abstención PSOE) · Moción de censura Sánchez (2018, art. 113 CE)",
        "decree_ids": ["BOE-A-2016-9962", "BOE-A-2018-7400"],
        "election_year": "2016",
        "law_ids": [],
        "agenda": [
            "Gobierno en minoría del PP (2016–2018), Presupuestos de 2017 y 2018 y crisis territorial en Cataluña.",
            "Primera moción de censura aprobada de la democracia (junio 2018) y subida del SMI a 900 €.",
        ],
    },
    {
        "id": "XIII",
        "label": "XIII Legislatura",
        "period": "2019",
        "start_ymd": "20190429",
        "end_ymd": "20200107",
        "start_year": 2019,
        "end_year": 2019,
        "era": "sanchez",
        "president": "Pedro Sánchez (en funciones)",
        "party": "PSOE",
        "party_color": "#c51b24",
        "formula": "Legislatura fallida sin investidura · repetición electoral 10N",
        "decree_ids": [],
        "election_year": "2019-A",
        "law_ids": [],
        "agenda": [
            "Suelo histórico del bipartidismo (54,0 % PSOE+PP) y falta de acuerdo de investidura.",
            "Gobierno en funciones y convocatoria de nuevas elecciones generales en noviembre de 2019.",
        ],
    },
    {
        "id": "XIV",
        "label": "XIV Legislatura",
        "period": "2020–2023",
        "start_ymd": "20200108",
        "end_ymd": "20231116",
        "start_year": 2020,
        "end_year": 2023,
        "era": "sanchez",
        "president": "Pedro Sánchez",
        "party": "PSOE–UP (Coalición)",
        "party_color": "#c51b24",
        "formula": "Primer gobierno de coalición (PSOE–UP) con apoyos parlamentarios · art. 99 CE",
        "decree_ids": ["BOE-A-2020-231"],
        "election_year": "2019-N",
        "law_ids": ["BOE-A-2020-5493", "BOE-A-2021-21788", "BOE-A-2023-6967", "BOE-A-2023-12203"],
        "agenda": [
            "Respuesta a la pandemia (ERTE, Ingreso Mínimo Vital) y ejecución de fondos europeos Next Generation.",
            "Reforma laboral (2021), reforma de pensiones (2023), Ley de Vivienda (2023) y 1513 compromisos Cumpliendo.",
        ],
    },
    {
        "id": "XV",
        "label": "XV Legislatura",
        "period": "2023–2026",
        "start_ymd": "20231117",
        "end_ymd": "20261231",
        "start_year": 2023,
        "end_year": 2025,
        "era": "sanchez",
        "president": "Pedro Sánchez",
        "party": "PSOE–Sumar (Coalición)",
        "party_color": "#c51b24",
        "formula": "Coalición PSOE–Sumar con mayoría parlamentaria · art. 99 CE",
        "decree_ids": ["BOE-A-2023-23302"],
        "election_year": "2023",
        "law_ids": [],
        "agenda": [
            "Legislatura con prórrogas presupuestarias y fuerte peso del Real Decreto-ley en el BOE.",
            "203 compromisos registrados en Cumpliendo (julio 2026) y 2168 votaciones nominales auditadas en el Congreso.",
        ],
    },
]

XML_SEAT_ELECTIONS = {"1996", "2004", "2011", "2015", "2019-A", "2023"}


def _parse_int(s: str) -> int | None:
    cleaned = s.replace(".", "").replace(",", "").replace(" ", "").strip()
    return int(cleaned) if cleaned.isdigit() else None


def _classify_party_family(name: str) -> str:
    u = " ".join(name.upper().split())
    if any(k in u for k in ("PARTIDO SOCIALISTA", "PARTIT DELS SOCIALISTES", "PSOE", "PSC-PSOE", "PSG-PSOE", "PSE-EE")):
        return "PSOE"
    if any(k in u for k in ("PARTIDO POPULAR", "PARTIT POPULAR", "PP-PAR", "PP-FORO", "PP-EU", "UPN-PP", "COALICION CON EL PP", "COALICIÓN CON EL PARTIDO POPULAR")) or u == "PP":
        return "PP"
    if "VOX" in u:
        return "Vox"
    if "PARTIDO DE LA CIUDADAN" in u or u.startswith("CIUDADANOS"):
        return "Ciudadanos"
    if any(
        k in u
        for k in (
            "SUMAR",
            "PODEMOS",
            "EN COMÚ",
            "EN MAREA",
            "IZQUIERDA PLURAL",
            "IZQUIERDA UNIDA",
            "UNIDAD POPULAR",
            "ESQUERRA UNIDA",
            "IULV",
            "EUPV",
            "IC-EV",
            "IU-LV",
            "IU-EB",
        )
    ) or u == "IU":
        return "IU / Podemos / Sumar"
    return "Otros / territoriales"


def _parse_single_jec_xml(root: Path, doc: dict[str, Any]) -> dict[str, Any] | None:
    yr = str(doc.get("election_year") or "")
    if yr not in XML_SEAT_ELECTIONS:
        return None
    sha = doc.get("sha256")
    if not sha:
        return None
    raw_path = root / "corpus" / "objects" / sha / "raw"
    if not raw_path.is_file():
        return None
    xml_root = ET.fromstring(raw_path.read_text(encoding="utf-8", errors="replace"))
    rows_out: list[tuple[str, int | None, int]] = []
    summary: dict[str, int] = {}

    if yr == "1996":
        ps = [" ".join("".join(p.itertext()).split()) for p in xml_root.findall(".//texto//p")]
        start = next((i for i, p in enumerate(ps) if "RELACION DE DIPUTADOS ELECTOS" in p.upper()), -1)
        end = next((i for i, p in enumerate(ps) if i > start and "SENADORES" in p.upper()), len(ps))
        if start < 0:
            return None
        c: Counter[str] = Counter()
        for p in ps[start + 1 : end]:
            if " / " not in p:
                continue
            for pt in re.findall(r" / ([A-Z0-9ÁÉÍÓÚÑ\-/\.]+)", p):
                c[pt.strip()] += 1
        rows_out = [(k, None, v) for k, v in c.most_common()]
    elif yr == "2004":
        c = Counter()
        for idx, t in enumerate(xml_root.findall(".//table")):
            rows = t.findall(".//tr")
            if not rows:
                continue
            hdr0 = " ".join("".join(rows[0].itertext()).split())
            if "Votos" in hdr0 or "Electores" in hdr0:
                break
            if len(rows[0].findall("./*")) == 2 and idx < 55:
                for r in rows:
                    cs = [" ".join("".join(cell.itertext()).split()) for cell in r.findall("./*")]
                    if len(cs) == 2 and cs[1]:
                        c[cs[1].rstrip(".")] += 1
        rows_out = [(k, None, v) for k, v in c.most_common()]
    else:
        for t in xml_root.findall(".//table"):
            rows = t.findall(".//tr")
            if len(rows) < 5:
                continue
            tot_row = None
            for r in reversed(rows[-5:]):
                cs = [" ".join("".join(cell.itertext()).split()) for cell in r.findall("./*")]
                if cs and "total" in cs[0].lower():
                    tot_row = cs
                    break
            if not tot_row:
                continue
            hdr0 = [" ".join("".join(cell.itertext()).split()) for cell in rows[0].findall("./*")]
            if "Electores" in " ".join(hdr0):
                for k, v in zip(hdr0[1:], tot_row[1:]):
                    val = _parse_int(v)
                    if val is not None:
                        summary[k] = val
            elif any("escaños" in cell.lower() for cell in hdr0[:2]):
                pnames = [h for h in hdr0[2:] if h]
                vals = tot_row[2:]
                for i, pn in enumerate(pnames):
                    if 2 * i + 1 < len(vals):
                        v = _parse_int(vals[2 * i])
                        s = _parse_int(vals[2 * i + 1])
                        if s and s > 0:
                            rows_out.append((pn, v, s))

    fam_seats: Counter[str] = Counter()
    fam_votes: Counter[str] = Counter()
    has_votes = any(v is not None for _, v, _ in rows_out)
    for pn, v, s in rows_out:
        fam = _classify_party_family(pn)
        fam_seats[fam] += s
        if v is not None:
            fam_votes[fam] += v

    total_seats = sum(fam_seats.values())
    if total_seats != 350:
        return None

    electores = summary.get("Electores")
    votantes = summary.get("Votantes")
    turnout_pct = round((votantes / electores) * 100.0, 1) if electores and votantes else None
    bipart_pct = round(((fam_seats["PSOE"] + fam_seats["PP"]) / 350.0) * 100.0, 1)

    return {
        "election_year": yr,
        "boe_id": doc["boe_id"],
        "era": doc.get("era", ""),
        "date": doc.get("fecha_publicacion", ""),
        "url": doc.get("url", ""),
        "sha256": sha,
        "total_seats": total_seats,
        "turnout_pct": turnout_pct,
        "electores": electores,
        "votantes": votantes,
        "bipartidismo_pct": bipart_pct,
        "families": {
            "PSOE": fam_seats["PSOE"],
            "PP": fam_seats["PP"],
            "left": fam_seats["IU / Podemos / Sumar"],
            "ciudadanos": fam_seats["Ciudadanos"],
            "vox": fam_seats["Vox"],
            "other": fam_seats["Otros / territoriales"],
        },
        "family_votes": (
            {
                "PSOE": fam_votes["PSOE"],
                "PP": fam_votes["PP"],
                "left": fam_votes["IU / Podemos / Sumar"],
                "ciudadanos": fam_votes["Ciudadanos"],
                "vox": fam_votes["Vox"],
                "other": fam_votes["Otros / territoriales"],
            }
            if has_votes
            else None
        ),
    }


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


def _legislature_for_pubdate(ymd: str) -> str:
    for lm in LEGISLATURES_META:
        if lm["start_ymd"] <= ymd <= lm["end_ymd"]:
            return lm["id"]
    return "XV" if ymd >= "20231117" else "II"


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
            "legislature": _legislature_for_pubdate(fp),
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


def _clean_cell(val: str) -> str:
    return " ".join((val or "").replace("\r", " ").replace("\n", " ").split()).strip()


def _load_moncloa_archive(root: Path) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any] | None]:
    manifest_path = root / "config" / "history_moncloa_manifest.yaml"
    if not manifest_path.is_file():
        return {}, None
    mdata = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
    dossiers_by_era: dict[str, list[dict[str, Any]]] = {}
    for leg in mdata.get("legislatures") or []:
        if not isinstance(leg, dict):
            continue
        dossiers_by_era.setdefault(leg.get("era", ""), []).append({
            "legislature": leg.get("legislature", ""),
            "period": leg.get("period", ""),
            "url": leg.get("url", ""),
            "sha256": leg.get("sha256", ""),
        })

    cfiles = {c["id"]: c for c in (mdata.get("cumpliendo") or []) if isinstance(c, dict) and c.get("id")}
    xv_c = cfiles.get("cumpliendo-xv-jul2026-compromisos")
    xv_i = cfiles.get("cumpliendo-xv-jul2026-indicadores")
    xiv_c = cfiles.get("cumpliendo-xiv-dic2022-compromisos")
    if not xv_c or not xiv_c:
        return dossiers_by_era, None

    # Optional indicator map for XV commitments
    xv_ind_map: dict[str, str] = {}
    if xv_i:
        ip = root / "corpus" / "objects" / xv_i["sha256"] / "text"
        if ip.is_file():
            for row in list(csv.reader(io.StringIO(ip.read_text(encoding="utf-8")), delimiter=";"))[1:]:
                if len(row) >= 3:
                    comp_key = _clean_cell(row[1]).lower()
                    ind_val = _clean_cell(row[2])
                    if comp_key and ind_val:
                        xv_ind_map[comp_key] = ind_val

    commitments: list[dict[str, Any]] = []
    xv_invest = 0
    xv_lines: Counter[str] = Counter()
    xv_p = root / "corpus" / "objects" / xv_c["sha256"] / "text"
    if xv_p.is_file():
        rows = list(csv.reader(io.StringIO(xv_p.read_text(encoding="utf-8")), delimiter=";"))
        for r in rows[3:]:
            if len(r) < 5 or not any(c.strip() for c in r):
                continue
            cid = _clean_cell(r[0])
            origin = _clean_cell(r[1])
            text = _clean_cell(r[2])
            line = _clean_cell(r[3])
            inv = _clean_cell(r[4]).lower().startswith("s")
            if inv:
                xv_invest += 1
            if line:
                xv_lines[line] += 1
            ind_name = xv_ind_map.get(text.lower(), "")
            temas = _clean_cell(r[10]) if len(r) > 10 else ""
            has_cur = bool(len(r) > 6 and _clean_cell(r[6]))
            has_prev = bool(len(r) > 5 and _clean_cell(r[5]))
            status_lbl = "Con medidas" if (has_cur or has_prev) else "Sin detalle"
            commitments.append({
                "leg": "XV",
                "id": f"XV-{cid}" if cid else "XV",
                "origin": origin or "Programa de Gobierno XV",
                "investidura": inv,
                "text": text,
                "theme": line or temas or "Agenda XV Legislatura",
                "status": status_lbl,
                "indicator": ind_name[:140] if ind_name else "",
            })

    xiv_invest = 0
    xiv_status: Counter[str] = Counter()
    xiv_p = root / "corpus" / "objects" / xiv_c["sha256"] / "text"
    if xiv_p.is_file():
        rows = list(csv.reader(io.StringIO(xiv_p.read_text(encoding="utf-8")), delimiter=";"))
        for idx, r in enumerate(rows[1:], start=1):
            if len(r) < 7 or not any(c.strip() for c in r):
                continue
            origin = _clean_cell(r[0])
            text = _clean_cell(r[1])
            inv = _clean_cell(r[2]).lower().startswith("s")
            status_val = _clean_cell(r[6]) or "Sin clasificar"
            eje = _clean_cell(r[10]) if len(r) > 10 else ""
            temas = _clean_cell(r[14]) if len(r) > 14 else ""
            if inv:
                xiv_invest += 1
            xiv_status[status_val] += 1
            commitments.append({
                "leg": "XIV",
                "id": f"XIV-{idx}",
                "origin": origin or "Acuerdo de Coalición Progresista",
                "investidura": inv,
                "text": text,
                "theme": eje or temas or "Agenda XIV Legislatura",
                "status": status_val,
                "indicator": "",
            })

    xv_count = sum(1 for c in commitments if c["leg"] == "XV")
    xiv_count = sum(1 for c in commitments if c["leg"] == "XIV")

    cumpliendo_bundle = {
        "total": len(commitments),
        "xv_total": xv_count,
        "xiv_total": xiv_count,
        "xv_investidura": xv_invest,
        "xiv_investidura": xiv_invest,
        "xv_cutoff": xv_c.get("cutoff", "2026-06-30"),
        "xiv_cutoff": xiv_c.get("cutoff", "2022-12-31"),
        "xiv_status_counts": [
            {"label": k, "count": v, "pct": round((v / xiv_count) * 100.0, 1) if xiv_count else 0.0}
            for k, v in xiv_status.most_common()
        ],
        "xv_lines": [{"label": k, "count": v} for k, v in xv_lines.most_common()],
        "xv_source": {
            "url": xv_c["url"],
            "sha256": xv_c["sha256"],
            "title": xv_c["title"],
        },
        "xiv_source": {
            "url": xiv_c["url"],
            "sha256": xiv_c["sha256"],
            "title": xiv_c["title"],
        },
        "caveats": (
            "Autoevaluación oficial de Presidencia del Gobierno (Informe Cumpliendo): "
            "los compromisos y estados de avance proceden de los ficheros CSV oficiales del propio Ejecutivo, "
            "no de una auditoría independiente. No existe un registro abierto equivalente de La Moncloa para gobiernos anteriores a 2020."
        ),
        "commitments": commitments,
    }
    return dossiers_by_era, cumpliendo_bundle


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
    election_seats: list[dict[str, Any]] = []
    for d in boe_docs:
        if isinstance(d, dict) and d.get("kind") == "jec_election":
            parsed = _parse_single_jec_xml(root, d)
            if parsed:
                election_seats.append(parsed)
            jec_by_era.setdefault(d.get("era", ""), []).append({
                "boe_id": d["boe_id"],
                "election_year": d.get("election_year", ""),
                "date": d.get("fecha_publicacion", ""),
                "title": d.get("title", ""),
                "url": d.get("url", ""),
                "sha256": d.get("sha256", ""),
                "seats": parsed["families"] if parsed else None,
                "bipartidismo_pct": parsed["bipartidismo_pct"] if parsed else None,
                "turnout_pct": parsed["turnout_pct"] if parsed else None,
            })

    moncloa_dossiers_by_era, cumpliendo = _load_moncloa_archive(root)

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
        pge_count = sum(1 for x in era_all_laws if "presupuestos generales del estado" in x["title"].lower())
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
            "moncloa_dossiers": moncloa_dossiers_by_era.get(meta["id"], []),
            "pge_count": pge_count,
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

    # Build per-legislature (II -> XV) parallel dossiers
    laws_by_leg: dict[str, list[dict[str, Any]]] = {}
    for lw in all_laws:
        laws_by_leg.setdefault(lw.get("legislature", ""), []).append(lw)

    jec_by_yr: dict[str, dict[str, Any]] = {}
    for era_jecs in jec_by_era.values():
        for el in era_jecs:
            jec_by_yr[str(el["election_year"])] = el

    moncloa_by_leg: dict[str, dict[str, Any]] = {}
    for era_mds in moncloa_dossiers_by_era.values():
        for md in era_mds:
            moncloa_by_leg[str(md["legislature"])] = md

    all_law_labels: dict[str, str] = {}
    for meta in ERAS_META:
        all_law_labels.update(meta.get("law_labels") or {})

    legislatures_out = []
    for lm in LEGISLATURES_META:
        lid = lm["id"]
        y0, y1 = lm["start_year"], lm["end_year"]
        leg_laws = laws_by_leg.get(lid, [])
        c_lo = sum(1 for x in leg_laws if x["rank_code"] == "1290")
        c_ley = sum(1 for x in leg_laws if x["rank_code"] == "1300")
        c_rdleg = sum(1 for x in leg_laws if x["rank_code"] == "1310")
        c_rdl = sum(1 for x in leg_laws if x["rank_code"] == "1320")
        c_tot = len(leg_laws)
        pge_c = sum(1 for x in leg_laws if "presupuestos generales del estado" in x["title"].lower())

        leg_decrees = []
        for bid in lm["decree_ids"]:
            doc = boe_by_id.get(bid)
            if doc:
                leg_decrees.append({
                    "boe_id": bid,
                    "date": doc["fecha_publicacion"],
                    "title": doc["title"],
                    "url": doc["url"],
                    "sha256": doc["sha256"],
                })

        leg_landmark = []
        for bid in lm["law_ids"]:
            doc = boe_by_id.get(bid)
            if doc:
                leg_landmark.append({
                    "boe_id": bid,
                    "label": all_law_labels.get(bid, doc["title"][:60]),
                    "date": doc["fecha_publicacion"],
                    "year": doc["fecha_publicacion"][:4],
                    "url": doc["url"],
                    "sha256": doc["sha256"],
                })

        cump_n = 0
        if cumpliendo:
            if lid == "XIV":
                cump_n = cumpliendo.get("xiv_total", 0)
            elif lid == "XV":
                cump_n = cumpliendo.get("xv_total", 0)

        legislatures_out.append({
            "id": lid,
            "label": lm["label"],
            "period": lm["period"],
            "start_year": y0,
            "end_year": y1,
            "era": lm["era"],
            "president": lm["president"],
            "party": lm["party"],
            "party_color": lm["party_color"],
            "formula": lm["formula"],
            "agenda": lm["agenda"],
            "decrees": leg_decrees,
            "election": jec_by_yr.get(str(lm["election_year"])) if lm["election_year"] else None,
            "moncloa_dossier": moncloa_by_leg.get(lid),
            "laws": leg_landmark,
            "pge_count": pge_c,
            "cumpliendo_count": cump_n,
            "has_votes_xv": lid == "XV",
            "law_counts": {
                "total": c_tot,
                "ley_organica": c_lo,
                "ley": c_ley,
                "rd_legislativo": c_rdleg,
                "rd_ley": c_rdl,
                "rdl_pct": round((c_rdl / c_tot) * 100.0, 1) if c_tot else 0.0,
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
        "legislatures": legislatures_out,
        "timeline": timeline,
        "election_seats": election_seats,
        "cumpliendo": cumpliendo,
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
        "moncloa_count": sum(len(v) for v in moncloa_dossiers_by_era.values()) + (3 if cumpliendo else 0),
    }
