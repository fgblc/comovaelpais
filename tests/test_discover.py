#!/usr/bin/env python3
"""Pruebas del descubridor oficial: solo fuentes elegibles, dedupe y sin noticias."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from scripts.discover_official import extract, from_rss, official_id

BASE = {"url": "https://boe.es/", "document": {"url_allowlist": []}}


class DiscoverTest(unittest.TestCase):
    def test_rss_extrae_referencias_oficiales(self) -> None:
        xml = b"""<?xml version="1.0"?><rss><channel>
          <item><title>Resolucion</title><link>https://boe.es/boe/dias/2026/11/30/a1</link>
          <guid>boe-a1</guid><pubDate>Mon, 30 Nov 2026 00:00:00 GMT</pubDate></item>
        </channel></rss>"""
        refs = from_rss(xml, BASE)
        self.assertEqual(len(refs), 1)
        self.assertEqual(refs[0]["official_id"], "boe-a1")
        self.assertIn("boe/dias", refs[0]["url"])

    def test_html_index_extrae_enlaces(self) -> None:
        html = b'<html><body><a href="/boe/dias/2026/11/30/a2">Disposicion 2</a></body></html>'
        refs = extract(html, {**BASE, "discovery": {"method": "html_index"}})
        self.assertEqual(len(refs), 1)
        self.assertTrue(refs[0]["url"].startswith("https://boe.es/"))

    def test_api_extrae_json_anidado(self) -> None:
        payload = json.dumps({"data": {"items": [
            {"id": "x1", "url": "https://boe.es/boe/dias/x1", "title": "Acto"},
            {"id": "x2", "link": "https://boe.es/boe/dias/x2"},
        ]}}).encode()
        refs = extract(payload, {**BASE, "discovery": {"method": "api"}})
        self.assertEqual({r["official_id"] for r in refs}, {"x1", "x2"})

    def test_sitemap_extrae_loc(self) -> None:
        xml = b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://boe.es/boe/dias/a3</loc></url></urlset>'
        refs = extract(xml, {**BASE, "discovery": {"method": "sitemap"}})
        self.assertEqual(len(refs), 1)

    def test_allowlist_filtra_fuera_de_DOMINIO(self) -> None:
        xml = b'<rss><channel><item><link>https://example.com/noticia</link><guid>g1</guid></item></channel></rss>'
        src = {"url": "https://boe.es/", "document": {"url_allowlist": ["boe.es/boe/"]}}
        self.assertEqual(from_rss(xml, src), [])

    def test_id_oficial_estable(self) -> None:
        self.assertEqual(official_id("https://boe.es/boe/dias/2026/11/30/a1"), "a1")


if __name__ == "__main__":
    unittest.main()
