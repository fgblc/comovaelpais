#!/usr/bin/env python3
"""Construye site/src/data/votes_atlas.json desde el espejo público verificable
(licencia MIT) de las votaciones nominales del Pleno del Congreso de los Diputados
archivado en mirrors/congreso/ (con URL oficial en congreso.es por cada votación).
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

GROUPS_ORDER: list[str] = [
    "PSOE",
    "SUMAR",
    "ERC",
    "EH Bildu",
    "PNV",
    "Junts",
    "Mixto",
    "PP",
    "VOX",
]

GROUP_COLORS: dict[str, str] = {
    "PSOE": "#c51b24",
    "SUMAR": "#b81d6a",
    "ERC": "#d49a1a",
    "EH Bildu": "#188577",
    "PNV": "#2e7d32",
    "Junts": "#0f768a",
    "Mixto": "#6c727f",
    "PP": "#0055a4",
    "VOX": "#4f8a2b",
}


def _classify_cat(tipo: str, titulo: str) -> str:
    t = (tipo or "").lower()
    ti = (titulo or "").lower()
    if "decretos-ley" in t or "real decreto-ley" in ti or "reales decretos-ley" in ti:
        return "rdl"
    if any(k in t for k in ("proyecto de ley", "proposición de ley", "proposiciones de ley", "enmiendas del senado", "dictámenes de comisiones", "ley orgánica", "leyes orgánicas", "toma en consideración")):
        return "ley"
    if any(k in t for k in ("proposiciones no de ley", "proposición no de ley", "mociones", "moción")):
        return "pnl"
    return "otros"


def _group_stance(si: int, no: int, abst: int) -> str:
    if si == 0 and no == 0 and abst == 0:
        return "NV"
    if si >= no and si >= abst and si > 0:
        return "S"
    if no > si and no >= abst:
        return "N"
    return "A"


def build_votes_atlas(root: Path) -> dict[str, Any] | None:
    manifest_path = root / "config" / "congreso_votes_mirror.yaml"
    if not manifest_path.is_file():
        return None
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
    active = manifest.get("active") or {}
    rel_file = active.get("file")
    if not rel_file:
        return None
    raw_path = root / rel_file
    if not raw_path.is_file():
        return None

    raw = json.loads(raw_path.read_text(encoding="utf-8"))
    raw_vots = raw.get("votaciones") or []
    if not raw_vots:
        return None

    # Analytics accumulators
    cat_counts: Counter[str] = Counter()
    approved = 0
    rejected = 0
    audited_exact = 0

    group_si_votes: Counter[str] = Counter()
    group_no_votes: Counter[str] = Counter()
    group_abst_votes: Counter[str] = Counter()
    group_total_votes: Counter[str] = Counter()
    group_win_votes: Counter[str] = Counter()
    group_cohesion_sum: dict[str, float] = {g: 0.0 for g in GROUPS_ORDER}
    group_cohesion_n: Counter[str] = Counter()

    pair_same: dict[tuple[str, str], int] = {}
    pair_both: dict[tuple[str, str], int] = {}

    votes_out: list[dict[str, Any]] = []

    for v in raw_vots:
        vid = str(v.get("id") or "")
        fecha = str(v.get("fecha") or "")
        sesion = int(v.get("sesion") or 0)
        tipo = " ".join(str(v.get("tipo") or "").split())
        titulo = " ".join(str(v.get("titulo") or "").split())
        res = str(v.get("resultado") or "")
        tot = v.get("totales") or {}
        t_si = int(tot.get("si") or 0)
        t_no = int(tot.get("no") or 0)
        t_ab = int(tot.get("abstencion") or 0)
        t_nv = int(tot.get("noVota") or 0)

        is_approved = res.lower().startswith("aprob")
        if is_approved:
            approved += 1
        elif res.lower().startswith("rechaz"):
            rejected += 1

        cat = _classify_cat(tipo, titulo)
        cat_counts[cat] += 1

        por_grupo = v.get("porGrupo") or []
        g_map: dict[str, list[Any]] = {}
        stances: dict[str, str] = {}
        sum_si = 0
        sum_no = 0
        for row in por_grupo:
            if not isinstance(row, list) or len(row) < 5:
                continue
            g = str(row[0])
            gsi, gno, gab, gnv = int(row[1]), int(row[2]), int(row[3]), int(row[4])
            sum_si += gsi
            sum_no += gno
            st = _group_stance(gsi, gno, gab)
            g_map[g] = [st, gsi, gno, gab]
            if g in GROUPS_ORDER and st != "NV":
                stances[g] = st
                group_total_votes[g] += 1
                if st == "S":
                    group_si_votes[g] += 1
                    if is_approved:
                        group_win_votes[g] += 1
                elif st == "N":
                    group_no_votes[g] += 1
                    if not is_approved and res.lower().startswith("rechaz"):
                        group_win_votes[g] += 1
                else:
                    group_abst_votes[g] += 1

                cast = gsi + gno + gab
                if cast > 0:
                    group_cohesion_sum[g] += max(gsi, gno, gab) / cast
                    group_cohesion_n[g] += 1

        if sum_si == t_si and sum_no == t_no:
            audited_exact += 1

        # Update pairwise alignment
        present = [g for g in GROUPS_ORDER if g in stances]
        for i, g1 in enumerate(present):
            for g2 in present[i:]:
                key = (g1, g2)
                pair_both[key] = pair_both.get(key, 0) + 1
                if stances[g1] == stances[g2]:
                    pair_same[key] = pair_same.get(key, 0) + 1

        docs = v.get("documentos") or []
        pdf_url = ""
        for doc in docs:
            if isinstance(doc, dict) and str(doc.get("url", "")).lower().endswith(".pdf"):
                pdf_url = str(doc["url"])
                break

        votes_out.append({
            "id": vid,
            "fecha": fecha,
            "sesion": sesion,
            "cat": cat,
            "tipo": tipo,
            "titulo": titulo,
            "resultado": res,
            "si": t_si,
            "no": t_no,
            "abst": t_ab,
            "nv": t_nv,
            "fuente_url": str(v.get("fuenteUrl") or ""),
            "pdf_url": pdf_url,
            "grupos": g_map,
        })

    votes_out.sort(key=lambda x: (x["fecha"], x["sesion"], x["id"]), reverse=True)

    # Build symmetric alignment matrix
    alignment: dict[str, dict[str, float]] = {g: {} for g in GROUPS_ORDER}
    for i, g1 in enumerate(GROUPS_ORDER):
        for j, g2 in enumerate(GROUPS_ORDER):
            a, b = (g1, g2) if i <= j else (g2, g1)
            tot_p = pair_both.get((a, b), 0)
            same_p = pair_same.get((a, b), 0)
            alignment[g1][g2] = round((same_p / tot_p) * 100.0, 1) if tot_p else 0.0

    profiles = []
    for g in GROUPS_ORDER:
        n = group_total_votes[g]
        cn = group_cohesion_n[g]
        profiles.append({
            "group": g,
            "color": GROUP_COLORS.get(g, "#5c616a"),
            "votes": n,
            "pct_si": round((group_si_votes[g] / n) * 100.0, 1) if n else 0.0,
            "pct_no": round((group_no_votes[g] / n) * 100.0, 1) if n else 0.0,
            "pct_abst": round((group_abst_votes[g] / n) * 100.0, 1) if n else 0.0,
            "pct_win": round((group_win_votes[g] / n) * 100.0, 1) if n else 0.0,
            "cohesion_pct": round((group_cohesion_sum[g] / cn) * 100.0, 1) if cn else 0.0,
        })

    key_pairs = sorted(
        [
            {"a": "PSOE", "b": "SUMAR", "label": "PSOE y Sumar (coalición)", "pct": alignment["PSOE"]["SUMAR"]},
            {"a": "PP", "b": "VOX", "label": "PP y Vox (oposición)", "pct": alignment["PP"]["VOX"]},
            {"a": "PSOE", "b": "ERC", "label": "PSOE y ERC", "pct": alignment["PSOE"]["ERC"]},
            {"a": "PSOE", "b": "EH Bildu", "label": "PSOE y EH Bildu", "pct": alignment["PSOE"]["EH Bildu"]},
            {"a": "PSOE", "b": "PNV", "label": "PSOE y PNV", "pct": alignment["PSOE"]["PNV"]},
            {"a": "PSOE", "b": "Junts", "label": "PSOE y Junts", "pct": alignment["PSOE"]["Junts"]},
            {"a": "PP", "b": "Junts", "label": "PP y Junts", "pct": alignment["PP"]["Junts"]},
            {"a": "PSOE", "b": "PP", "label": "PSOE y PP", "pct": alignment["PSOE"]["PP"]},
        ],
        key=lambda x: -x["pct"],
    )

    return {
        "schema_version": 1,
        "legislature": active.get("legislature", "XV"),
        "date_min": active.get("date_min", ""),
        "date_max": active.get("date_max", ""),
        "total_votes": len(votes_out),
        "approved": approved,
        "rejected": rejected,
        "audited_exact": audited_exact,
        "categories": dict(cat_counts),
        "groups": GROUPS_ORDER,
        "group_colors": GROUP_COLORS,
        "profiles": profiles,
        "alignment": alignment,
        "key_pairs": key_pairs,
        "source": {
            "origin_publisher": "Congreso de los Diputados · Datos Abiertos",
            "origin_url": "https://www.congreso.es/es/opendata/votaciones",
            "mirror_name": active.get("mirror_name", "CongresoAbierto"),
            "mirror_repo": active.get("mirror_repo", ""),
            "mirror_license": active.get("mirror_license", "MIT"),
            "generated_at": active.get("generated_at", ""),
            "sha256": active.get("sha256", ""),
            "caveats": (
                "Datos procedentes del espejo público con licencia MIT CongresoAbierto (MarcoAnarmo/CongresoAbierto), "
                "que reempaqueta los JSON oficiales de congreso.es/webpublica/opendata/votaciones/ porque el dominio "
                "congreso.es bloquea descargas automatizadas tras WAF Akamai. Cada votación conserva su enlace oficial "
                "al JSON y PDF del Congreso y se audita la suma de votos por grupo contra el total del Pleno."
            ),
        },
        "votes": votes_out,
    }
