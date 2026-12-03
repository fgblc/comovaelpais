#!/usr/bin/env python3
"""Pruebas de identidad pública (¿Cómo va el país?)."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


class IdentityTest(unittest.TestCase):
    def test_nombre_en_pagina_y_titulo(self) -> None:
        html = (REPO / "site/dist/index.html").read_text(encoding="utf-8")
        self.assertIn("¿Cómo va el país?", html)
        self.assertIn("<title>Comparando lo prometido en campaña con la evolución real del país · ¿Cómo va el país?</title>", html)
        self.assertIn("No es un canal del Gobierno ni de la UE.", html)

    def test_sin_eslogan_de_campana(self) -> None:
        html = (REPO / "site/dist/index.html").read_text(encoding="utf-8")
        # Excluir citas literales y datos JSON de programas archivados al revisar eslóganes de la interfaz.
        ui_only = re.sub(r'<script type="application/json" id="tile-data">.*?</script>', "", html, flags=re.S)
        ui_only = re.sub(r'<pre class="snapshot">.*?</pre>', "", ui_only, flags=re.S)
        ui_only = re.sub(r'<blockquote class="quote">.*?</blockquote>', "", ui_only, flags=re.S)
        for frase in ("evidencia, no opinión", "vota ", "participa", "valora al gobierno", "tu opinión"):
            self.assertNotIn(frase, ui_only.lower())

    def test_svg_sin_marco_ni_simbolos(self) -> None:
        svg = (REPO / "site/public/mark.svg").read_text(encoding="utf-8")
        self.assertIn('viewBox="0 0 220 112"', svg)
        for color in ("#e6b13c", "#c43c35", "#2662a8", "#4c9455"):
            self.assertIn(f'stroke="{color}"', svg)
        for token in ("rect", "text", "circle", "flag", "escudo", "linearGradient", "stroke-width:1"):
            self.assertNotIn(token, svg)

    def test_estandar_marca_completo(self) -> None:
        icon_svg = (REPO / "assets/icon.svg").read_text(encoding="utf-8")
        for color in ("#e6b13c", "#c43c35", "#2662a8", "#4c9455"):
            self.assertIn(color, icon_svg)
        self.assertNotIn(">E<", icon_svg)
        for rel in (
            "assets/logo.png",
            "site/public/icon-180.png",
            "site/public/icon-512.png",
            "site/public/og-image.png",
            "site/public/site.webmanifest",
        ):
            self.assertTrue((REPO / rel).is_file(), f"Falta activo estándar de marca: {rel}")
        html = (REPO / "site/dist/index.html").read_text(encoding="utf-8")
        for expected in ('href="/mark.svg?v=2"', 'src="/mark.svg?v=2"', 'href="/icon-180.png?v=2"', 'href="/site.webmanifest?v=2"', 'content="/og-image.png?v=2"'):
            self.assertIn(expected, html)

    def test_sin_borde_ni_degradados_en_marca(self) -> None:
        css = (REPO / "site/src/styles/global.css").read_text(encoding="utf-8")
        self.assertIn(".brand-mark{display:block;width:84px;height:auto;flex:0 0 auto;border:0}", css)
        self.assertIn("var(--active)", css)
        self.assertNotIn("linear-gradient", css)

    def test_identificadores_tecnicos_estables(self) -> None:
        schema = (REPO / "schema/claim.schema.json").read_text(encoding="utf-8")
        self.assertIn("https://espana2030.local/schema/claim.schema.json", schema)
        self.assertIn("espana2030.sqlite", (REPO / "scripts/index.py").read_text(encoding="utf-8"))
        self.assertNotIn("comovalpais", (REPO / "scripts/index.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
