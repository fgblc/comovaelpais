#!/usr/bin/env python3
"""Pruebas adversariales de endurecimiento: índice SQLite, supersedes, hosts, elecciones, query y triaje."""
from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
RAW_TEXT = "Real Decreto oficial sobre dotacion energetica de 1500 millones de euros."
URL = "https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-99999"


class PipelineHardeningTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        for d in (
            "schema", "scripts", "config", "corpus/objects/testsha",
            "ledger/events", "ledger/claims", "ledger/indicators", "ledger/observations",
            "media", "site/src/data",
        ):
            (self.tmp / d).mkdir(parents=True, exist_ok=True)
        for schema in (REPO / "schema").glob("*.json"):
            shutil.copy(schema, self.tmp / "schema" / schema.name)
        for script in ("index.py", "validate.py", "build-data.py", "timeline.py", "query.py"):
            shutil.copy(REPO / "scripts" / script, self.tmp / "scripts" / script)

        (self.tmp / "config/government.yaml").write_text(
            yaml.safe_dump({"government": {"toma_de_posesion": {"date": None}}}, allow_unicode=True),
            encoding="utf-8",
        )
        (self.tmp / "config/elections.yaml").write_text(
            yaml.safe_dump({"schema_version": 1, "convocatoria": {"fecha": None, "source": None, "highlight": None}}),
            encoding="utf-8",
        )
        note = "Regla de evidencia."
        (self.tmp / "NOTAS.md").write_text(note, encoding="utf-8")
        (self.tmp / "config/mission.yaml").write_text(
            yaml.safe_dump({
                "schema_version": 1,
                "pagina": {"titulo": "Misión", "resumen": "Reglas."},
                "sugerencias": {"habilitado": False},
                "bloques": [{
                    "id": "regla", "titulo": "Regla", "texto": "Fuente y cita.",
                    "respaldo": {"path": "NOTAS.md", "quote": "Regla de evidencia.",
                                 "sha256": hashlib.sha256(note.encode()).hexdigest(), "commit": "abc1234"},
                }],
            }, allow_unicode=True),
            encoding="utf-8",
        )
        (self.tmp / "config/actors.yaml").write_text(
            yaml.safe_dump({"schema_version": 1, "actors": [
                {"id": "gobierno-central", "name": "Gobierno", "jurisdiction": "estatal", "territory_id": "ES"},
                {"id": "boe", "name": "BOE", "jurisdiction": "estatal", "territory_id": "ES"},
            ]}, allow_unicode=True),
            encoding="utf-8",
        )
        (self.tmp / "config/territories.yaml").write_text(
            yaml.safe_dump({"schema_version": 1, "territories": [
                {"id": "ES", "name": "España", "type": "pais"},
            ]}, allow_unicode=True),
            encoding="utf-8",
        )
        (self.tmp / "config/sources.yaml").write_text(
            yaml.safe_dump({"sources": [{
                "id": "boe", "name": "BOE", "scope": "national", "tier": "primary",
                "official": True, "evidence_eligible": True, "publisher_actor_id": "boe",
                "official_hosts": ["boe.es", "www.boe.es"], "url": "https://www.boe.es/",
                "discovery": {"method": "rss", "endpoint": "https://www.boe.es/rss/boe.php",
                              "parser": "v1", "pagination": "none", "auth": "none", "cost": "free"},
                "document": {"url_allowlist": ["boe.es/diario_boe/"], "content_types": ["text/html"]},
                "status": "verified", "verified_at": "2026-11-30",
            }]}, allow_unicode=True),
            encoding="utf-8",
        )

        sha = hashlib.sha256(RAW_TEXT.encode()).hexdigest()
        snap_dir = self.tmp / "corpus/objects" / sha
        snap_dir.mkdir(parents=True, exist_ok=True)
        (snap_dir / "raw").write_text(RAW_TEXT, encoding="utf-8")
        (snap_dir / "text").write_text(RAW_TEXT, encoding="utf-8")
        meta = {
            "schema_version": 1, "id": f"boe-{sha[:12]}", "url": URL, "final_url": URL,
            "publisher": "BOE", "tier": "primary", "fetched_at": "2026-11-30T10:00:00Z",
            "sha256": sha, "text_sha256": sha, "content_file": "text", "raw_file": "raw",
            "content_type": "text/plain", "source_id": "boe", "parser_version": "html_text:v1",
        }
        self.snap_rel = f"corpus/objects/{sha}/{sha}.meta.yaml"
        (self.tmp / self.snap_rel).write_text(yaml.safe_dump(meta, allow_unicode=True), encoding="utf-8")
        self.sha = sha
        self.source = {
            "url": URL, "publisher": "BOE", "tier": "primary",
            "fetched_at": "2026-11-30T10:00:00Z", "sha256": sha, "snapshot": self.snap_rel,
        }
        quote = "dotacion energetica de 1500 millones de euros"
        start = RAW_TEXT.index(quote)
        self.highlight = {
            "quote": quote, "locator": "p1", "evidence_role": "documenta",
            "start_char": start, "end_char": start + len(quote),
        }
        self.verification = {
            "method": "lectura directa", "checked_at": "2026-11-30T11:00:00Z",
            "reviewer": "auditor", "attempted_refutation": True, "entailment": "supported",
        }

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_py(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, *args], cwd=self.tmp, capture_output=True, text=True)

    def _event(self, eid: str, status: str = "verified", **extra) -> dict:
        doc = {
            "id": eid, "schema_version": 1, "kind": "event", "status": status,
            "claim": f"Actuacion oficial {eid} documentada.",
            "topic": ["energia"], "date_of_fact": "2026-11-30",
            "created_at": "2026-11-30T10:00:00Z",
            "attribution": {"issued_by_actor_id": "gobierno-central",
                            "executed_by_actor_id": None, "territory_ids": ["ES"]},
            "source": self.source, "highlight": self.highlight,
        }
        if status == "verified":
            doc["verification"] = self.verification
        doc.update(extra)
        return doc

    def test_supersedes_en_index_build_y_timeline(self) -> None:
        v1 = self._event("evt-v1", created_at="2026-11-30T10:00:00Z")
        v2 = self._event("evt-v2", supersedes="evt-v1", created_at="2026-11-30T12:00:00Z",
                         claim="Actuacion oficial corregida evt-v2.")
        # Un candidato con supersedes sobre evt-v2 NO debe retirar evt-v2.
        cand = self._event("evt-v3-cand", status="candidate", supersedes="evt-v2",
                           created_at="2026-11-30T13:00:00Z")
        for name, doc in (("v1.yaml", v1), ("v2.yaml", v2), ("v3.yaml", cand)):
            (self.tmp / "ledger/events" / name).write_text(yaml.safe_dump(doc), encoding="utf-8")

        r = self.run_py("scripts/index.py")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = self.run_py("scripts/validate.py")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = self.run_py("scripts/build-data.py")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

        events = json.loads((self.tmp / "site/src/data/events.json").read_text(encoding="utf-8"))
        self.assertEqual([e["id"] for e in events], ["evt-v2"])

        tl = json.loads((self.tmp / "site/src/data/timeline.json").read_text(encoding="utf-8"))
        self.assertEqual([e["id"] for e in tl["entradas"]], ["evt-v2"])
        self.assertIn("1500 millones", tl["entradas"][0]["_snapshot"]["texto"])

        # FTS5 oficial solo encuentra evt-v2, nunca evt-v1 ni el candidato.
        r = self.run_py("scripts/query.py", "buscar", "dotacion", "--plano", "oficial", "--format", "json")
        self.assertEqual(r.returncode, 0, r.stderr)
        hits = json.loads(r.stdout)
        self.assertEqual([h["record_id"] for h in hits], ["evt-v2"])

    def test_build_falla_con_indice_desactualizado(self) -> None:
        v1 = self._event("evt-v1")
        (self.tmp / "ledger/events/v1.yaml").write_text(yaml.safe_dump(v1), encoding="utf-8")
        self.assertEqual(self.run_py("scripts/index.py").returncode, 0)
        # Añadir un nuevo registro sin reconstruir el índice debe bloquear build-data.py y timeline.py.
        v2 = self._event("evt-v2", created_at="2026-11-30T12:00:00Z")
        (self.tmp / "ledger/events/v2.yaml").write_text(yaml.safe_dump(v2), encoding="utf-8")
        self.assertNotEqual(self.run_py("scripts/build-data.py").returncode, 0)
        self.assertNotEqual(self.run_py("scripts/timeline.py").returncode, 0)

    def test_host_y_allowlist_no_evadibles_por_subcadena(self) -> None:
        from scripts.discover_official import allowed
        src = {"official_hosts": ["boe.es", "www.boe.es"],
               "document": {"url_allowlist": ["boe.es/diario_boe/"]}}
        self.assertTrue(allowed("https://www.boe.es/diario_boe/txt.php?id=1", src))
        self.assertFalse(allowed("https://evil.com/?next=boe.es/diario_boe/", src))
        self.assertFalse(allowed("https://evilboe.es/diario_boe/txt.php", src))

        # También debe fallar en validate.py si el snapshot declara un host no oficial.
        evil_url = "https://evil.com/?boe.es/diario_boe/txt.php"
        meta = yaml.safe_load((self.tmp / self.snap_rel).read_text(encoding="utf-8"))
        meta["url"] = evil_url
        meta["final_url"] = evil_url
        (self.tmp / self.snap_rel).write_text(yaml.safe_dump(meta), encoding="utf-8")
        ev = self._event("evt-evil")
        ev["source"] = {**self.source, "url": evil_url}
        (self.tmp / "ledger/events/evil.yaml").write_text(yaml.safe_dump(ev), encoding="utf-8")
        r = self.run_py("scripts/validate.py")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("official_hosts", r.stdout + r.stderr)

    def test_elections_sin_evidencia_falla_validate(self) -> None:
        (self.tmp / "config/elections.yaml").write_text(
            yaml.safe_dump({"schema_version": 1, "convocatoria": {"fecha": "2027-07-01", "source": None, "highlight": None}}),
            encoding="utf-8",
        )
        r = self.run_py("scripts/validate.py")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("elections.yaml", r.stdout + r.stderr)

    def test_query_financiacion_no_suma_fases_distintas_y_agrupa_territorio(self) -> None:
        ev = self._event("evt-fin", financiacion=[
            {"origen": "estatal", "phase": "anunciado", "funded_by_actor_id": "gobierno-central",
             "instrumento": "plan", "amount_status": "documented", "importe": "100.50", "moneda": "EUR",
             "source": self.source, "highlight": self.highlight},
            {"origen": "estatal", "phase": "pagado", "funded_by_actor_id": "gobierno-central",
             "instrumento": "transferencia", "amount_status": "documented", "importe": "40.25", "moneda": "EUR",
             "source": self.source, "highlight": self.highlight},
        ])
        (self.tmp / "ledger/events/fin.yaml").write_text(yaml.safe_dump(ev), encoding="utf-8")
        self.assertEqual(self.run_py("scripts/index.py").returncode, 0)

        r = self.run_py("scripts/query.py", "financiacion", "--group-by", "territorio", "--format", "json")
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = json.loads(r.stdout)
        # Deben salir dos filas separadas por fase (anunciado vs pagado), nunca 140.75.
        self.assertEqual(len(rows), 2)
        by_phase = {row["phase"]: row["total"] for row in rows}
        self.assertEqual(by_phase, {"anunciado": "100.50", "pagado": "40.25"})

        # Filtro --desde/--hasta sobre date_of_fact funciona.
        r2 = self.run_py("scripts/query.py", "actuaciones", "--desde", "2026-11-01", "--hasta", "2026-11-30", "--format", "json")
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertEqual([x["id"] for x in json.loads(r2.stdout)], ["evt-fin"])

    def test_triage_separa_ruido_de_normas_relevantes(self) -> None:
        from scripts.triage import classify
        cat, _ = classify("Real Decreto 1084/2026, de 30 de noviembre, por el que se declara el cese de don Pedro Sánchez Pérez-Castejón como Presidente del Gobierno.", "boe")
        self.assertEqual(cat, "prioridad_alta")
        cat2, _ = classify("Orden TED/1279/2026, de 26 de noviembre, por la que se modifica la Orden TED/1315/2022...", "boe")
        self.assertEqual(cat2, "prioridad_alta")
        cat3, _ = classify("Resolución de 23 de noviembre de 2026, por la que se resuelve la convocatoria de libre designación.", "boe")
        self.assertEqual(cat3, "ruido_administrativo")
        cat4, _ = classify("Anuncio de formalización de contratos de: TGSS-Dirección provincial de Badajoz.", "boe")
        self.assertEqual(cat4, "ruido_administrativo")

    def test_voto_parlamentario_valida_actores_y_exporta(self) -> None:
        (self.tmp / "ledger/votes").mkdir(parents=True, exist_ok=True)
        (self.tmp / "config/actors.yaml").write_text(
            yaml.safe_dump({"schema_version": 1, "actors": [
                {"id": "gobierno-central", "name": "Gobierno", "jurisdiction": "estatal", "territory_id": "ES"},
                {"id": "congreso", "name": "Congreso de los Diputados", "jurisdiction": "estatal", "territory_id": "ES"},
                {"id": "boe", "name": "BOE", "jurisdiction": "estatal", "territory_id": "ES"},
                {"id": "pp", "name": "Partido Popular", "short": "PP", "type": "political_party", "jurisdiction": "estatal", "territory_id": "ES"},
                {"id": "vox", "name": "Vox", "short": "Vox", "type": "political_party", "jurisdiction": "estatal", "territory_id": "ES"},
                {"id": "psoe", "name": "PSOE", "short": "PSOE", "type": "political_party", "jurisdiction": "estatal", "territory_id": "ES"},
            ]}, allow_unicode=True),
            encoding="utf-8",
        )
        vote_doc = {
            "id": "voto-test-1",
            "schema_version": 1,
            "kind": "vote",
            "status": "verified",
            "chamber": "congreso",
            "expediente": "121/000001",
            "date_of_fact": "2026-12-01",
            "claim": "Votación plenaria sobre el proyecto de ley de prueba.",
            "topic": ["vivienda"],
            "attribution": {
                "issued_by_actor_id": "congreso",
                "executed_by_actor_id": "congreso",
                "territory_ids": ["ES"],
            },
            "resultado": "aprobado",
            "totales": {"si": 184, "no": 160, "abstencion": 6, "no_vota": 0},
            "por_partido": [
                {"party_actor_id": "pp", "grupo": "GP Popular", "si": 132, "no": 0, "abstencion": 0, "no_vota": 0, "sentido": "a_favor"},
                {"party_actor_id": "vox", "grupo": "GP VOX", "si": 52, "no": 0, "abstencion": 0, "no_vota": 0, "sentido": "a_favor"},
                {"party_actor_id": "psoe", "grupo": "GP Socialista", "si": 0, "no": 116, "abstencion": 0, "no_vota": 0, "sentido": "en_contra"},
            ],
            "created_at": "2026-12-01T12:00:00Z",
            "source": self.source,
            "highlight": self.highlight,
            "verification": self.verification,
        }
        vote_file = self.tmp / "ledger/votes/v1.yaml"
        vote_file.write_text(yaml.safe_dump(vote_doc, allow_unicode=True), encoding="utf-8")

        self.assertEqual(self.run_py("scripts/index.py").returncode, 0)
        r_val = self.run_py("scripts/validate.py")
        self.assertEqual(r_val.returncode, 0, r_val.stdout + r_val.stderr)
        r_bld = self.run_py("scripts/build-data.py")
        self.assertEqual(r_bld.returncode, 0, r_bld.stdout + r_bld.stderr)

        votes = json.loads((self.tmp / "site/src/data/votes.json").read_text(encoding="utf-8"))
        self.assertEqual([v["id"] for v in votes], ["voto-test-1"])
        tl = json.loads((self.tmp / "site/src/data/timeline.json").read_text(encoding="utf-8"))
        self.assertEqual(tl["entradas"][0]["tipo"], "votacion_parlamentaria")
        parties = json.loads((self.tmp / "site/src/data/parties.json").read_text(encoding="utf-8"))
        self.assertEqual([p["id"] for p in parties], ["pp", "vox", "psoe"])

        # Partido inexistente en por_partido debe fallar validate.py.
        vote_doc["por_partido"][0]["party_actor_id"] = "partido-inventado"
        vote_file.write_text(yaml.safe_dump(vote_doc, allow_unicode=True), encoding="utf-8")
        r_bad = self.run_py("scripts/validate.py")
        self.assertNotEqual(r_bad.returncode, 0)
        self.assertIn("partido-inventado", r_bad.stdout + r_bad.stderr)


if __name__ == "__main__":
    unittest.main()
