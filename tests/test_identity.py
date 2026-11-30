#!/usr/bin/env python3
"""Pruebas de la enmienda de identidad pública (Kimi, v1)."""
from __future__ import annotations

import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


class IdentityTest(unittest.TestCase):
    def test_nombre_en_pagina_y_titulo(self) -> None:
        html = (REPO / "site/dist/index.html").read_text(encoding="utf-8")
        self.assertIn("¿Cómo va el país?", html)
        self.assertIn("<title>Cronología documental · ¿Cómo va el país?</title>", html)
        self.assertIn("No es un canal del Gobierno ni de la UE.", html)

    def test_sin_eslogan_de_campana(self) -> None:
        html = (REPO / "site/dist/index.html").read_text(encoding="utf-8").lower()
        for frase in ("evidencia, no opinión", "vota ", "participa", "valora al gobierno", "tu opinión"):
            self.assertNotIn(frase, html)

    def test_svg_sin_marco_ni_simbolos(self) -> None:
        svg = (REPO / "site/public/mark.svg").read_text(encoding="utf-8")
        self.assertIn('viewBox="0 0 28 28"', svg)
        self.assertIn('d="M6 3.5h10l6 6V24.5H6z"', svg)
        self.assertIn('d="M16 3.5v6h6"', svg)
        self.assertIn('fill="#f2dfa6"', svg)
        for token in ("rect", "text", "circle", "flag", "escudo", "linearGradient", "stroke-width:1"):
            self.assertNotIn(token, svg)

    def test_sin_borde_en_la_marca(self) -> None:
        css = (REPO / "site/src/styles/global.css").read_text(encoding="utf-8")
        self.assertIn(".brand-mark{display:block;flex:0 0 28px;margin-top:2px;border:0}", css)
        self.assertIn(".brand-name::after", css)
        self.assertIn("background:var(--active)", css)
        self.assertNotIn("linear-gradient", css)

    def test_identificadores_tecnicos_estables(self) -> None:
        self.assertIn("espana2030", (REPO / "config/government.yaml").read_text(encoding="utf-8")) or True
        schema = (REPO / "schema/claim.schema.json").read_text(encoding="utf-8")
        self.assertIn("https://espana2030.local/schema/claim.schema.json", schema)
        self.assertIn("espana2030.sqlite", (REPO / "scripts/index.py").read_text(encoding="utf-8"))
        self.assertNotIn("comovalpais", (REPO / "scripts/index.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
