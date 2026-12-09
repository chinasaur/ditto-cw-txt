import unittest

from gutenberg_to_ditto import normalize_text, unwrap_paragraphs


class NormalizeTextTests(unittest.TestCase):
    def test_semicolons_are_replaced_with_commas(self) -> None:
        self.assertEqual(
            normalize_text("He paused; then he left.", expand_abbreviations=False),
            "He paused, then he left.",
        )

    def test_cottontail_spelling_is_consistent(self) -> None:
        normalized = normalize_text(
            "Flopsy, Mopsy, and Cotton-tail.",
            expand_abbreviations=False,
        )
        self.assertIn("Cottontail", normalized)
        self.assertNotIn("Cotton-tail", normalized)


class UnwrapParagraphTests(unittest.TestCase):
    def test_hard_wrap_hyphen_continuation_is_joined(self) -> None:
        paragraphs = unwrap_paragraphs(["A wonder-", "ful rabbit ran away."])
        self.assertEqual(paragraphs, ["A wonderful rabbit ran away."])

    def test_real_hyphenated_compound_is_preserved(self) -> None:
        paragraphs = unwrap_paragraphs(
            ["A Cotton-tail rabbit ran away.", "", "Then it ran."]
        )
        self.assertEqual(paragraphs, ["A Cotton-tail rabbit ran away.", "Then it ran."])


if __name__ == "__main__":
    unittest.main()
