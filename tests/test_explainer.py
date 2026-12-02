#!/usr/bin/env python3
"""Pruebas de evasión de la enmienda explicador/comparación (sección 11)."""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent


ORIGINAL_TEXT = (REPO / "config/explainer.yaml").read_text(encoding="utf-8")
try:
    import yaml as _yaml
    ORIGINAL = _yaml.safe_dump(_yaml.safe_load(ORIGINAL_TEXT), allow_unicode=True, sort_keys=False)
except ImportError:
    ORIGINAL = ORIGINAL_TEXT


class ExplainerTest(unittest.TestCase):
    def run_gate(self) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "scripts/validate.py"], cwd=REPO,
                              capture_output=True, text=True)

    def test_fixture_valida(self) -> None:
        r = self.run_gate()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_tema_fuera_de_taxonomia_falla(self) -> None:
        p = REPO / "config/explainer.yaml"
        cfg = yaml.safe_load(p.read_text(encoding="utf-8"))
        cfg["temas"][0]["topics"] = ["no_existe"]
        try:
            p.write_text(yaml.safe_dump(cfg, allow_unicode=True))
            r = self.run_gate()
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("fuera de la taxonomía canónica", r.stdout + r.stderr)
        finally:
            p.write_text(ORIGINAL)

    def test_comparacion_habilitada_sin_cobertura_falla(self) -> None:
        p = REPO / "config/explainer.yaml"
        cfg = yaml.safe_load(p.read_text(encoding="utf-8"))
        cfg["programas"]["habilitado"] = True
        cfg["programas"]["documentos"] = []
        try:
            p.write_text(yaml.safe_dump(cfg, allow_unicode=True))
            r = self.run_gate()
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("sin documentos verificados", r.stdout + r.stderr)
        finally:
            p.write_text(ORIGINAL)

    def test_orden_no_alfabetico_falla(self) -> None:
        p = REPO / "config/explainer.yaml"
        cfg = yaml.safe_load(p.read_text(encoding="utf-8"))
        cfg["programas"]["habilitado"] = True
        cfg["programas"]["documentos"] = [{"id": "x"}]
        cfg["programas"]["orden"] = ["Vox", "PP"]
        try:
            p.write_text(yaml.safe_dump(cfg, allow_unicode=True))
            r = self.run_gate()
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("alfabético", r.stdout + r.stderr)
        finally:
            p.write_text(ORIGINAL)

    def test_paginas_explicador_generadas(self) -> None:
        dist = REPO / "site/dist/explicador"
        self.assertTrue((dist / "index.html").is_file())
        for tema in (
            "vivienda", "sanidad", "educacion", "igualdad", "proteccion-social", "empleo",
            "impuestos-economia", "energia-campo", "inmigracion", "justicia-seguridad",
            "infraestructuras", "instituciones-ue",
        ):
            self.assertTrue((dist / tema / "index.html").is_file(), tema)

    def test_sin_codificacion_valorativa_en_css(self) -> None:
        css = (REPO / "site/src/styles/global.css").read_text(encoding="utf-8")
        self.assertNotIn("semáforo", css)
        self.assertNotIn("#00ff00", css)


if __name__ == "__main__":
    unittest.main()
