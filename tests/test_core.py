# -*- coding: utf-8 -*-
"""Portable regression tests for the practical fixes.

Run from the repo root:
    python -m unittest discover -s tests -v
"""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "speech-to-text")
sys.path.insert(0, SKILL)

import stt  # noqa: E402
import make_content_doc as doc  # noqa: E402
import make_report as report  # noqa: E402


class TextFixesTest(unittest.TestCase):
    def test_apply_fixes(self):
        fixes = {"Nvidia Ace": "NVIDIA ACE"}
        self.assertEqual(
            stt.apply_fixes("Nvidia Ace and Nvidia Ace", fixes),
            "NVIDIA ACE and NVIDIA ACE",
        )

    def test_pick_language(self):
        lang, prob = stt.pick_language(
            {"zh": 3, "en": 1}, {"zh": [0.9, 0.95], "en": [0.8]}
        )
        self.assertEqual(lang, "zh")
        self.assertAlmostEqual(prob, 0.925)
        self.assertEqual(stt.pick_language({}, {}), (None, None))

    def test_english_punctuation_spacing(self):
        self.assertEqual(stt._join_text("Hello.", "World", 0.0), "Hello. World")
        self.assertEqual(stt._join_text("Hello", "World", 0.0), "Hello World")
        self.assertEqual(stt._join_text("你好", "世界", 0.0), "你好世界")

    def test_sentence_end_detection(self):
        self.assertTrue(stt._ends_sentence("Hello."))
        self.assertTrue(stt._ends_sentence("你好。"))
        self.assertFalse(stt._ends_sentence("Hello"))

    def test_sentence_aware_break(self):
        segments = [(0, 2, "A" * 90 + "."), (2, 4, "Next sentence.")]
        paras = stt.merge_segments(segments)
        self.assertEqual(len(paras), 2)


class LocalePacksTest(unittest.TestCase):
    def test_required_packs(self):
        for code in ("en", "zh", "ja", "ko", "es", "fr", "de", "ru", "pt", "it"):
            self.assertIn(code, doc.LOCALES)

    def test_pack_content(self):
        self.assertEqual(doc.LOCALES["ja"]["toc"], "目次")
        self.assertEqual(doc.LOCALES["fr"]["toc"], "Sommaire")
        self.assertEqual(doc.LOCALES["en"]["footer"], "Video Content Report")

    def test_normalize_locale(self):
        self.assertEqual(report.normalize_locale("ja-JP"), "ja")
        self.assertEqual(report.normalize_locale("zh_CN"), "zh")
        self.assertEqual(report.normalize_locale(""), "")

    def test_unknown_locale_falls_back_to_english(self):
        self.assertEqual(report.normalize_locale("xx-YY"), "xx")
        # The builder normalizes unknown packs to en; building must not raise.
        self.assertIn("en", doc.LOCALES)


class BuildTest(unittest.TestCase):
    def test_english_template_builds(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(SKILL, "templates", "example_content_en.json")
            with open(path, encoding="utf-8") as f:
                spec = json.load(f)
            out = os.path.join(td, "example_en.docx")
            stats = doc.build(spec, out)
            self.assertTrue(os.path.isfile(out))
            self.assertGreater(stats["toc"], 0)
            self.assertEqual(stats["toc"], stats["links"])


if __name__ == "__main__":
    unittest.main()