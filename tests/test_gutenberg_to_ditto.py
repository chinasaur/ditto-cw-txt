import unittest

from gutenberg_to_ditto import build_parser, format_book, normalize_text, unwrap_paragraphs


class NormalizeTextTests(unittest.TestCase):
    def test_abbreviations_are_preserved_without_periods_by_default(self) -> None:
        self.assertEqual(
            normalize_text("Mr. McGregor met Mrs. Rabbit, Dr. Brown, and St. Peter."),
            "Mr McGregor met Mrs Rabbit, Dr Brown, and St Peter.",
        )

    def test_abbreviations_can_be_expanded(self) -> None:
        self.assertEqual(
            normalize_text(
                "Mr. McGregor met Mrs. Rabbit, Dr. Brown, and St. Peter.",
                expand_abbreviations=True,
            ),
            "Mister McGregor met Missus Rabbit, Doctor Brown, and Saint Peter.",
        )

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


class ArgumentParserTests(unittest.TestCase):
    def test_abbreviation_expansion_is_opt_in(self) -> None:
        parser = build_parser()
        self.assertFalse(parser.parse_args(["--input", "book.txt"]).expand_abbreviations)
        self.assertTrue(
            parser.parse_args(["--input", "book.txt", "--expand-abbreviations"]).expand_abbreviations
        )


class FormatBookTests(unittest.TestCase):
    def test_default_preserves_abbreviations_without_periods_in_title_and_body(self) -> None:
        raw_text = """Title: Mr. Rabbit
Author: Mrs. Potter
*** START OF THE PROJECT GUTENBERG EBOOK TEST ***

Mrs. Potter met Dr. Brown in the garden.
*** END OF THE PROJECT GUTENBERG EBOOK TEST ***
"""
        formatted, _, _ = format_book(raw_text, include_end=False)
        self.assertIn("Mr Rabbit, by Mrs Potter", formatted)
        self.assertIn("Mrs Potter met Dr Brown in the garden.", formatted)


if __name__ == "__main__":
    unittest.main()
