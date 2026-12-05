"""Language rules must also match unknown IDs first registered at runtime."""
import itertools
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from language_rules import compile_matcher, matches, resolve_rule, select_rule


class LanguageRuleTests(unittest.TestCase):
    def test_default_search_and_explicit_boundaries(self):
        rule = compile_matcher("chinese_simplified")
        for value in ("chinese_simplified", "chinese_simplified_modded", "chinese_simplified_new_mod_v2", "other_chinese_simplified", "chinese_simplified_"):
            self.assertTrue(matches(rule, value))
        for value in ("", "chinese_traditional", "english", "中文"):
            self.assertFalse(matches(rule, value))

    def test_supported_regex_matches_python_search(self):
        cases = [r"^(?:a|b)+_?\d*$", r"[a-c][^x-z]*", r"a.*b?", r"\w+", r"a\$", r"^a(?:b*)?$", r"^a|b$", r"a$", r"^a", r"^^a$$", r"(?:^|b)a", r"a$\n", r"\^a\$", r"$", r"^"]
        strings = ["".join(chars) for length in range(5) for chars in itertools.product("ab_2x", repeat=length)]
        strings += ["a$", "a\nb", "É", "abc-9", "a\n", "a\n\n", "^a$", "\n", "b\na"]
        for pattern in cases:
            machine = compile_matcher(pattern)
            for value in strings:
                with self.subTest(pattern=pattern, value=value):
                    expected = value.isascii() and re.search(pattern, value, flags=re.ASCII) is not None
                    self.assertEqual(matches(machine, value), expected)

    def test_unsupported_features_fail_instead_of_changing_meaning(self):
        for pattern in ("[", r"(?i)english", r"(?=english)english", r"(a)\1", r"a{2}", r"\benglish\b", "中文"):
            with self.subTest(pattern=pattern), self.assertRaises(ValueError):
                compile_matcher(pattern)

    def test_conflicts_are_checked_for_actual_ids(self):
        rules = {p: compile_matcher(p) for p in ("english", "chinese_simplified")}
        self.assertEqual(select_rule(rules, "mod_english_translation"), "english")
        self.assertIsNone(select_rule(rules, "french"))
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            select_rule(rules, "english_chinese_simplified")
        self.assertEqual(compile_matcher("english")["exact"], "")
        self.assertEqual(compile_matcher("^english$")["exact"], "english")

    def test_exact_override_is_independent_of_rule_order(self):
        with self.assertRaisesRegex(ValueError, "nonempty"):
            resolve_rule({".*": {"family": "Inter"}}, "")
        rules = {"english": {"family": "Inter"}, "^english_special$": {"family": "Other"}}
        for ordered in (rules, dict(reversed(list(rules.items())))):
            self.assertEqual(resolve_rule(ordered, "english_special")[1]["family"], "Other")
            self.assertEqual(resolve_rule(ordered, "english_late_translation")[1]["family"], "Inter")


if __name__ == "__main__":
    unittest.main()
