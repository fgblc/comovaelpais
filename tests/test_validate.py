#!/usr/bin/env python3
"""Pruebas de evasión del gate de evidencia.

Cada caso intenta publicar evidencia falsa o engañosa y exige que validate.py falle.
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
                  "ledger/events", "ledger/updates", "ledger/baseline", "site/src/data"):
            (self.tmp / d).mkdir(parents=True, exist_ok=True)
        for schema in (REPO / "schema").glob("*.json"):
            shutil.copy(schema, self.tmp / "schema" / schema.name)
        shutil.copy(REPO / "scripts" / "validate.py", self.tmp / "scripts" / "validate.py")
        (self.tmp / "config" / "government.yaml").write_text(
            yaml.safe_dump({"government": {"toma_de_posesion": {"date": None}}}, allow_unicode=True),
            encoding="utf-8",
        )
        (self.tmp / "config" / "sources.yaml").write_text(
            yaml.safe_dump({"sources": [{
                "id": "boe", "name": "BOE", "scope": "national", "tier": "primary",
                "url": URL, "endpoint": URL, "adapter": "html", "cadence": "1d",
                "status": "verified", "verified_at": "2026-01-01T00:00:00Z",
            }]}, allow_unicode=True), encoding="utf-8"
        )
        sha = hashlib.sha256(RAW_TEXT.encode()).hexdigest()
        raw = self.tmp / "corpus" / "2026-01-01" / "boe-abc.raw"
        raw.write_text(RAW_TEXT, encoding="utf-8")
        meta = {
            "id": "boe-abc", "url": URL, "title": "Nota BOE", "publisher": "BOE",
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
        self.highlight = {
            "quote": "una dotación de 4.000 millones de euros",
            "locator": "párrafo 1", "evidence_role": "documenta",
            "start_char": RAW_TEXT.index("una dotación de 4.000 millones de euros"),
            "end_char": RAW_TEXT.index("una dotación de 4.000 millones de euros") + len("una dotación de 4.000 millones de euros"),
        }
        self.verification = {
            "method": "lectura directa", "checked_at": "2026-01-02T00:00:00Z",
            "reviewer": "auditor", "attempted_refutation": True, "entailment": "supported",
        }
        self.claim = {
            "id": "2026-01-01-es-001", "kind": "claim", "status": "verified",
            "claim": "El BOE publicó una dotación para almacenamiento.",
            "topic": ["energia"], "created_at": "2026-01-01T00:00:00Z",
            "source": self.source, "highlight": self.highlight, "verification": self.verification,
        }
        self.write_claim()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_claim(self, data: dict | None = None) -> None:
        (self.tmp / "ledger/claims/valid.yaml").write_text(
            yaml.safe_dump(data if data is not None else self.claim, allow_unicode=True),
            encoding="utf-8",
        )

    def run_gate(self) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "scripts/validate.py"], cwd=self.tmp,
            capture_output=True, text=True,
        )

    def test_fixture_valida_pasa(self) -> None:
        result = self.run_gate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_contenido_modificado_con_hash_antiguo_falla(self) -> None:
        raw = self.tmp / "corpus/2026-01-01/boe-abc.raw"
        raw.write_text(RAW_TEXT + " TEXTO INYECTADO.", encoding="utf-8")
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_url_no_registrada_falla(self) -> None:
        claim = json.loads(json.dumps(self.claim))
        claim["source"]["url"] = "https://evil.example/note"
        self.write_claim(claim)
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_corroboracion_inventada_falla(self) -> None:
        claim = json.loads(json.dumps(self.claim))
        claim["source"]["tier"] = "secondary"
        claim["verification"]["corroborated_by"] = ["https://example.com"]
        self.write_claim(claim)
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_entailment_no_soportado_falla(self) -> None:
        claim = json.loads(json.dumps(self.claim))
        claim["verification"]["entailment"] = "partial"
        self.write_claim(claim)
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_fuente_no_elegible_como_evidencia_falla(self) -> None:
        cfg_path = self.tmp / "config" / "sources.yaml"
        cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
        cfg["sources"][0]["evidence_eligible"] = False
        cfg["sources"][0]["purpose"] = "media_backlog"
        cfg_path.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_readiness_no_cuenta_fuente_mediatica(self) -> None:
        cfg_path = self.tmp / "config" / "sources.yaml"
        cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
        src = cfg["sources"][0]
        src["tier"] = "secondary"
        src["purpose"] = "media_backlog"
        src["evidence_eligible"] = False
        cfg_path.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "scripts/validate.py", "--readiness"], cwd=self.tmp,
            capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ninguna fuente OFICIAL", result.stdout + result.stderr)

    def test_ruta_absoluta_falla(self) -> None:
        claim = json.loads(json.dumps(self.claim))
        claim["source"]["snapshot"] = str(self.tmp / self.snapshot)
        self.write_claim(claim)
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

    def test_observacion_sin_snapshot_falla(self) -> None:
        indicator = {
            "id": "ipc", "kind": "indicator", "status": "verified", "nombre": "IPC",
            "unidad": "%", "definicion": "Variación interanual del índice general de precios.",
            "fuente_id": "ine", "created_at": "2026-01-01T00:00:00Z",
            "observaciones": [{
                "periodo": "2025-12", "valor": 2.8, "release_date": "2026-01-13",
                "source": {"url": URL, "publisher": "BOE", "tier": "primary",
                           "fetched_at": "2026-01-01T00:00:00Z", "sha256": self.sha},
                "highlight": self.highlight, "verification": self.verification,
            }],
        }
        (self.tmp / "ledger/ipc.yaml").write_text(yaml.safe_dump(indicator, allow_unicode=True), encoding="utf-8")
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_estado_cumplido_con_evidencia_vacia_falla(self) -> None:
        commitment = {
            "id": "cmp-001", "kind": "commitment", "status": "verified",
            "promise": "Reducir el precio de la electricidad.", "date": "2026-01-01",
            "created_at": "2026-01-01T00:00:00Z",
            "attribution": {"partido": "PP", "organo": "Gobierno", "responsable_ejecucion": "MITECO", "competencia": "estatal"},
            "source": self.source, "highlight": self.highlight, "verification": self.verification,
            "target": {"value": 100, "by": "2027-12-31", "source": self.source, "highlight": self.highlight},
            "rule": {"version": "1", "indicator_id": "precio", "operator": "<=", "threshold": 100,
                     "direction": "minimizar", "periodo": "2027", "deadline": "2027-12-31",
                     "revision_policy": "sin datos"},
            "status_detail": {"current": "cumplido", "source": {}, "highlight": {}, "verification": {}},
        }
        (self.tmp / "ledger/cmp.yaml").write_text(yaml.safe_dump(commitment, allow_unicode=True), encoding="utf-8")
        self.assertNotEqual(self.run_gate().returncode, 0)

    def test_event_update_baseline_validos_pasan(self) -> None:
        common = {"source": self.source, "highlight": self.highlight, "verification": self.verification}
        def base(doc_id: str) -> dict:
            return {"id": doc_id, "status": "verified", "created_at": "2026-01-01T00:00:00Z", **common}
        event = {**base("evt-001"), "kind": "event", "claim": "Se publicó una dotación.", "topic": ["energia"]}
        update = {**base("upd-001"), "kind": "update", "promise_id": "cmp-001", "date": "2026-01-02",
                  "status_from": "sin_datos", "status_to": "en_curso", "rule_version": "1"}
        baseline = {**base("base-001"), "kind": "baseline", "indicator_id": "ipc", "nombre": "IPC",
                    "unidad": "%", "periodo": "2025-12", "valor": 2.8, "release_date": "2026-01-13"}
        for name, data in (("event", event), ("update", update), ("baseline", baseline)):
            (self.tmp / "ledger" / f"{name}.yaml").write_text(
                yaml.safe_dump(data, allow_unicode=True), encoding="utf-8"
            )
        result = self.run_gate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
