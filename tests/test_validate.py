#!/usr/bin/env python3
"""Pruebas de evasión del gate v1: cada caso intenta romper el contrato congelado.

Ejecutar: python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
RAW_TEXT = "El Boletín publica una dotación de 4.000 millones de euros para almacenamiento."
URL = "https://www.boe.es/note"


class GateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        for d in ("schema", "scripts", "config", "corpus/2026-01-01", "ledger/claims",
                  "ledger/events", "ledger/updates", "ledger/baseline", "ledger/indicators",
                  "ledger/observations", "ledger/commitments", "site/src/data"):
            (self.tmp / d).mkdir(parents=True, exist_ok=True)
        for schema in (REPO / "schema").glob("*.json"):
            shutil.copy(schema, self.tmp / "schema" / schema.name)
        shutil.copy(REPO / "scripts" / "validate.py", self.tmp / "scripts" / "validate.py")
        (self.tmp / "config" / "government.yaml").write_text(
            yaml.safe_dump({"government": {"toma_de_posesion": {"date": None}}}, allow_unicode=True),
            encoding="utf-8",
        )
        note = "Regla de evidencia: fuente, cita e instantánea."
        (self.tmp / "NOTAS.md").write_text(note, encoding="utf-8")
        (self.tmp / "config" / "mission.yaml").write_text(
            yaml.safe_dump({
                "schema_version": 1,
                "pagina": {"titulo": "Misión", "resumen": "Qué hacemos."},
                "sugerencias": {"habilitado": False},
                "bloques": [{
                    "id": "regla", "titulo": "Regla", "texto": "Fuente, cita e instantánea.",
                    "respaldo": {"path": "NOTAS.md", "quote": "Regla de evidencia",
                                 "sha256": hashlib.sha256(note.encode()).hexdigest(), "commit": "abc1234"},
                }],
            }, allow_unicode=True), encoding="utf-8"
        )
        (self.tmp / "config" / "actors.yaml").write_text(
            yaml.safe_dump({"schema_version": 1, "actors": [
                {"id": "gobierno-central"}, {"id": "miteco"}, {"id": "ine"}, {"id": "boe"},
            ]}, allow_unicode=True), encoding="utf-8"
        )
        (self.tmp / "config" / "territories.yaml").write_text(
            yaml.safe_dump({"schema_version": 1, "territories": [
                {"id": "ES"}, {"id": "ES-AN"},
            ]}, allow_unicode=True), encoding="utf-8"
        )
        (self.tmp / "config" / "sources.yaml").write_text(
            yaml.safe_dump({"sources": [{
                "id": "boe", "name": "BOE", "scope": "national", "tier": "primary",
                "official": True, "evidence_eligible": True, "publisher_actor_id": "boe",
                "official_hosts": ["boe.es"], "url": URL, "endpoint": URL,
                "discovery": {"method": "html_index", "endpoint": URL, "parser": "v1",
                              "pagination": "por_fecha", "auth": "none", "cost": "free"},
                "document": {"url_allowlist": [], "content_types": ["text/html"]},
                "adapter": "html", "cadence": "1d",
                "status": "verified", "verified_at": "2026-01-01T00:00:00Z",
            }]}, allow_unicode=True), encoding="utf-8"
        )
        sha = hashlib.sha256(RAW_TEXT.encode()).hexdigest()
        raw = self.tmp / "corpus" / "2026-01-01" / "boe-abc.raw"
        raw.write_text(RAW_TEXT, encoding="utf-8")
        meta = {
            "schema_version": 1, "id": "boe-abc", "url": URL, "publisher": "BOE",
            "tier": "primary", "fetched_at": "2026-01-01T00:00:00Z", "sha256": sha,
            "content_file": raw.name, "content_type": "text/plain", "source_id": "boe",
        }
        (raw.parent / "boe-abc.meta.yaml").write_text(
            yaml.safe_dump(meta, allow_unicode=True), encoding="utf-8"
        )
        self.snapshot = "corpus/2026-01-01/boe-abc.meta.yaml"
        self.sha = sha
        self.source = {
            "url": URL, "publisher": "BOE", "tier": "primary",
            "fetched_at": "2026-01-01T00:00:00Z", "sha256": sha, "snapshot": self.snapshot,
        }
        start = RAW_TEXT.index("una dotación de 4.000 millones de euros")
        self.highlight = {
            "quote": "una dotación de 4.000 millones de euros",
            "locator": "párrafo 1", "evidence_role": "documenta",
            "start_char": start, "end_char": start + len("una dotación de 4.000 millones de euros"),
        }
        self.verification = {
            "method": "lectura directa", "checked_at": "2026-01-02T00:00:00Z",
            "reviewer": "auditor", "attempted_refutation": True, "entailment": "supported",
        }
        self.attribution = {
            "issued_by_actor_id": "gobierno-central",
            "executed_by_actor_id": "miteco",
            "territory_ids": ["ES"],
        }
        self.claim = {
            "id": "2026-01-01-es-001", "schema_version": 1, "kind": "claim",
            "status": "verified", "claim": "El BOE publicó una dotación para almacenamiento.",
            "topic": ["energia"], "created_at": "2026-01-01T00:00:00Z",
            "source": self.source, "highlight": self.highlight, "verification": self.verification,
        }
        self.write(self.claim, "ledger/claims/valid.yaml")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, data: dict, relative: str) -> None:
        (self.tmp / relative).write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")

    def copy(self, data: dict) -> dict:
        return json.loads(json.dumps(data))

    def run_gate(self, readiness: bool = False) -> subprocess.CompletedProcess:
        args = ["scripts/validate.py"] + (["--readiness"] if readiness else [])
        return subprocess.run([sys.executable, *args], cwd=self.tmp, capture_output=True, text=True)

    def test_fixture_valida_pasa(self) -> None:
        r = self.run_gate()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_sin_schema_version_falla(self) -> None:
        claim = self.copy(self.claim)
        claim.pop("schema_version")
        self.write(claim, "ledger/claims/valid.yaml")
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_contenido_modificado_con_hash_antiguo_falla(self) -> None:
        (self.tmp / "corpus/2026-01-01/boe-abc.raw").write_text(RAW_TEXT + " INYECTADO.", encoding="utf-8")
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_url_no_registrada_falla(self) -> None:
        claim = self.copy(self.claim)
        claim["source"]["url"] = "https://evil.example/note"
        self.write(claim, "ledger/claims/valid.yaml")
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_fuente_secundaria_en_ledger_falla(self) -> None:
        claim = self.copy(self.claim)
        claim["source"]["tier"] = "secondary"
        self.write(claim, "ledger/claims/valid.yaml")
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_entailment_no_soportado_falla(self) -> None:
        claim = self.copy(self.claim)
        claim["verification"]["entailment"] = "partial"
        self.write(claim, "ledger/claims/valid.yaml")
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_fuente_no_elegible_como_evidencia_falla(self) -> None:
        cfg = yaml.safe_load((self.tmp / "config/sources.yaml").read_text(encoding="utf-8"))
        cfg["sources"][0]["evidence_eligible"] = False
        cfg["sources"][0]["purpose"] = "media_backlog"
        (self.tmp / "config/sources.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_ruta_absoluta_falla(self) -> None:
        claim = self.copy(self.claim)
        claim["source"]["snapshot"] = str(self.tmp / self.snapshot)
        self.write(claim, "ledger/claims/valid.yaml")
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_backlog_marcado_como_evidencia_falla(self) -> None:
        (self.tmp / "site/src/data/media.json").write_text(
            json.dumps([{"id": "m1", "evidencia": True}]), encoding="utf-8"
        )
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_candidato_en_dato_publico_falla(self) -> None:
        (self.tmp / "site/src/data/claims.json").write_text(
            json.dumps([{"id": "x", "status": "candidate"}]), encoding="utf-8"
        )
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_financiacion_mixta_falla(self) -> None:
        claim = self.copy(self.claim)
        claim["financiacion"] = [{
            "origen": "mixto", "phase": "concedido", "funded_by_actor_id": "gobierno-central",
            "instrumento": "subvencion", "amount_status": "documented", "importe": "1000.00",
            "moneda": "EUR", "source": self.source, "highlight": self.highlight,
        }]
        self.write(claim, "ledger/claims/valid.yaml")
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_importe_con_ausencia_documentada_falla(self) -> None:
        claim = self.copy(self.claim)
        claim["financiacion"] = [{
            "origen": "estatal", "phase": "concedido", "funded_by_actor_id": "gobierno-central",
            "instrumento": "subvencion", "amount_status": "not_documented", "importe": "0",
            "source": self.source, "highlight": self.highlight,
        }]
        self.write(claim, "ledger/claims/valid.yaml")
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_observacion_sin_snapshot_falla(self) -> None:
        observation = self.copy(self.claim)
        observation.update({
            "id": "obs-001", "kind": "observation", "indicator_id": "ipc",
            "periodo": "2025-12", "valor": 2.8, "release_date": "2026-01-13", "vintage": "2026-01",
        })
        observation["source"].pop("snapshot")
        self.write(observation, "ledger/observations/obs.yaml")
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_observacion_valida_pasa(self) -> None:
        observation = self.copy(self.claim)
        observation.update({
            "id": "obs-001", "kind": "observation", "indicator_id": "ipc",
            "periodo": "2025-12", "valor": 2.8, "release_date": "2026-01-13", "vintage": "2026-01",
        })
        self.write(observation, "ledger/observations/obs.yaml")
        indicator = {
            "id": "ipc", "schema_version": 1, "kind": "indicator", "status": "verified",
            "nombre": "IPC", "unidad": "%", "definicion": "Variación interanual del índice general.",
            "fuente_id": "ine", "created_at": "2026-01-01T00:00:00Z",
            "baseline_observation_id": "obs-001",
        }
        self.write(indicator, "ledger/indicators/ipc.yaml")
        r = self.run_gate()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_estado_cumplido_con_evidencia_vacia_falla(self) -> None:
        commitment = self.copy(self.claim)
        commitment.update({
            "id": "cmp-001", "kind": "commitment", "promise": "Reducir el precio de la electricidad.",
            "date": "2026-01-01", "attribution": self.attribution,
            "target": {"value": 100, "by": "2027-12-31", "source": self.source, "highlight": self.highlight},
            "rule": {"version": "1", "indicator_id": "precio", "operator": "<=", "threshold": 100,
                     "direction": "minimizar", "periodo": "2027", "deadline": "2027-12-31",
                     "revision_policy": "sin_datos"},
            "status_detail": {"current": "cumplido", "observation_id": "obs-001",
                              "source": {}, "highlight": {}, "verification": {}},
        })
        self.write(commitment, "ledger/cmp.yaml")
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_event_update_baseline_validos_pasan(self) -> None:
        common = {"schema_version": 1, "status": "verified", "created_at": "2026-01-01T00:00:00Z",
                  "source": self.source, "highlight": self.highlight, "verification": self.verification}
        event = {**common, "id": "evt-001", "kind": "event", "claim": "Se publicó una dotación.",
                 "topic": ["energia"], "attribution": self.attribution}
        update = {**common, "id": "upd-001", "kind": "update", "promise_id": "cmp-001",
                  "date": "2026-01-02", "status_from": "sin_datos", "status_to": "en_curso",
                  "rule_version": "1", "observation_id": "obs-001"}
        baseline = {**common, "id": "base-001", "kind": "baseline", "indicator_id": "ipc",
                    "observation_id": "obs-001"}
        observation = self.copy(self.claim)
        observation.update({
            "id": "obs-001", "kind": "observation", "indicator_id": "ipc",
            "periodo": "2025-12", "valor": 2.8, "release_date": "2026-01-13", "vintage": "2026-01",
        })
        commitment = self.copy(self.claim)
        commitment.update({
            "id": "cmp-001", "kind": "commitment", "promise": "Reducir el precio de la electricidad.",
            "date": "2026-01-01", "attribution": self.attribution,
            "target": {"value": 100, "by": "2027-12-31", "source": self.source, "highlight": self.highlight},
            "rule": {"version": "1", "indicator_id": "ipc", "operator": "<=", "threshold": 100,
                     "direction": "minimizar", "periodo": "2027", "deadline": "2027-12-31",
                     "revision_policy": "sin_datos"},
            "status_detail": {"current": "en_curso", "observation_id": "obs-001",
                              "source": self.source, "highlight": self.highlight,
                              "verification": self.verification},
        })
        for name, data in (("event", event), ("update", update), ("baseline", baseline),
                           ("observation", observation)):
            self.write(data, f"ledger/{name}.yaml")
        self.write(commitment, "ledger/commitments/cmp.yaml")
        indicator = {
            "id": "ipc", "schema_version": 1, "kind": "indicator", "status": "verified",
            "nombre": "IPC", "unidad": "%", "definicion": "Variación interanual del índice general.",
            "fuente_id": "ine", "created_at": "2026-01-01T00:00:00Z",
        }
        self.write(indicator, "ledger/indicators/ipc.yaml")
        r = self.run_gate()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_mision_con_cita_falsa_falla(self) -> None:
        path = self.tmp / "config/mission.yaml"
        mission = yaml.safe_load(path.read_text(encoding="utf-8"))
        mission["bloques"][0]["respaldo"]["quote"] = "texto que no existe"
        path.write_text(yaml.safe_dump(mission, allow_unicode=True), encoding="utf-8")
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_mision_con_hash_obsoleto_falla(self) -> None:
        path = self.tmp / "config/mission.yaml"
        mission = yaml.safe_load(path.read_text(encoding="utf-8"))
        mission["bloques"][0]["respaldo"]["sha256"] = "0" * 64
        path.write_text(yaml.safe_dump(mission, allow_unicode=True), encoding="utf-8")
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_actor_desconocido_falla(self) -> None:
        event = self.copy(self.claim)
        event.update({
            "id": "evt-001", "kind": "event", "claim": "Se publicó una dotación.",
            "topic": ["energia"], "attribution": {
                "issued_by_actor_id": "actor-inventado", "executed_by_actor_id": None,
                "territory_ids": ["ES"],
            },
        })
        self.write(event, "ledger/actor.yaml")
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_territorio_desconocido_falla(self) -> None:
        event = self.copy(self.claim)
        event.update({
            "id": "evt-002", "kind": "event", "claim": "Actuación en territorio inventado.",
            "topic": ["energia"], "attribution": self.attribution,
            "territory_ids": ["ES-XX"],
        })
        self.write(event, "ledger/territorio.yaml")
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_readiness_no_cuenta_fuente_mediatica(self) -> None:
        cfg = yaml.safe_load((self.tmp / "config/sources.yaml").read_text(encoding="utf-8"))
        src = cfg["sources"][0]
        src["tier"] = "secondary"
        src["purpose"] = "media_backlog"
        src["evidence_eligible"] = False
        (self.tmp / "config/sources.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
        r = self.run_gate(readiness=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ninguna fuente OFICIAL", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
