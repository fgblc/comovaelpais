#!/usr/bin/env python3
"""Pruebas del almacenamiento content-addressed."""
from __future__ import annotations

import unittest

from scripts.store import canonical_text


class StoreTest(unittest.TestCase):
    def test_html_extrae_texto_y_version(self) -> None:
        html = b"<html><head><script>malicioso()</script></head><body><p>Dotacion de 4000 millones</p></body></html>"
        text, version = canonical_text(html, "text/html; charset=utf-8")
        self.assertIn("Dotacion de 4000 millones", text)
        self.assertNotIn("malicioso", text)
        self.assertEqual(version, "html_text:v1")

    def test_pdf_no_extraccion_silenciosa(self) -> None:
        text, version = canonical_text(b"%PDF-1.7", "application/pdf")
        self.assertIsNone(text)
        self.assertIn("sin_extraccion", version)

    def test_json_se_conserva_como_texto(self) -> None:
        raw = b'{"items":[]}'
        text, version = canonical_text(raw, "application/json")
        self.assertEqual(text, '{"items":[]}')
        self.assertEqual(version, "raw_json:v1")


if __name__ == "__main__":
    unittest.main()
