#!/usr/bin/env python3
"""Pruebas de evasión de la portada cronológica (enmienda de Kimi)."""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent


class TimelineTest(unittest.TestCase):
    def test_dto_sin_fechas_derivadas(self) -> None:
        dto = json.loads((REPO / "site/src/data/timeline.json").read_text(encoding="utf-8"))
        self.assertEqual(dto["schema_version"], 1)
        self.assertFalse(dto["t0_verificada"])
        self.assertIsNone(dto["votacion"])
        self.assertIn("T0 pendiente", dto["mensaje_t0"])
        self.assertIn("no hay una fecha de votación verificada", dto["mensaje_votacion"])
        # Todas las entradas deben estar verificadas, tener fecha completa YYYY-MM-DD y respaldo completo.
        for entry in dto["entradas"]:
            self.assertEqual(entry["estado"], "verificada")
            self.assertRegex(entry["fecha"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertTrue(entry.get("_snapshot") and entry["_snapshot"].get("texto"))

    def test_claim_no_aparece_como_evento(self) -> None:
        dto = json.loads((REPO / "site/src/data/timeline.json").read_text(encoding="utf-8"))
        titulos = " ".join(e.get("titulo", "") for e in dto["entradas"])
        self.assertNotIn("Real Decreto 1044/2026", titulos)

    def test_sin_cuenta_atras_ni_progreso_en_html(self) -> None:
        html = (REPO / "site/dist/index.html").read_text(encoding="utf-8")
        # Excluir citas literales, JSON de casillas de programas y texto canónico de instantáneas oficiales.
        ui_only = re.sub(r'<script type="application/json" id="tile-data">.*?</script>', "", html, flags=re.S)
        ui_only = re.sub(r"<pre class=\"snapshot\">.*?</pre>", "", ui_only, flags=re.S)
        ui_only = re.sub(r"<blockquote class=\"quote\">.*?</blockquote>", "", ui_only, flags=re.S)
        for frase in ("días para", "días restantes", "progreso", "cumplimiento", "semáforo"):
            self.assertNotIn(frase, ui_only.lower())

    def test_estados_vacios_visibles(self) -> None:
        html = (REPO / "site/dist/index.html").read_text(encoding="utf-8")
        self.assertIn("T0 pendiente de verificación", html)
        self.assertIn("Todavía no hay una fecha de votación verificada", html)
        self.assertIn("Corte de esta edición", html)

    def test_logo_sin_simbolos_institucionales(self) -> None:
        svg = (REPO / "site/public/mark.svg").read_text(encoding="utf-8")
        self.assertIn('viewBox="0 0 220 112"', svg)
        for color in ("#e6b13c", "#c43c35", "#2662a8", "#4c9455"):
            self.assertIn(color, svg)
        for token in ("flag", "escudo", "text", "polyline", "circle"):
            self.assertNotIn(token, svg)

    def test_elections_sin_fecha_fabricada(self) -> None:
        cfg = yaml.safe_load((REPO / "config/elections.yaml").read_text(encoding="utf-8"))
        self.assertIsNone(cfg["convocatoria"]["fecha"])
        self.assertIsNone(cfg["convocatoria"]["source"])


if __name__ == "__main__":
    unittest.main()
