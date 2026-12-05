"""Fixed regional font and metrics policy, including the non-alias default."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from languages import font_policy, profile_key


class LanguagePolicyTests(unittest.TestCase):
    def test_cjk_languages(self):
        for language, region in [("chinese_simplified", "sc"), ("japanese", "jp"),
                                 ("chinese_traditional", "tc"), ("korean", "tc")]:
            with self.subTest(language=language):
                self.assertEqual(font_policy(language), (region, "cjk"))
                self.assertEqual(profile_key(language), f"{region}_cjk")

    def test_other_official_languages_use_tc_lgc(self):
        for language in ("english", "spanish_es", "spanish_latam", "pt_br", "german",
                         "french", "italian", "russian", "turkish", "polish"):
            with self.subTest(language=language):
                self.assertEqual(font_policy(language), ("tc", "lgc"))

    def test_translation_mod_ids_are_not_inferred_from_substrings(self):
        for language in ("chinese_simplified_modded", "mod_japanese", "not_english",
                         "CHINESE_SIMPLIFIED", "zh-CN", "unknown"):
            with self.subTest(language=language):
                self.assertEqual(profile_key(language), "tc_lgc")

    def test_empty_or_nonstring_id_is_rejected_by_cli_policy(self):
        for language in ("", None, 1):
            with self.assertRaisesRegex(ValueError, "nonempty"):
                font_policy(language)


if __name__ == "__main__":
    unittest.main()
