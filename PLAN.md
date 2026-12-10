# Planning: Project Gutenberg Books for Ditto CW

Goal: Download *The Tale of Peter Rabbit* from Project Gutenberg, clean and format it into a `.txt` file tailored for the **Ditto CW** Android app, document observations along the way, and use those findings to design a reusable Python script for additional Project Gutenberg books.

---

## 1. Target Format & Constraints (Ditto CW)

Ditto CW (WB1LLY) plays custom plain-text practice files using a **CW → Speech (TTS) → CW** loop:

- **File format:** UTF-8 plain text (`.txt`), LF (`\n`) line endings, no BOM.
- **Line semantics:** Each non-empty line is treated as a single exercise item (played in Morse, spoken via Android TTS, then repeated in Morse).
- **Formatting implications:**
  - Stray headers/markup should be removed; blank lines between paragraphs can be kept for readability (verify on Ditto CW that empty lines are skipped silently).
  - Project Gutenberg `.txt` files are hard-wrapped (~72 chars/line), which breaks sentences mid-phrase. Paragraphs must be **unwrapped** and then **re-segmented** into natural sentences or short clauses suitable for head-copying.
  - Mixed case should be preserved so Android TTS pronounces words naturally and the display remains readable (CW itself is case-insensitive).
  - Non-ASCII typography (smart quotes, em-dashes, ellipses) and Gutenberg markup (`_italics_`, `[Illustration]`) must be normalized or stripped.

---

## 2. Phase 1: Single-Book Workflow (*The Tale of Peter Rabbit*)

*The Tale of Peter Rabbit* by Beatrix Potter is **Project Gutenberg eBook `#14838`** (~1,000 words — short enough to inspect every output line by hand).

### Step 1: Fetch the Raw Text
- Download from Project Gutenberg:
  - Primary URL: `https://www.gutenberg.org/cache/epub/14838/pg14838.txt`
  - Fallback URL: `https://www.gutenberg.org/ebooks/14838.txt.utf-8`
- Save raw copy locally (e.g., `raw/pg14838.txt`) so cleaning iterations don't re-hit Project Gutenberg servers.
- Normalize `\r\n` → `\n` and strip any leading UTF-8 BOM (`\ufeff`).

### Step 2: Strip Project Gutenberg Boilerplate
- Strip everything outside `*** START ... ***` / `*** END ... ***`, strip `[Illustration]` and asterisk divider lines, and remove author-credit, publisher/copyright, and Gutenberg HTML notices even when interleaved with an epigraph or dedication, or placed after the story's end marker. Start the Ditto CW file with a single brief title/author line (e.g., `The Tale of Peter Rabbit, by Beatrix Potter`) followed by the story.
- *Naming & provenance:* Naming the output `output/<title_slug>_pg<id>.txt` (e.g., `output/the_tale_of_peter_rabbit_pg14838.txt`) permanently records the Project Gutenberg document ID, avoids collisions across editions, and sorts alphabetically by title in Ditto CW's Android file picker.
- *License note (from `raw/pg14838.txt`, Section 1.C):* For works in the U.S. public domain, modified/derivative files may omit the Project Gutenberg license boilerplate as long as references to the Project Gutenberg trademark are removed from the derivative file. Since PG boilerplate is identical across books and `_pg<id>` records the source, no separate `_front_matter.txt` file is needed.

### Step 3: Normalize Text, Abbreviations & Punctuation
- Strip underscore italic markers: `_Peter_` → `Peter`.
- Convert Unicode typography to ASCII:
  - `“`, `”` → `"` (or strip double quotes if noisy in CW)
  - `‘`, `’` → `'`
  - `—` (em-dash) / `--` → `, ` or ` - `
  - `…` → `...` (or `.`)
  - Normalize accented characters if needed (e.g., `café` → `cafe` if CW doesn't handle diacritics).
- **Preserve abbreviations by default without periods:** `Mr.`, `Mrs.`, `Dr.`, and `St.` become `Mr`, `Mrs`, `Dr`, and `St`. This avoids abbreviation periods in Morse while leaving normal TTS pronunciation available.
- **Expand abbreviations only when requested:** The CLI's `--expand-abbreviations` option maps `Mr.` → `Mister`, `Mrs.` → `Missus`, `Dr.` → `Doctor`, and `St.` → `Saint` before sentence splitting.
- **Remove apostrophes by default:** Use `--keep-apostrophes` to retain apostrophes when desired.
- Collapse repeated spaces and trim whitespace on every line.
- **Decision to verify on device:** Which punctuation marks does Ditto CW actually key in Morse vs skip, and which ones improve or hurt head-copy practice?

### Step 4: Unwrap & Segment into Head-Copy Lines
- Join hard-wrapped lines within each blank-line-separated paragraph into single paragraph strings, also handling special continuations (e.g., indented lists after `were--` or colons before a blank line).
- Split paragraphs into sentences (handling any remaining abbreviations safely).
- **Break long sentences at natural clause boundaries** (e.g., targeting ~60–80 chars max per line) by splitting at `;`, `:`, `--`/`—`, and `,` (with coordinating conjunctions like `, and`, `, but`, `, so` preferred over splitting short lists).
- Preserve single blank lines between paragraphs for human readability (and verify during device testing that Ditto CW skips blank lines cleanly).

### Step 5: Inspect & Test in Ditto CW on Android
- Save formatted file to `output/the_tale_of_peter_rabbit_pg14838.txt`.
- Review all lines visually (~120–130 short lines after clause splitting).
- Copy file to Android device and import via **Exercise → ADDED → ADD NEW FILE**.
- Test playback with **Shuffle OFF** (to preserve story order) and record observations below.

---

## 3. Notes Along the Way

*(Update this section as we fetch, inspect, and test on the device.)*

### Initial Research Notes
- **eBook ID check:** On Project Gutenberg, `#14838` is the text/illustrated eBook of *The Tale of Peter Rabbit*; `#12702` is the audiobook (MP3), so `#14838` is the one to download.
- **Environment:** Python `3.14.10` is available locally (`python3`), so standard library tools (`urllib.request`, `re`, `unicodedata`, `pathlib`, `argparse`) are sufficient with zero third-party dependencies required for Phase 2.

### Observations from Raw `pg14838.txt`
- **File stats:** 25,952 bytes, 603 lines total, CRLF (`\r\n`) line endings, no UTF-8 BOM.
- **Actual story span:** Lines `27`–`253` (`*** START OF THE PROJECT GUTENBERG EBOOK THE TALE OF PETER RABBIT ***` through `*** END OF THE PROJECT GUTENBERG EBOOK THE TALE OF PETER RABBIT ***`). Lines `1`–`26` and `254`–`603` are Gutenberg header/license boilerplate.
- **Character encoding:** Inside the story body (lines `28`–`252`), the text is **100% ASCII**; all non-ASCII characters (`—`, `‘`, `’`, `“`, `”`, `•`, `™`) appeared only in the Gutenberg header/footer. (Other Gutenberg books will still need Unicode normalization in Phase 2.)
- **Front matter inside START marker (lines `31`–`62`):**
  - `[Illustration]` placeholders (27 occurrences total throughout the story).
  - All-caps title block (`THE TALE OF / PETER RABBIT / BY / BEATRIX POTTER`).
  - Publisher/printing block (`FREDERICK WARNE`, `First published 1902`, `Frederick Warne & Co., 1902`, `Printed and bound in Great Britain by William Clowes Limited, Beccles and London`). This should be stripped rather than practiced in CW.
  - Back matter ends with `THE END` (line `248`).
- **Typography & punctuation edge cases observed in the story:**
  - **Double-hyphen em-dashes (`--`)** without surrounding spaces: `were--`, `sneezed--'Kertyschoo!'`, `lippity--lippity--not`, `hoe--scr-r-ritch`. Need to decide whether to convert `--` to `, ` / ` - ` / space so TTS and CW handle it cleanly.
  - **Indented continuation across a blank line:** `...their names were--` (line `66`) is followed by a blank line and then indented `Flopsy, / Mopsy, / Cotton-tail, / and Peter.` (lines `68`–`71`). Naive blank-line paragraph joining would split that sentence in two.
  - **Trailing colon before blank line:** Line `96` ends with `blackberries:` followed by a blank line and `But Peter...`.
  - **British single quotes (`'`) for dialogue:** `'Now my dears,'`, `'Stop thief!'`, `'Kertyschoo!'`, `'One table-spoonful to be taken at bed-time.'` — shares the same ASCII character as apostrophes (`don't`, `McGregor's`, `baker's`).
  - **Abbreviations:** `Mr. McGregor`, `Mr. McGregor's`, `Mrs. Rabbit`, `Mrs. McGregor.` (including `Mrs. McGregor.` at sentence end).
  - **Long sentences for head-copy:** Several sentences are 130–200+ characters (e.g., lines `131`–`134`, `184`–`187`, `191`–`195`) and use `;` or `,` between clauses. Good test case for sentence-level vs clause-level splitting.

### Observations from Prototype Formatting (Steps 2–4)
- **Output stats:**
  - `output/the_tale_of_peter_rabbit_pg14838.txt`: **123 non-empty lines** (**159 lines total** with single blank lines separating 35 paragraph blocks + title/ending), **5,244 bytes** (UTF-8, `\n` endings, max line length **73 chars**).
  - Decided not to emit a separate `_front_matter.txt` since the PG boilerplate is identical across books and `_pg<id>` in the filename already records the source document ID.
- **Rules that proved essential during inspection:**
  - **Trailing `--` across blank lines:** Stripping `--` and joining into the next block seamlessly turned `...their names were--\n\nFlopsy, ...` into `and their names were Flopsy, Mopsy, Cottontail, and Peter.` without an awkward comma after `were`.
  - **Repeated-word double-hyphens:** `lippity--lippity` was converted to `lippity-lippity` before general `--` → `, ` replacement so the clause splitter didn't split between the two `lippity`s.
  - **Semicolon punctuation:** Semicolons are converted to commas before line segmentation.
  - **Exclamation punctuation:** Exclamation marks are converted to periods before line segmentation because Ditto CW does not handle them reliably.
  - **Double quotes:** Double quotation marks are removed before line segmentation because Ditto CW does not handle them reliably.
  - **Ellipses:** Ellipsis runs are collapsed to one period, and duplicate commas are removed.
  - **Hard-wrap hyphens:** A trailing `-` followed by a lowercase continuation is joined without whitespace, while intentional real hyphenated compounds remain unchanged.
  - **Name consistency:** `Cotton-tail` and `Cottontail` are normalized to `Cottontail` for the character's name.
  - **Python `re` look-behind constraint:** `re.split` requires fixed-width look-behinds, so sentence splitting used `(?<=[.!?]['\"])\s+|(?<=[.!?])\s+`.
  - **Short, list-safe clause splitting (`max_len=60`, `min_chunk=16`):** Prioritizing `;` / `:` first, then `, ` before coordinating conjunctions, then other commas (while protecting `A, B, and C` name lists like `Flopsy, Mopsy, and Cottontail`), plus a fallback above 65 chars for natural clause starters (`as if`, `so that`, `if`, `till`, `upon`, `planting`, `and` while keeping short pairs like `hands and knees` and `bread and milk` intact).
- **Items to evaluate during device testing:**
  - Four single-clause lines remain between 66 and 73 chars (max 73 chars: `Mister McGregor was quite sure that Peter was somewhere in the tool-shed,`). Check if this feels comfortable for head-copying.
  - Check how Ditto CW sends/speaks `scr-r-ritch`, `lippity-lippity`, `'Kertyschoo!'`, single quotes `'...'`, and `Missus`.

### Observations from Ditto CW Device Testing
- *TODO: Confirm Ditto CW skips blank lines between paragraphs cleanly without pausing or speaking an empty prompt.*
- *TODO: How does Ditto CW handle punctuation (`.`, `,`, `?`, `'`, `"`, `-`, `;`, `:`) in CW audio?*
- *TODO: Does Ditto CW strip or choke on any characters (e.g. quotes, parentheses, accented letters)?*
- *TODO: What line length / word count feels best for head-copy playback without losing the thread of the story?*
- *TODO: How does Android TTS read lines with minimal vs full punctuation?*

---

## 4. Phase 2: Designing the Reusable Python Script

Once the single-book pipeline and Ditto CW formatting rules are validated, generalize into a Python CLI tool (e.g., `gutenberg_to_ditto.py`).

### Proposed CLI & Options
```bash
# Fetch by Project Gutenberg eBook ID and format (writes output/<title_slug>_pg<id>.txt)
python3 gutenberg_to_ditto.py 14838

# Re-format a locally cached raw file without re-downloading
python3 gutenberg_to_ditto.py --input raw/pg14838.txt -o output/the_tale_of_peter_rabbit_pg14838.txt

# Format every .txt file in raw/ and write results to output/
python3 gutenberg_to_ditto.py --all

# Configurable formatting flags (informed by Phase 1 testing)
python3 gutenberg_to_ditto.py 14838 --max-chars 60 --strip-quotes
# Opt in to spelling out supported abbreviations:
python3 gutenberg_to_ditto.py 14838 --expand-abbreviations
```

### Proposed Module / Function Breakdown
1. **`fetch_book(book_id, cache_dir)`**
   - Checks local cache (`raw/pg{id}.txt`) before making network requests.
   - Uses a polite `User-Agent` header when downloading from Gutenberg mirrors.
   - Normalizes encoding (`utf-8-sig` to strip BOM) and line endings (`\r\n` → `\n`).
2. **`strip_boilerplate(text)`**
   - Locates `*** START OF THE PROJECT GUTENBERG EBOOK` and `*** END OF THE PROJECT GUTENBERG EBOOK` markers.
   - Accepts the `THIS PROJECT GUTENBERG EBOOK` marker variant and removes title-page, author, publisher, imprint, copyright, and Gutenberg HTML-notice blocks, including when those blocks follow an epigraph.
   - Optionally extracts title/author metadata from the header before stripping.
3. **`clean_gutenberg_markup(text)`**
   - Removes `[Illustration...]` blocks (including multi-line bracketed captions).
   - Strips `_italics_` underscores and other plain-text emphasis markers.
   - Handles chapter headings (e.g., `CHAPTER I.` — keep on their own line or drop).
4. **`normalize_characters(text, punctuation_mode=...)`**
   - Maps smart quotes, dashes, ellipses, and diacritics (`unicodedata.normalize('NFKD', ...)`).
   - Configurable punctuation policy (e.g., `full`, `minimal` keeping only `. , ? ! '`, or `alnum`).
5. **`segment_lines(text, max_chars=None)`**
   - Unwraps paragraph line breaks while preserving paragraph boundaries.
   - Abbreviation-safe sentence splitter; preserved abbreviations are written without periods.
   - Optional clause-level splitting for sentences longer than `max_chars` (splitting near `,` / `;` / `:` / ` - `).
6. **`write_ditto_file(lines, output_path)`**
   - Writes clean UTF-8 lines with `\n` endings (with optional blank-line paragraph separators) and verifies no unexpected non-ASCII characters remain.

### Proposed Repository Layout
```text
ditto-cw-txt/
├── .gitignore        # Ignores raw/
├── README.md
├── PLAN.md
├── raw/              # Cached raw Gutenberg downloads (gitignored)
├── output/           # Formatted <title_slug>_pg<id>.txt files
├── gutenberg_to_ditto.py
└── tests/            # Unit tests for cleaning, splitting, and edge cases
```
