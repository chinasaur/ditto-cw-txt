import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from gutenberg_to_ditto import (
    build_parser,
    extract_body_lines,
    format_book,
    main,
    normalize_text,
    unwrap_paragraphs,
)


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

    def test_apostrophes_are_removed_by_default_and_can_be_kept(self) -> None:
        self.assertEqual(normalize_text("Don't take Peter's hat."), "Dont take Peters hat.")
        self.assertEqual(
            normalize_text("Don't take Peter's hat.", strip_apostrophes=False),
            "Don't take Peter's hat.",
        )

    def test_semicolons_are_replaced_with_commas(self) -> None:
        self.assertEqual(
            normalize_text("He paused; then he left.", expand_abbreviations=False),
            "He paused, then he left.",
        )

    def test_double_quotes_are_removed(self) -> None:
        self.assertEqual(
            normalize_text('She said "hello" aloud.', strip_quotes=False),
            "She said hello aloud.",
        )

    def test_ellipsis_runs_become_one_period(self) -> None:
        self.assertEqual(
            normalize_text("She waited.... Then she left...", expand_abbreviations=False),
            "She waited. Then she left.",
        )

    def test_em_dash_before_opening_quote_does_not_create_double_comma(self) -> None:
        self.assertEqual(
            normalize_text('said,--"I will get a doll"', expand_abbreviations=False),
            "said, I will get a doll",
        )

    def test_exclamation_marks_are_replaced_with_periods(self) -> None:
        self.assertEqual(
            normalize_text("Stop thief!", expand_abbreviations=False),
            "Stop thief.",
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

    def test_title_page_byline_and_publisher_are_removed_but_chapter_is_kept(self) -> None:
        paragraphs = unwrap_paragraphs(
            [
                "THE GARDEN",
                "",
                "BY JANE WRITER",
                "",
                "Published by Example Press",
                "",
                "The Example Publishing Company",
                "",
                "CHAPTER I.",
                "",
                "The garden was full of flowers.",
            ],
            title="The Garden",
            author="Jane Writer",
        )
        self.assertEqual(paragraphs, ["CHAPTER I.", "The garden was full of flowers."])

    def test_publisher_blocks_after_an_epigraph_are_removed(self) -> None:
        paragraphs = unwrap_paragraphs(
            [
                "Pussy-cat sits by the fire, how should she be fair?",
                "",
                "Old Rhyme.",
                "",
                "FREDERICK WARNE",
                "",
                "First published 1905",
                "",
                "Printed and bound in Great Britain by Example Press",
                "",
                "Once upon a time there was a Pussy-cat called Ribby.",
            ]
        )
        self.assertEqual(
            paragraphs,
            [
                "Pussy-cat sits by the fire, how should she be fair?",
                "Old Rhyme.",
                "Once upon a time there was a Pussy-cat called Ribby.",
            ],
        )

    def test_project_gutenberg_html_notice_is_removed_before_story(self) -> None:
        paragraphs = unwrap_paragraphs(
            [
                "Note: Project Gutenberg also has an HTML version of this file.",
                "",
                "See 123-h.htm or 123-h.zip:",
                "",
                "(https://www.gutenberg.org/dirs/1/2/3/123-h.htm)",
                "",
                "Once upon a time, there was a mouse.",
            ]
        )
        self.assertEqual(paragraphs, ["Once upon a time, there was a mouse."])

    def test_author_credit_line_is_removed(self) -> None:
        paragraphs = unwrap_paragraphs(
            [
                "A short opening verse.",
                "",
                "_Author of_",
                '_"The Tale of Peter Rabbit," &c._',
                "",
                "Once upon a time there was a kitten.",
            ]
        )
        self.assertEqual(
            paragraphs,
            ["A short opening verse.", "Once upon a time there was a kitten."],
        )

    def test_asterisk_divider_is_removed_even_before_a_postscript(self) -> None:
        paragraphs = unwrap_paragraphs(
            [
                "The story reached its conclusion.",
                "",
                "* * * * *",
                "",
                "(A final note from the narrator.)",
            ]
        )
        self.assertEqual(
            paragraphs,
            ["The story reached its conclusion.", "(A final note from the narrator.)"],
        )

    def test_multiblock_dedication_and_title_subtitle_are_removed(self) -> None:
        dedication = unwrap_paragraphs(
            [
                "FOR ALL LITTLE FRIENDS",
                "",
                "OF",
                "",
                "MR.",
                "",
                "MCGREGOR & PETER & BENJAMIN",
                "",
                "It is said that lettuce is soporific.",
            ]
        )
        self.assertEqual(dedication, ["It is said that lettuce is soporific."])

        italic_dedication = unwrap_paragraphs(
            [
                "_for_",
                "",
                "THE REAL LITTLE LUCIE",
                "",
                "OF NEWLANDS",
                "",
                "Once upon a time there was a little girl called Lucie.",
            ]
        )
        self.assertEqual(
            italic_dedication,
            ["Once upon a time there was a little girl called Lucie."],
        )

        subtitle = unwrap_paragraphs(
            [
                "THE TALE OF SAMUEL WHISKERS",
                "",
                "Or, The Roly-Poly Pudding",
                "",
                "Once upon a time there was an old cat.",
            ],
            title="The Tale of Samuel Whiskers, Or, The Roly-Poly Pudding",
        )
        self.assertEqual(subtitle, ["Once upon a time there was an old cat."])

    def test_trailing_title_page_and_colophon_after_end_marker_are_removed(self) -> None:
        paragraphs = unwrap_paragraphs(
            [
                "The story has now finished.",
                "",
                "THE END.",
                "",
                "THE TALE OF THE FLOPSY BUNNIES",
                "",
                "BY BEATRIX POTTER",
                "",
                "F. WARNE & Co",
            ],
            title="The Tale of the Flopsy Bunnies",
            author="Beatrix Potter",
        )
        self.assertEqual(paragraphs, ["The story has now finished."])

    def test_marker_variant_with_this_extracts_only_the_book_body(self) -> None:
        raw_text = """Header
*** START OF THIS PROJECT GUTENBERG EBOOK TEST ***
Story.
*** END OF THIS PROJECT GUTENBERG EBOOK TEST ***
Footer
"""
        self.assertEqual(extract_body_lines(raw_text), ["Story."])

    def test_prose_containing_the_title_is_not_mistaken_for_front_matter(self) -> None:
        paragraphs = unwrap_paragraphs(
            ["The Garden was a pleasant place to spend the afternoon."],
            title="The Garden",
        )
        self.assertEqual(paragraphs, ["The Garden was a pleasant place to spend the afternoon."])


class ArgumentParserTests(unittest.TestCase):
    def test_abbreviation_expansion_is_opt_in(self) -> None:
        parser = build_parser()
        self.assertFalse(parser.parse_args(["--input", "book.txt"]).expand_abbreviations)
        self.assertTrue(
            parser.parse_args(["--input", "book.txt", "--expand-abbreviations"]).expand_abbreviations
        )
        self.assertFalse(parser.parse_args(["--input", "book.txt"]).keep_apostrophes)
        self.assertTrue(
            parser.parse_args(["--input", "book.txt", "--keep-apostrophes"]).keep_apostrophes
        )

    def test_all_raw_files_are_formatted_into_output_dir(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            raw_dir = root / "raw"
            output_dir = root / "output"
            raw_dir.mkdir()
            for book_id, title in ((1, "The First Book"), (2, "The Second Book")):
                (raw_dir / f"pg{book_id}.txt").write_text(
                    f"""Title: {title}
Author: Example Author
*** START OF THE PROJECT GUTENBERG EBOOK TEST ***

A short story.
*** END OF THE PROJECT GUTENBERG EBOOK TEST ***
""",
                    encoding="utf-8",
                )

            with contextlib.redirect_stdout(io.StringIO()):
                result = main(
                    [
                        "--all",
                        "--cache-dir",
                        str(raw_dir),
                        "--output-dir",
                        str(output_dir),
                    ]
                )

            self.assertEqual(result, 0)
            self.assertEqual(
                sorted(path.name for path in output_dir.glob("*.txt")),
                ["the_first_book_pg1.txt", "the_second_book_pg2.txt"],
            )


class FormatBookTests(unittest.TestCase):
    def test_format_book_removes_apostrophes_by_default(self) -> None:
        raw_text = """Title: Peter's Story
Author: Beatrix Potter
*** START OF THE PROJECT GUTENBERG EBOOK TEST ***

Don't touch Peter's hat.
*** END OF THE PROJECT GUTENBERG EBOOK TEST ***
"""
        formatted, _, _ = format_book(raw_text, include_end=False)
        self.assertIn("Peters Story, by Beatrix Potter", formatted)
        self.assertIn("Dont touch Peters hat.", formatted)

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

    def test_trailing_colophon_is_removed_and_only_one_end_is_emitted(self) -> None:
        raw_text = """Title: The Tale of the Flopsy Bunnies
Author: Beatrix Potter
*** START OF THE PROJECT GUTENBERG EBOOK TEST ***

The story has now finished.
THE END.

THE TALE OF THE FLOPSY BUNNIES

BY BEATRIX POTTER

F. WARNE & Co
*** END OF THE PROJECT GUTENBERG EBOOK TEST ***
"""
        formatted, _, _ = format_book(raw_text)
        self.assertEqual(
            formatted,
            "The Tale of the Flopsy Bunnies, by Beatrix Potter\n\n"
            "The story has now finished.\n\n"
            "The End.\n",
        )


if __name__ == "__main__":
    unittest.main()
