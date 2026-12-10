#!/usr/bin/env python3
"""Fetch Project Gutenberg texts and format them for the Ditto CW Android app."""

from __future__ import annotations

import argparse
import re
import sys
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

GUTENBERG_URLS = (
    "https://www.gutenberg.org/cache/epub/{book_id}/pg{book_id}.txt",
    "https://www.gutenberg.org/ebooks/{book_id}.txt.utf-8",
)
USER_AGENT = "ditto-cw-txt/0.1 (+https://github.com/chinasaur/ditto-cw-txt)"

START_MARKER_RE = re.compile(
    r"^\*\*\*\s*START OF (?:THE|THIS) PROJECT GUTENBERG EBOOK\b.*\*\*\*$",
    re.IGNORECASE,
)
END_MARKER_RE = re.compile(
    r"^\*\*\*\s*END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK\b.*\*\*\*$",
    re.IGNORECASE,
)

ABBREVIATIONS = {
    r"\bMr\.": "Mister",
    r"\bMrs\.": "Missus",
    r"\bDr\.": "Doctor",
    r"\bSt\.": "Saint",
}

PROTECTED_ABBREV_RE = re.compile(r"\b(Mr|Mrs|Ms|Dr|St|Prof|Rev|Sr|Jr)\.")

FRONT_MATTER_NOISE_RE = re.compile(
    r"(?i)^(?:"
    r"produced by\b|"
    r"the project gutenberg ebook of\b|"
    r"this ebook is for\b|"
    r"note: project gutenberg also has an html version\b|"
    r"see \d+-h\.(?:htm|zip)\b|"
    r"transcribed by\b|"
    r"proofread(?:ing)?\b|"
    r"credits?:\s*|"
    r"release date:\s*|"
    r"language:\s*|"
    r"character set encoding:\s*|"
    r"author of\b|"
    r"first published\b|"
    r"this impression\b|"
    r"universal copyright notice\b|"
    r"all rights reserved\b|"
    r"printed and bound\b|"
    r"printed (?:by|in)\b|"
    r"published (?:by|in)\b|"
    r"publisher\b|"
    r"edition\b.*\b\d{4}\b|"
    r"penguin books\b|"
    r".*&\s*co\.?(?:\s|$)|"
    r"frederick warne\b|"
    r"dedication\b|"
    r"dedicated to\b|"
    r"illustrated by\b|"
    r"copyright\b"
    r")"
)

FRONT_MATTER_LEADING_ONLY_RE = re.compile(r"(?i)^(?:by|and|for|of|mr\.?|london|new york)$")
AUTHOR_CREDIT_RE = re.compile(r"(?i)^\s*_*\s*author of(?:\b|_)")
ASTERISK_DIVIDER_RE = re.compile(r"^\s*\*(?:\s*\*)+\s*$")

BACK_MATTER_NOISE_RE = re.compile(
    r"(?i)^(?:"
    r"the end\.?|"
    r"finis\.?|"
    r"\*(?:\s*\*)+|"
    r"transcriber'?s note:?.*|"
    r"end of (?:the )?project gutenberg(?:'s)?\b.*"
    r")$"
)

SHORT_AND_PAIRS = {
    ("hands", "knees"),
    ("bread", "milk"),
    ("in", "out"),
    ("peas", "beans"),
    ("up", "down"),
    ("back", "forth"),
    ("to", "fro"),
}


def fetch_book(book_id: int, cache_dir: Path = Path("raw"), force: bool = False) -> Path:
    """Download a Project Gutenberg UTF-8 text file into cache_dir unless cached."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / f"pg{book_id}.txt"
    if target.exists() and not force:
        return target

    last_error: Exception | None = None
    for template in GUTENBERG_URLS:
        url = template.format(book_id=book_id)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = resp.read()
            target.write_bytes(data)
            return target
        except (urllib.error.URLError, TimeoutError) as exc:
            last_error = exc
    raise RuntimeError(f"Failed to download eBook #{book_id}: {last_error}") from last_error


def parse_gutenberg_header(raw_text: str) -> tuple[str | None, str | None]:
    """Extract Title and Author from the Project Gutenberg header."""
    title: str | None = None
    author: str | None = None
    for line in raw_text.splitlines()[:80]:
        if START_MARKER_RE.match(line.strip()):
            break
        if line.startswith("Title:") and title is None:
            title = line.split(":", 1)[1].strip()
        elif line.startswith("Author:") and author is None:
            author = line.split(":", 1)[1].strip()
    return title, author


def extract_body_lines(raw_text: str) -> list[str]:
    """Normalize line endings and return lines between START and END markers."""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.splitlines()

    start_idx = next((i for i, l in enumerate(lines) if START_MARKER_RE.match(l.strip())), None)
    end_idx = next((i for i, l in enumerate(lines) if END_MARKER_RE.match(l.strip())), None)

    if start_idx is not None and end_idx is not None and end_idx > start_idx:
        return lines[start_idx + 1 : end_idx]
    if start_idx is not None:
        return lines[start_idx + 1 :]
    return lines


def strip_bracketed_illustrations(lines: list[str]) -> list[str]:
    """Remove single-line and multi-line [Illustration...] or [Transcriber's Note...] blocks."""
    cleaned: list[str] = []
    in_bracket_block = False
    for line in lines:
        s = line.strip()
        if in_bracket_block:
            if "]" in s:
                in_bracket_block = False
            continue
        if re.match(r"^\[(?:Illustration|Transcriber'?s Note)\b", s, flags=re.IGNORECASE):
            if "]" not in s:
                in_bracket_block = True
            continue
        cleaned.append(s)
    return cleaned


def _is_explicit_front_matter_block(block: str) -> bool:
    """Identify publisher, copyright, and Gutenberg metadata blocks anywhere in the text."""
    compact = re.sub(r"\s+", " ", block).strip()
    if not compact:
        return True
    if FRONT_MATTER_NOISE_RE.match(compact):
        return True
    if re.fullmatch(r"(?:18|19|20)\d{2}\.?", compact):
        return True
    if re.search(
        r"(?i)\b(?:copyright|all rights reserved|pgdp\.net|frederick warne|penguin books|"
        r"published by|printed by|printed in|publishing company|publisher)\b|"
        r"https?://www\.gutenberg\.org/",
        compact,
    ):
        return True
    if re.search(r"\b(?:Company|Press|Publishers|Limited)\b|\b(?:Ltd|Inc)\.", compact):
        return True
    return False


def _is_front_matter_block(
    block: str,
    title: str | None,
    author: str | None,
    *,
    allow_all_caps: bool = True,
) -> bool:
    """Heuristically identify title-page and dedication blocks before prose starts."""
    compact = re.sub(r"\s+", " ", block).strip()
    compact = re.sub(r"_([^_]+)_", r"\1", compact)
    if not compact:
        return True
    if re.match(
        r"(?i)^(?:chapter|part|book|volume)\s+(?:\d+|[ivxlcdm]+|[a-z]+)(?:[.:](?:\s+.*)?|\s+.*)?$",
        compact,
    ):
        return False
    if _is_explicit_front_matter_block(compact) or FRONT_MATTER_LEADING_ONLY_RE.match(compact):
        return True
    # All-caps short blocks (e.g., "THE TALE OF / PETER RABBIT / BY / BEATRIX POTTER")
    letters = [c for c in compact if c.isalpha()]
    if (
        allow_all_caps
        and len(letters) > 1
        and all(c.isupper() for c in letters)
        and len(compact) <= 180
    ):
        return True
    # Matches extracted Title or Author lines
    norm_block = re.sub(r"[^a-z0-9]+", " ", compact.lower()).strip()
    for meta, is_author in ((title, False), (author, True)):
        if meta:
            norm_meta = re.sub(r"[^a-z0-9]+", " ", meta.lower()).strip()
            parts = re.split(r"[,;:]", meta)
            title_parts = []
            for index in range(len(parts)):
                for candidate in (parts[index], ", ".join(parts[index:])):
                    normalized = re.sub(r"[^a-z0-9]+", " ", candidate.lower()).strip()
                    if normalized:
                        title_parts.append(normalized)
            if (
                norm_block == norm_meta
                or (not is_author and norm_block in title_parts)
                or (is_author and norm_block == f"by {norm_meta}")
            ):
                return True
    return False


def unwrap_paragraphs(
    lines: list[str],
    title: str | None = None,
    author: str | None = None,
) -> list[str]:
    """Strip front/back matter noise and join wrapped lines into paragraph strings."""
    source_lines = strip_bracketed_illustrations(lines)
    lines = []
    in_author_credit = False
    for line in source_lines:
        if in_author_credit:
            if not line:
                in_author_credit = False
                lines.append(line)
            continue
        if AUTHOR_CREDIT_RE.match(line):
            in_author_credit = True
            continue
        if not ASTERISK_DIVIDER_RE.fullmatch(line):
            lines.append(line)

    # Group non-empty lines into raw blocks separated by blank lines,
    # keeping trailing '--' / em-dash continuations attached to the next block.
    raw_blocks: list[str] = []
    buf: list[str] = []
    for s in lines:
        if not s:
            if buf:
                if buf[-1].endswith("--") or buf[-1].endswith("\u2014"):
                    buf[-1] = buf[-1].rstrip("-\u2014 ")
                    continue
                raw_blocks.append(" ".join(buf))
                buf = []
        else:
            if buf and buf[-1].endswith("-") and s and s[0].islower():
                buf[-1] = buf[-1][:-1] + s
            else:
                buf.append(s)
    if buf:
        raw_blocks.append(" ".join(buf))

    raw_blocks = [block for block in raw_blocks if not _is_explicit_front_matter_block(block)]

    # Drop leading title-page / publisher / dedication blocks until prose begins
    idx = 0
    while idx < len(raw_blocks) and _is_front_matter_block(raw_blocks[idx], title, author):
        idx += 1
    raw_blocks = raw_blocks[idx:]

    # A colophon or repeated title page may follow the story's own end marker.
    while raw_blocks:
        last_block = re.sub(r"\s+", " ", raw_blocks[-1]).strip()
        if BACK_MATTER_NOISE_RE.match(last_block):
            raw_blocks.pop()
        elif re.search(r"(?:^|\s)THE END\.?\s*$", raw_blocks[-1]):
            without_end_marker = re.sub(
                r"(?:^|\s)THE END\.?\s*$", "", raw_blocks[-1]
            ).strip()
            if without_end_marker:
                raw_blocks[-1] = without_end_marker
            else:
                raw_blocks.pop()
        elif _is_front_matter_block(last_block, title, author, allow_all_caps=False):
            raw_blocks.pop()
        else:
            break

    return raw_blocks


def normalize_text(
    text: str,
    expand_abbreviations: bool = False,
    strip_quotes: bool = False,
    strip_apostrophes: bool = True,
) -> str:
    """Normalize Unicode typography, Gutenberg markup, dashes, and optional abbreviations."""
    # Map common typographic punctuation before NFKD
    text = (
        text.replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u2014", "--")
        .replace("\u2013", "-")
        .replace("\u2026", "...")
    )
    # Fold accented Latin letters to ASCII equivalents
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))

    # Strip underscore italic emphasis
    text = re.sub(r"_([^_]+)_", r"\1", text)

    # The source uses both spellings for Peter's sister's name.
    text = re.sub(r"\bCotton-tail\b", "Cottontail", text)

    if expand_abbreviations:
        for pattern, replacement in ABBREVIATIONS.items():
            text = re.sub(pattern, replacement, text)

    text = PROTECTED_ABBREV_RE.sub(lambda match: match.group(1), text)

    # Strip leading double-hyphens at the start of a paragraph (e.g., --"I will not...)
    text = re.sub(r"^\s*--\s*", "", text)
    # Keep repeated-word double-hyphens (e.g. lippity--lippity) as a single hyphen
    text = re.sub(r"\b([A-Za-z]+)--(\1)\b", r"\1-\2", text, flags=re.IGNORECASE)
    # Double-hyphen right after sentence-ending punctuation + quote becomes a space
    text = re.sub(r"(?<=[.!?][\"'])\s*--\s*", " ", text)
    # Double-hyphen right before a closing quote becomes a comma inside the quote
    text = re.sub(r"([A-Za-z0-9])--([\"'])(?=\s|$)", r"\1,\2", text)
    # Convert remaining double-hyphens into comma pauses
    text = re.sub(r"\s*--\s*", ", ", text)

    # Ditto CW is easier to follow without semicolon or exclamation punctuation.
    text = text.replace(";", ",").replace("!", ".")

    # Ellipses are not useful for Ditto CW; keep one sentence-ending period.
    text = re.sub(r"\.{3,}", ".", text)

    # Ditto CW does not key double quotation marks cleanly.
    text = text.replace('"', "")

    if strip_apostrophes:
        text = text.replace("'", "")

    text = re.sub(r",\s*,+", ",", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def split_sentences(paragraph: str, max_chars: int = 60) -> list[str]:
    """Split a paragraph into sentences without breaking on abbreviations or lowercase continuations."""
    placeholder = "\x00"
    protected = PROTECTED_ABBREV_RE.sub(lambda m: m.group(1) + placeholder, paragraph)
    # Only split when the following token begins with an uppercase letter or opening quote
    parts = re.split(r"(?<=[.!?]['\"])\s+(?=[A-Z\"'])|(?<=[.!?])\s+(?=[A-Z\"'])", protected)
    sentences = [part.replace(placeholder, ".").strip() for part in parts if part.strip()]

    # Merge tiny sentence fragments (e.g. "Buzz." + "Buzz." + "Buzzz.") if they fit in max_chars
    merged: list[str] = []
    for sent in sentences:
        if merged and len(sent) < 14 and len(merged[-1]) + 1 + len(sent) <= max_chars:
            merged[-1] = f"{merged[-1]} {sent}"
        else:
            merged.append(sent)
    return merged


def _is_list_comma(sentence: str, match: re.Match[str]) -> bool:
    """Return True if splitting at this comma would break inside a short 'A, B, and C' list."""
    left = sentence[: match.start()]
    right = sentence[match.end() :]
    if re.match(r"^and\s+[A-Z]", right) and len(left) < 35:
        return True
    if re.search(r",\s*\S+$", left) and re.match(r"^(?:and|or)\s+\S+", right):
        return True
    return False


def _is_short_pair_and(sentence: str, match: re.Match[str]) -> bool:
    """Return True if splitting before 'and' would break a short noun/adverb pair."""
    left = sentence[: match.start()]
    right = sentence[match.end() :]
    if not right.startswith("and "):
        return False
    left_words = left.split()
    right_words = right.split()
    prev_word = left_words[-1].lower() if left_words else ""
    next_word = right_words[1].lower() if len(right_words) > 1 else ""
    if (prev_word, next_word) in SHORT_AND_PAIRS:
        return True
    if prev_word in {"his", "her", "their", "our", "my", "some", "the", "a", "an"}:
        return True
    return False


def split_long_sentence(sentence: str, max_len: int = 60, min_chunk: int = 16) -> list[str]:
    """Recursively split a long sentence at natural clause boundaries."""
    if len(sentence) <= max_len:
        return [sentence]

    patterns = (
        r"(?<=[;:])\s+",
        r"(?<=,)\s+(?=(?:and|but|for|so|or|nor|yet|who|which|where|when|leaving|waving|carrying|upsetting|looking)\b)",
        r"(?<=,)\s+",
        r"\s+(?=(?:as if|so that|if|till|until|where|when|while|because|upon|planting|to frighten|and|but|or)\b)",
    )
    for idx, pattern in enumerate(patterns):
        if idx == 3 and len(sentence) <= max(max_len + 5, 65):
            continue
        matches = list(re.finditer(pattern, sentence))
        if idx in (1, 2):
            matches = [m for m in matches if not _is_list_comma(sentence, m)]
        if idx == 3:
            matches = [m for m in matches if not _is_short_pair_and(sentence, m)]
            matches = [
                m
                for m in matches
                if not (sentence[m.end() :].startswith("if ") and sentence[: m.start()].endswith("as"))
                and not (sentence[m.end() :].startswith("that ") and sentence[: m.start()].endswith("so"))
            ]
        valid = [m for m in matches if m.start() >= min_chunk and (len(sentence) - m.end()) >= min_chunk]
        if valid:
            mid = len(sentence) / 2
            best = min(valid, key=lambda m: abs(m.start() - mid))
            left = sentence[: best.start()].strip()
            right = sentence[best.end() :].strip()
            return split_long_sentence(left, max_len, min_chunk) + split_long_sentence(
                right, max_len, min_chunk
            )
    return [sentence]


def format_book(
    raw_text: str,
    *,
    max_chars: int = 60,
    min_chunk: int = 16,
    expand_abbreviations: bool = False,
    strip_quotes: bool = False,
    strip_apostrophes: bool = True,
    blank_lines: bool = True,
    include_title: bool = True,
    include_end: bool = True,
) -> tuple[str, str | None, str | None]:
    """Convert raw Project Gutenberg text into Ditto CW formatted text and return (text, title, author)."""
    title, author = parse_gutenberg_header(raw_text)
    body_lines = extract_body_lines(raw_text)
    paragraphs = unwrap_paragraphs(body_lines, title=title, author=author)

    blocks: list[list[str]] = []
    if include_title and title:
        byline = f"{title}, by {author}" if author else title
        byline = normalize_text(
            byline,
            expand_abbreviations=expand_abbreviations,
            strip_quotes=strip_quotes,
            strip_apostrophes=strip_apostrophes,
        )
        blocks.append([byline])

    for para in paragraphs:
        norm = normalize_text(
            para,
            expand_abbreviations=expand_abbreviations,
            strip_quotes=strip_quotes,
            strip_apostrophes=strip_apostrophes,
        )
        para_lines: list[str] = []
        for sent in split_sentences(norm, max_chars=max_chars):
            para_lines.extend(split_long_sentence(sent, max_len=max_chars, min_chunk=min_chunk))
        if para_lines:
            blocks.append(para_lines)

    if include_end:
        blocks.append(["The End."])

    out_lines: list[str] = []
    for i, block in enumerate(blocks):
        if blank_lines and i > 0:
            out_lines.append("")
        out_lines.extend(block)

    return "\n".join(out_lines) + "\n", title, author


def slugify(text: str) -> str:
    """Convert a book title into a lowercase underscore-delimited filename slug."""
    ascii_text = unicodedata.normalize("NFKD", text)
    ascii_text = "".join(ch for ch in ascii_text if not unicodedata.combining(ch))
    slug = re.sub(r"[^a-z0-9]+", "_", ascii_text.lower()).strip("_")
    return slug or "book"


def infer_book_id(input_path: Path) -> int | None:
    """Extract a Project Gutenberg numeric ID from a filename like pg14838.txt."""
    m = re.search(r"pg(\d+)", input_path.stem)
    return int(m.group(1)) if m else None


def _format_input_file(
    raw_path: Path,
    *,
    book_id: int | None,
    output_path: Path | None,
    output_dir: Path,
    max_chars: int,
    min_chunk: int,
    expand_abbreviations: bool,
    strip_quotes: bool,
    strip_apostrophes: bool,
    blank_lines: bool,
    include_title: bool,
    include_end: bool,
) -> Path:
    raw_text = raw_path.read_text(encoding="utf-8-sig")
    formatted, title, author = format_book(
        raw_text,
        max_chars=max_chars,
        min_chunk=min_chunk,
        expand_abbreviations=expand_abbreviations,
        strip_quotes=strip_quotes,
        strip_apostrophes=strip_apostrophes,
        blank_lines=blank_lines,
        include_title=include_title,
        include_end=include_end,
    )

    if output_path is None:
        slug = slugify(title) if title else raw_path.stem
        suffix = f"_pg{book_id}" if book_id is not None else ""
        output_path = output_dir / f"{slug}{suffix}.txt"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(formatted, encoding="utf-8")

    all_lines = formatted.splitlines()
    non_empty = [line for line in all_lines if line]
    max_line = max((len(line) for line in non_empty), default=0)
    print(
        f"Wrote {output_path} ({len(non_empty)} non-empty lines / {len(all_lines)} total, "
        f"max {max_line} chars, {output_path.stat().st_size} bytes)"
    )
    return output_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Download and format Project Gutenberg books for Ditto CW."
    )
    parser.add_argument(
        "book_id",
        nargs="?",
        type=int,
        help="Project Gutenberg eBook ID (e.g. 14838 or 17089).",
    )
    parser.add_argument(
        "-i",
        "--input",
        type=Path,
        help="Path to an already-downloaded raw Gutenberg .txt file.",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Format every .txt file in --cache-dir (default: raw/).",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Explicit output .txt path (default: <output-dir>/<title_slug>_pg<id>.txt).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("output"),
        help="Directory for formatted output files (default: output).",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path("raw"),
        help="Directory for cached raw files and --all inputs (default: raw).",
    )
    parser.add_argument(
        "--force-download",
        action="store_true",
        help="Re-download from Project Gutenberg even if cached.",
    )
    parser.add_argument(
        "--max-chars",
        type=int,
        default=60,
        help="Target maximum characters per line before clause splitting (default: 60).",
    )
    parser.add_argument(
        "--min-chunk",
        type=int,
        default=16,
        help="Minimum characters for a split clause fragment (default: 16).",
    )
    parser.add_argument(
        "--expand-abbreviations",
        action="store_true",
        help="Expand Mr./Mrs./Dr./St. to their full forms.",
    )
    parser.add_argument(
        "--strip-quotes",
        action="store_true",
        help="Strip quotation marks (apostrophes are removed unless --keep-apostrophes is set).",
    )
    parser.add_argument(
        "--keep-apostrophes",
        action="store_true",
        help="Keep apostrophes instead of removing them by default.",
    )
    parser.add_argument(
        "--no-blank-lines",
        action="store_true",
        help="Omit blank lines between paragraphs.",
    )
    parser.add_argument(
        "--no-title",
        action="store_true",
        help="Omit the opening title/author line.",
    )
    parser.add_argument(
        "--no-end",
        action="store_true",
        help="Omit the closing 'The End.' line.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.all:
        if args.book_id is not None or args.input is not None:
            parser.error("--all cannot be combined with book_id or --input.")
        if args.output is not None:
            parser.error("--output cannot be used with --all; use --output-dir.")
        if args.force_download:
            parser.error("--force-download cannot be used with --all.")
        raw_paths = sorted(args.cache_dir.glob("*.txt"))
        if not raw_paths:
            parser.error(f"No .txt input files found in {args.cache_dir}.")
        for raw_path in raw_paths:
            _format_input_file(
                raw_path,
                book_id=infer_book_id(raw_path),
                output_path=None,
                output_dir=args.output_dir,
                max_chars=args.max_chars,
                min_chunk=args.min_chunk,
                expand_abbreviations=args.expand_abbreviations,
                strip_quotes=args.strip_quotes,
                strip_apostrophes=not args.keep_apostrophes,
                blank_lines=not args.no_blank_lines,
                include_title=not args.no_title,
                include_end=not args.no_end,
            )
        return 0

    if args.book_id is None and args.input is None:
        parser.error("Provide either a Project Gutenberg book_id or --input <file>.")

    if args.input is not None:
        raw_path = args.input
        book_id = args.book_id or infer_book_id(raw_path)
    else:
        book_id = args.book_id
        raw_path = fetch_book(book_id, cache_dir=args.cache_dir, force=args.force_download)

    _format_input_file(
        raw_path,
        book_id=book_id,
        output_path=args.output,
        output_dir=args.output_dir,
        max_chars=args.max_chars,
        min_chunk=args.min_chunk,
        expand_abbreviations=args.expand_abbreviations,
        strip_quotes=args.strip_quotes,
        strip_apostrophes=not args.keep_apostrophes,
        blank_lines=not args.no_blank_lines,
        include_title=not args.no_title,
        include_end=not args.no_end,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
