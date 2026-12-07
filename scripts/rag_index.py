#!/usr/bin/env python3
"""Construye site/public/rag_corpus.json exclusivamente a partir de los datos
verificados del sitio (indicadores, compromisos 29N, leyes BOE 1982–2026,
compromisos Cumpliendo, resultados JEC e histórico macro OCDE) y el espejo
auditado de votaciones del Congreso (XV Legislatura).

Es la ÚNICA base de conocimiento que lee el agente de consultas (/api/ask).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _trunc(s: str, n: int) -> str:
    clean = " ".join((s or "").split()).strip()
    return clean if len(clean) <= n else clean[: n - 1].rstrip() + "…"


def build_rag_corpus(
    root: Path,
    commitments: list[dict[str, Any]],
    indicators: list[dict[str, Any]],
    observations: list[dict[str, Any]],
    macro_atlas: dict[str, Any] | None,
    history_atlas: dict[str, Any] | None,
    votes_atlas: dict[str, Any] | None,
    compare_atlas: dict[str, Any] | None,
) -> dict[str, Any]:
    docs: list[dict[str, Any]] = []

    # 1. Verified macro / Eurostat / OCDE indicators + latest observations
    obs_by_ind: dict[str, list[dict[str, Any]]] = {}
    for o in observations:
        if o.get("status") == "verified" and o.get("indicator_id"):
            obs_by_ind.setdefault(o["indicator_id"], []).append(o)

    for ind in indicators:
        if ind.get("status") != "verified":
            continue
        iid = ind.get("id", "")
        olist = sorted(obs_by_ind.get(iid, []), key=lambda x: str(x.get("release_date", "")))
        latest = olist[-1] if olist else None
        val_txt = ""
        url = "/indicadores/"
        pub = ind.get("fuente_id", "oficial")
        if latest:
            val_txt = f" Último dato verificado ({latest.get('periodo', '')}): {latest.get('valor')} {ind.get('unidad', '')}. Publicado: {latest.get('release_date', '')}."
            src = latest.get("source") or {}
            url = src.get("url") or url
            pub = src.get("publisher") or pub
        docs.append({
            "id": f"ind:{iid}",
            "kind": "indicador",
            "title": ind.get("nombre", iid),
            "body": _trunc(f"{ind.get('definicion', '')}{val_txt} {ind.get('caveats', '')}", 420),
            "url": url,
            "site_url": "/indicadores/",
            "meta": f"{pub} · Indicador oficial",
        })

    # 2. Historical presidencies (1982-2026): OECD macro + BOE laws/RDL/PGE + JEC seats
    if history_atlas:
        for era in history_atlas.get("eras") or []:
            lc = era.get("law_counts") or {}
            ec = era.get("economy") or {}
            paro = ec.get("paro") or {}
            deuda = ec.get("deuda") or {}
            pib = ec.get("pib_real") or {}
            inf = ec.get("inflacion") or {}
            defi = ec.get("deficit") or {}
            body = (
                f"Presidencia de {era['president']} ({era['party']}, {era['period_label']}, {era['legislatures']}). "
                f"Agenda: {' '.join(era.get('agenda') or [])} "
                f"Legislación BOE: {lc.get('total', 0)} normas estatales consolidadas "
                f"({lc.get('ley_organica', 0)} LO, {lc.get('ley', 0)} Leyes, {lc.get('rd_ley', 0)} RDL = {lc.get('rdl_pct', 0)}% RDL; "
                f"{era.get('pge_count', 0)} leyes de Presupuestos Generales del Estado). "
                f"Economía OCDE ({era['start_year']}–{era['end_year']}): paro {paro.get('start')}%→{paro.get('end')}%, "
                f"PIB real medio {pib.get('avg')}%/año, deuda OCDE {deuda.get('start')}%→{deuda.get('end')}%, "
                f"inflación {inf.get('start')}%→{inf.get('end')}%, déficit medio {defi.get('avg')}% PIB."
            )
            docs.append({
                "id": f"era:{era['id']}",
                "kind": "historia",
                "title": f"Presidencia de {era['president']} ({era['period_label']})",
                "body": _trunc(body, 620),
                "url": (history_atlas.get("oecd_source") or {}).get("url") or "/historia/",
                "site_url": f"/historia/#{era['id']}",
                "meta": f"BOE + OCDE + La Moncloa · {era['period_label']}",
            })

        for leg in history_atlas.get("legislatures") or []:
            lc = leg.get("law_counts") or {}
            ec = leg.get("economy") or {}
            paro = ec.get("paro") or {}
            deuda = ec.get("deuda") or {}
            pib = ec.get("pib_real") or {}
            body = (
                f"{leg['label']} ({leg['period']}): presidente {leg['president']} ({leg['party']}). "
                f"Fórmula: {leg.get('formula', '')}. "
                f"Legislación BOE: {lc.get('total', 0)} normas ({lc.get('ley_organica', 0)} LO, {lc.get('ley', 0)} Leyes, "
                f"{lc.get('rd_ley', 0)} RDL = {lc.get('rdl_pct', 0)}% RDL; {leg.get('pge_count', 0)} PGE). "
                f"Economía OCDE ({leg['start_year']}–{leg['end_year']}): paro {paro.get('start')}%→{paro.get('end')}%, "
                f"PIB real medio {pib.get('avg')}%/año, deuda OCDE {deuda.get('start')}%→{deuda.get('end')}%."
            )
            docs.append({
                "id": f"leg:{leg['id']}",
                "kind": "historia",
                "title": f"{leg['label']} ({leg['period']}) · {leg['president']}",
                "body": _trunc(body, 540),
                "url": (leg.get("moncloa_dossier") or {}).get("url") or "/historia/",
                "site_url": f"/historia/#leg-{leg['id']}",
                "meta": f"BOE + OCDE + La Moncloa · {leg['label']}",
            })

        for el in history_atlas.get("election_seats") or []:
            f = el.get("families") or {}
            body = (
                f"Elecciones generales {el['election_year']} ({el['boe_id']}). "
                f"Reparto oficial de 350 escaños en el Congreso (XML JEC/BOE): "
                f"PSOE {f.get('PSOE', 0)}, PP {f.get('PP', 0)}, IU/Podemos/Sumar {f.get('left', 0)}, "
                f"Ciudadanos {f.get('ciudadanos', 0)}, Vox {f.get('vox', 0)}, Otros/territoriales {f.get('other', 0)}. "
                f"Peso bipartidista PSOE+PP: {el.get('bipartidismo_pct')}%."
            )
            docs.append({
                "id": f"elec:{el['election_year']}",
                "kind": "elecciones",
                "title": f"Resultados Congreso {el['election_year']} (JEC / BOE)",
                "body": body,
                "url": el.get("url", "/historia/"),
                "site_url": "/historia/",
                "meta": f"BOE {el['boe_id']} · 350 escaños",
            })

        # Landmark + recent BOE laws (all 2021-2026 laws + landmark pre-2021 laws = ~450 laws)
        all_laws = history_atlas.get("all_laws") or []
        seen_laws: set[str] = set()
        for era in history_atlas.get("eras") or []:
            for lw in era.get("laws") or []:
                bid = lw.get("boe_id", "")
                if bid and bid not in seen_laws:
                    seen_laws.add(bid)
                    docs.append({
                        "id": f"boe:{bid}",
                        "kind": "ley",
                        "title": f"{lw.get('label', bid)} ({lw.get('year', '')})",
                        "body": _trunc(f"{lw.get('title', '')}. Publicada el {lw.get('date', '')} bajo el gobierno de {era['president']}.", 340),
                        "url": lw.get("url", ""),
                        "site_url": "/historia/#buscador-leyes",
                        "meta": f"BOE {bid} · {lw.get('date', '')}",
                    })
        for lw in all_laws:
            bid = lw.get("id", "")
            if not bid or bid in seen_laws:
                continue
            if lw.get("year", 0) >= 2020 or lw.get("rank_code") == "1290":
                seen_laws.add(bid)
                docs.append({
                    "id": f"boe:{bid}",
                    "kind": "ley",
                    "title": f"{lw.get('rank', 'Ley')} · {bid} ({lw.get('date', '')})",
                    "body": _trunc(f"{lw.get('title', '')} (Gobierno: {lw.get('era', '')}; {'vigente' if lw.get('vigente') else 'derogada'}).", 300),
                    "url": lw.get("url", ""),
                    "site_url": "/historia/#buscador-leyes",
                    "meta": f"BOE {bid} · {lw.get('rank', '')}",
                })

        # Official XV-Legislature Cumpliendo commitments (203)
        cump = history_atlas.get("cumpliendo") or {}
        if cump:
            docs.append({
                "id": "cumpliendo:resumen",
                "kind": "promesa_gob",
                "title": "Resumen Informe Cumpliendo (La Moncloa, XIV y XV Legislaturas)",
                "body": (
                    f"La Moncloa registra {cump.get('xiv_total', 0)} compromisos en la XIV Legislatura (corte {cump.get('xiv_cutoff')}; "
                    f"autoevaluación: 1011 cumplidos, 382 en proceso con avances, 59 en tramitación, 30 sin avances) y "
                    f"{cump.get('xv_total', 0)} compromisos en la XV Legislatura (corte {cump.get('xv_cutoff')}, {cump.get('xv_investidura', 0)} de investidura). "
                    "Es una autoevaluación oficial de Presidencia del Gobierno, no una auditoría independiente."
                ),
                "url": (cump.get("xv_source") or {}).get("url", "/historia/#buscador-promesas"),
                "site_url": "/historia/#buscador-promesas",
                "meta": "La Moncloa · Cumpliendo (autoevaluación)",
            })
            for idx, c in enumerate(cump.get("commitments") or []):
                if c.get("leg") == "XV":
                    docs.append({
                        "id": f"cump:xv-{idx+1}",
                        "kind": "promesa_gob",
                        "title": _trunc(c.get("text", ""), 110),
                        "body": _trunc(f"Compromiso XV Legislatura (La Moncloa · Cumpliendo, autoevaluación). Origen: {c.get('origin', '')}. Línea: {c.get('theme', '')}. Indicador: {c.get('indicator', '')}.", 300),
                        "url": (cump.get("xv_source") or {}).get("url", "/historia/#buscador-promesas"),
                        "site_url": "/historia/#buscador-promesas",
                        "meta": f"Cumpliendo XV · {c.get('status', '')}",
                    })

    # 3. Congress XV-Legislature roll-call votes summary + substantive votes (RDL + Laws)
    if votes_atlas:
        pairs_txt = ", ".join(f"{kp['label']}: {kp['pct']}%" for kp in (votes_atlas.get("key_pairs") or []))
        profs_txt = "; ".join(
            f"{p['group']} (Sí {p['pct_si']}%, No {p['pct_no']}%, gana {p['pct_win']}%, disciplina {p['cohesion_pct']}%)"
            for p in (votes_atlas.get("profiles") or [])
        )
        docs.append({
            "id": "vot:resumen-xv",
            "kind": "votacion",
            "title": f"Resumen de las {votes_atlas.get('total_votes', 0)} votaciones del Congreso (XV Legislatura)",
            "body": (
                f"Periodo {votes_atlas.get('date_min')} a {votes_atlas.get('date_max')}: "
                f"{votes_atlas.get('total_votes')} votaciones nominales ({votes_atlas.get('approved')} aprobadas, {votes_atlas.get('rejected')} rechazadas). "
                f"Coincidencia entre partidos: {pairs_txt}. Perfiles: {profs_txt}."
            ),
            "url": (votes_atlas.get("source") or {}).get("origin_url", "/votaciones/"),
            "site_url": "/votaciones/",
            "meta": "Congreso XV Leg. · Espejo MIT CongresoAbierto",
        })

        # All 98 RDL votes + 320 newest/substantive Law votes
        vlist = votes_atlas.get("votes") or []
        rdl_v = [v for v in vlist if v.get("cat") == "rdl"]
        ley_v = [v for v in vlist if v.get("cat") == "ley"][:320]
        pnl_v = [v for v in vlist if v.get("cat") == "pnl"][:120]
        for v in rdl_v + ley_v + pnl_v:
            g_str = ", ".join(
                f"{g}:{'Sí' if val[0]=='S' else 'No' if val[0]=='N' else 'Abst' if val[0]=='A' else 'NV'}"
                for g, val in (v.get("grupos") or {}).items()
            )
            docs.append({
                "id": f"vot:{v['id']}",
                "kind": "votacion",
                "title": _trunc(f"Votación Congreso ({v['fecha']}, {v['resultado']}): {v['titulo']}", 135),
                "body": _trunc(f"Sesión {v['sesion']} ({v['fecha']}). Tipo: {v['tipo']}. Resultado: {v['resultado']} ({v['si']} Sí, {v['no']} No, {v['abst']} Abst.). Por grupo: {g_str}.", 420),
                "url": v.get("pdf_url") or v.get("fuente_url") or "/votaciones/",
                "site_url": "/votaciones/#buscador-votaciones",
                "meta": f"Congreso {v['fecha']} · {v['resultado']}",
            })

    # 4. Topic-level Promises vs Votes vs Laws comparisons
    if compare_atlas:
        for tp in compare_atlas.get("topics") or []:
            cnt = tp.get("counts") or {}
            m_txt = "; ".join(f"{m['label']}: {m['value']} ({m['period']})" for m in (tp.get("metrics") or []))
            vs = tp.get("party_vote_stats") or {}
            v_txt = ", ".join(f"{k.upper()} ({val['si']} Sí / {val['no']} No)" for k, val in list(vs.items())[:6])
            docs.append({
                "id": f"cmp:{tp['id']}",
                "kind": "comparativa",
                "title": f"Comparativa {tp['titulo']}: promesas vs votos y leyes",
                "body": _trunc(
                    f"En {tp['titulo']}: {cnt.get('promises_29n', 0)} promesas 29N verificadas, "
                    f"{cnt.get('promises_cumpliendo', 0)} compromisos Cumpliendo, "
                    f"{cnt.get('votes_xv', 0)} votaciones en el Congreso XV ({v_txt}) y "
                    f"{cnt.get('laws_boe', 0)} leyes estatales en el BOE ({cnt.get('laws_rdl', 0)} RDL). "
                    f"Indicadores: {m_txt}.",
                    520,
                ),
                "url": f"/comparar/#{tp['id']}",
                "site_url": f"/comparar/#{tp['id']}",
                "meta": f"Cruce Promesas × Votos × BOE · {tp['titulo']}",
            })

    # 5. All verified 29N 2026 party commitments (compact)
    for c in commitments:
        if c.get("status") != "verified":
            continue
        pid = (c.get("attribution") or {}).get("party_actor_id") or ""
        prom = c.get("promise") or c.get("claim") or ""
        quote = (c.get("highlight") or {}).get("quote") or ""
        topics = ", ".join(c.get("topic") or [])
        docs.append({
            "id": f"com:{c.get('id', '')}",
            "kind": "promesa_29n",
            "title": _trunc(f"Promesa 29N ({pid.upper()}): {prom}", 130),
            "body": _trunc(f"Partido: {pid.upper()}. Temas: {topics}. Cita literal programa 29N: «{quote}».", 320),
            "url": (c.get("source") or {}).get("url") or f"/compromisos/{pid}/",
            "site_url": f"/compromisos/{pid}/",
            "meta": f"Programa 29N {pid.upper()}",
        })

    return {
        "schema_version": 1,
        "total_docs": len(docs),
        "docs": docs,
    }
