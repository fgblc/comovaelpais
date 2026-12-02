#!/usr/bin/env python3
"""Pruebas de evasión del contrato de auditoría (sección 16)."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent


class AuditTest(unittest.TestCase):
    def test_exportador_excluye_superados(self) -> None:
        # Ningún registro publicado puede estar superado por otro verificado.
        d = json.loads((REPO / "site/src/data/claims.json").read_text(encoding="utf-8"))
        ids = {r.get("id") for r in d}
        superseded = {r.get("supersedes") for r in d if r.get("supersedes")}
        self.assertTrue(ids.isdisjoint(superseded))

    def test_procedencia_presente_y_sin_fabricaciones(self) -> None:
        d = json.loads((REPO / "site/src/data/claims.json").read_text(encoding="utf-8"))
        self.assertTrue(d, "sin hechos publicados")
        a = d[0]["_audit"]
        self.assertEqual(a["parser_version"], "html_text:v1")
        self.assertEqual(len(a["instantanea_sha256"]), 64)
        self.assertEqual(len(a["texto_sha256"]), 64)
        self.assertEqual(len(a["registro_sha256"]), 64)
        # El commit 4e106ff declara Agent: arquitectura y Bead-Id: espana2030-aw3.9, pero no Run-Id.
        self.assertEqual(a["agente"], "arquitectura")
        self.assertEqual(a["bead"], "espana2030-aw3.9")
        self.assertEqual(a["run"], "No registrado")
        self.assertNotEqual(a["revisor"], "No registrado")

    def test_receta_fijada_a_commit(self) -> None:
        html = (REPO / "site/dist/hechos/index.html").read_text(encoding="utf-8")
        self.assertIn("Procedencia técnica", html)
        self.assertIn("git checkout --detach", html)
        self.assertNotIn("git checkout main", html)
        # Los datos ausentes deben figurar explícitamente como «No registrado» (sección 16).
        self.assertIn("No registrado", html)

    def test_sin_auditoria_total_en_html(self) -> None:
        html = (REPO / "site/dist/hechos/index.html").read_text(encoding="utf-8")
        for frase in ("verdad demostrada", "auditabilidad total", "revisión humana realizada"):
            self.assertNotIn(frase, html.lower())

    def test_supersedes_invalido_falla(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            for folder in ("schema", "config", "scripts", "ledger/claims", "corpus", "site/src/data"):
                (tmp / folder).mkdir(parents=True, exist_ok=True)
            for s in (REPO / "schema").glob("*.json"):
                shutil.copy(s, tmp / "schema" / s.name)
            shutil.copy(REPO / "scripts/validate.py", tmp / "scripts/validate.py")
            claim = {
                "id": "x", "schema_version": 1, "kind": "claim", "status": "verified",
                "claim": "Afirmacion verificada de prueba.", "topic": ["x"],
                "created_at": "2026-01-01T00:00:00Z", "supersedes": "no-existe",
                "verification": {"method": "m", "checked_at": "2026-01-01T00:00:00Z",
                                 "reviewer": "r", "attempted_refutation": True,
                                 "entailment": "supported"},
            }
            (tmp / "ledger/claims/x.yaml").write_text(yaml.safe_dump(claim), encoding="utf-8")
            r = subprocess.run([sys.executable, "scripts/validate.py"], cwd=tmp,
                               capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("supersedes", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
