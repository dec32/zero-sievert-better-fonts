"""Fixed regional font and metrics policy, including the non-alias default."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.game.languages import config_key, font_policy


class LanguagePolicyTests(unittest.TestCase):
    def test_regional_fonts_share_family_metrics(self):
        for language, region in [("chinese_simplified", "sc"), ("japanese", "jp"),
                                 ("chinese_traditional", "tc")]:
            with self.subTest(language=language):
                self.assertEqual(font_policy(language), (region, "lgc"))
                self.assertEqual(config_key(language), language)

    def test_korean_has_its_own_font_with_lgc_metrics(self):
        self.assertEqual(font_policy("korean"), ("kr", "lgc"))
        self.assertEqual(config_key("korean"), "korean")

    def test_other_official_languages_use_default(self):
        for language in ("english", "spanish_es", "spanish_latam", "pt_br", "german",
                         "french", "italian", "russian", "turkish", "polish"):
            with self.subTest(language=language):
                self.assertEqual(font_policy(language), ("lgc", "lgc"))
                self.assertEqual(config_key(language), "default")

    def test_translation_mod_ids_are_not_inferred_from_substrings(self):
        for language in ("chinese_simplified_modded", "mod_japanese", "not_english",
                         "CHINESE_SIMPLIFIED", "zh-CN", "unknown"):
            with self.subTest(language=language):
                self.assertEqual(config_key(language), "default")

    def test_empty_or_nonstring_id_is_rejected_by_cli_policy(self):
        for language in ("", None, 1):
            with self.assertRaisesRegex(ValueError, "nonempty"):
                font_policy(language)


if __name__ == "__main__":
    unittest.main()
