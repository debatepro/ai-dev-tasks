"""
pdf_section_remover.py

Minimal skeleton for the PDF Slide Section Remover tool.
Implements CLI parsing and a text-based validation check using PyMuPDF.
"""
from __future__ import annotations

import argparse
import sys
from typing import List, Tuple
import logging

try:
    import fitz  # PyMuPDF
except Exception:
    fitz = None

# Module logger
logger = logging.getLogger("pdf_section_remover")
handler = logging.StreamHandler()
formatter = logging.Formatter("%(levelname)s:%(name)s:%(message)s")
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.propagate = False


def parse_args(argv: List[str] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="PDF Slide Section Remover: redact sections in slide notes using marker pairs."
    )
    parser.add_argument("--input", "-i", required=True, help="Input PDF path")
    parser.add_argument("--output", "-o", required=True, help="Output PDF path")
    parser.add_argument(
        "--notes-area",
        required=True,
        nargs=4,
        type=float,
        metavar=("x0", "y0", "x1", "y1"),
        help="Bounding box on each page where notes appear (x0 y0 x1 y1)",
    )
    parser.add_argument(
        "--exclude",
        nargs=2,
        action="append",
        metavar=("START", "END"),
        help="Exclusion pair: start-marker end-marker. Repeat up to 4 times.",
    )
    parser.add_argument("--verbose", "-v", action="count", default=0)
    parser.add_argument(
        "--warnings-file",
        help="Optional path to write a warnings summary (plain text)",
    )
    args = parser.parse_args(argv)
    return args


def validate_args(args: argparse.Namespace) -> None:
    if args.exclude is None or len(args.exclude) < 1 or len(args.exclude) > 4:
        raise SystemExit("You must provide 1-4 --exclude START END pairs.")
    # Ensure each pair has non-empty marker strings
    for pair in args.exclude:
        if not pair or len(pair) != 2 or not pair[0].strip() or not pair[1].strip():
            raise SystemExit("Each --exclude must have two non-empty markers: START END")
    x0, y0, x1, y1 = args.notes_area
    if not (x0 < x1 and y0 < y1):
        raise SystemExit("Invalid --notes-area coordinates: x0 < x1 and y0 < y1 is required.")


def is_text_based_pdf(path: str) -> bool:
    if fitz is None:
        raise RuntimeError("PyMuPDF (fitz) is required. Install via 'pip install PyMuPDF'.")
    doc = fitz.open(path)
    for page in doc:
        text = page.get_text("text")
        if text and text.strip():
            return True
    return False


def words_in_notes_for_page(page: "fitz.Page", notes_rect: fitz.Rect) -> list[dict]:
    """Return a list of words (with their bboxes) that fall inside the notes_rect.

    Each dict item contains:
        - word: str
        - bbox: fitz.Rect
        - block_no, line_no, word_no
        - char_start, char_end : indices in the reconstructed notes string
    """
    words = page.get_text("words")  # list of (x0, y0, x1, y1, word, block_no, line_no, word_no)
    filtered = []
    for w in words:
        x0, y0, x1, y1, text, blockno, lineno, wordno = w
        bbox = fitz.Rect(x0, y0, x1, y1)
        if bbox.intersects(notes_rect):
            filtered.append({
                "word": text,
                "bbox": bbox,
                "block_no": blockno,
                "line_no": lineno,
                "word_no": wordno,
            })

    # Now build a notes-text string and assign char positions
    notes_text = ""
    char_index = 0
    last_line = None
    for item in filtered:
        if last_line is None:
            # start of first line
            item["char_start"] = char_index
            notes_text += item["word"]
            char_index += len(item["word"])
            item["char_end"] = char_index
            last_line = item["line_no"]
        else:
            if item["line_no"] != last_line:
                # line break
                notes_text += "\n"
                char_index += 1
                last_line = item["line_no"]
                item["char_start"] = char_index
                notes_text += item["word"]
                char_index += len(item["word"])
                item["char_end"] = char_index
            else:
                # same line, add space before word
                notes_text += " "
                char_index += 1
                item["char_start"] = char_index
                notes_text += item["word"]
                char_index += len(item["word"])
                item["char_end"] = char_index

    # attach the reconstructed notes_text to every item for convenience
    for item in filtered:
        item["notes_text"] = notes_text

    return filtered


def _build_notes_mapping(filtered_words: list[dict]) -> tuple[str, list[dict]]:
    """Given a filtered words list, build notes_text and assign char_start and char_end."""
    notes_text = ""
    char_index = 0
    last_line = None
    for item in filtered_words:
        # reset any previous char positions
        item.pop("char_start", None)
        item.pop("char_end", None)
    for item in filtered_words:
        if last_line is None:
            item["char_start"] = char_index
            notes_text += item["word"]
            char_index += len(item["word"])
            item["char_end"] = char_index
            last_line = item["line_no"]
        else:
            if item["line_no"] != last_line:
                notes_text += "\n"
                char_index += 1
                last_line = item["line_no"]
                item["char_start"] = char_index
                notes_text += item["word"]
                char_index += len(item["word"])
                item["char_end"] = char_index
            else:
                notes_text += " "
                char_index += 1
                item["char_start"] = char_index
                notes_text += item["word"]
                char_index += len(item["word"])
                item["char_end"] = char_index
    for item in filtered_words:
        item["notes_text"] = notes_text
    return notes_text, filtered_words


def compute_redactions_for_page(page: "fitz.Page", notes_rect: fitz.Rect, exclude_pairs: list[Tuple[str, str]], page_number: int = 0):
    """Compute redaction rectangles and warnings for a given page and notes area.

    Returns (redaction_rects, warnings)
    - redaction_rects: list[fitz.Rect]
    - warnings: list[dict]: {reason, page, location_char_index, location_type}
    """
    filtered = words_in_notes_for_page(page, notes_rect)
    # we'll maintain removed flags
    for f in filtered:
        f["removed"] = False

    redaction_rects: list[fitz.Rect] = []
    warnings: list[dict] = []

    def rebuild_mapping():
        # build mapping only for non-removed words
        non_removed = [w for w in filtered if not w.get("removed", False)]
        return _build_notes_mapping(non_removed)

    for pair in exclude_pairs:
        start_marker, end_marker = pair
        notes_text, non_removed_words = rebuild_mapping()
        if not notes_text:
            # nothing to do
            # Still check for markers in body? Not in this function.
            if start_marker in notes_text or end_marker in notes_text:
                pass
            continue

        # first instance of start_marker
        start_idx = notes_text.find(start_marker)
        end_idx = notes_text.find(end_marker)
        if start_idx == -1 and end_idx == -1:
            warnings.append({"reason": "Both markers missing", "page": page_number, "location": 0, "location_type": "beginning"})
            continue
        if start_idx != -1 and end_idx == -1:
            warnings.append({"reason": "Start marker found, end marker missing", "page": page_number, "location": start_idx + len(start_marker), "location_type": "after_start"})
            continue
        if start_idx == -1 and end_idx != -1:
            warnings.append({"reason": "End marker found, start marker missing", "page": page_number, "location": 0, "location_type": "beginning"})
            continue
        # both found: ensure end appears after start
        end_idx_after_start = notes_text.find(end_marker, start_idx + len(start_marker))
        if end_idx_after_start == -1:
            warnings.append({"reason": "End marker not after start marker", "page": page_number, "location": end_idx, "location_type": "end_out_of_order"})
            continue
        # now we have a deletion range
        redact_start = start_idx
        redact_end = end_idx_after_start + len(end_marker)
        # collect words overlapping the char range
        overlapping_words = []
        for w in non_removed_words:
            if w["char_start"] < redact_end and w["char_end"] > redact_start:
                overlapping_words.append(w)
        if not overlapping_words:
            # no words found in range — possibly markers exist in lines not mapped
            warnings.append({"reason": "Markers present but no words found in range", "page": page_number, "location": redact_start, "location_type": "position"})
            continue
        # union bbox
        x0 = min(w["bbox"].x0 for w in overlapping_words)
        y0 = min(w["bbox"].y0 for w in overlapping_words)
        x1 = max(w["bbox"].x1 for w in overlapping_words)
        y1 = max(w["bbox"].y1 for w in overlapping_words)
        r = fitz.Rect(x0, y0, x1, y1)
        redaction_rects.append(r)
        # mark words as removed
        for w in overlapping_words:
            # find and mark in filtered
            for ff in filtered:
                if ff is w:
                    ff["removed"] = True
    return redaction_rects, warnings


def _find_word_by_char_index(words: list[dict], char_index: int) -> dict | None:
    for w in words:
        if w.get("char_start") <= char_index <= w.get("char_end"):
            return w
    # if none, return first word after index
    for w in words:
        if w.get("char_start") > char_index:
            return w
    return None


def insert_warning_in_page(page: "fitz.Page", notes_rect: fitz.Rect, warning: dict):
    """Insert visible warning text inline into the page's notes area.

    Warning dict should include: reason, page (int), location (char index), location_type
    """
    # get current words in notes to map location to bbox
    words = words_in_notes_for_page(page, notes_rect)
    notes_text, words = _build_notes_mapping(words)
    w = None
    xpos = notes_rect.x0 + 4
    ypos = notes_rect.y0 + 4
    # location types: beginning, after_start, position, end_out_of_order
    loc_type = warning.get("location_type")
    loc = warning.get("location", 0)
    if loc_type in ("after_start", "position", "end_out_of_order"):
        w = _find_word_by_char_index(words, loc)
        if w:
            # place just after the word; ensure inside notes_rect
            xpos = min(notes_rect.x1 - 4, w["bbox"].x1 + 6)
            ypos = w["bbox"].y0
    elif loc_type == "beginning":
        xpos = notes_rect.x0 + 4
        ypos = notes_rect.y0 + 4
    else:
        xpos = notes_rect.x0 + 4
        ypos = notes_rect.y0 + 4

    text = f"%%%%%%%% WARNING: {warning.get('reason')} %%%%%%%%"
    # draw a small background rect to make it visible
    # compute textbox size approximations
    width = max(100, notes_rect.width - 8)
    height = 16
    r = fitz.Rect(xpos - 2, ypos - 2, xpos + width, ypos + height)
    try:
        page.draw_rect(r, color=(0.8, 0.8, 0.0), fill=(1, 1, 0))
        page.insert_textbox(r, text, fontname="helv", fontsize=10, color=(0, 0, 0))
    except Exception:
        # fallback: write plain text without background
        page.insert_text((xpos, ypos), text)


def main(argv: List[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        validate_args(args)
    except SystemExit as s:
        print(f"Argument error: {s}")
        return 2

    # Validate PDF for being text-based
    try:
        if not is_text_based_pdf(args.input):
            print("Error: Input PDF appears to be image-based or contains no extractable text.")
            return 3
    except Exception as e:
        print(f"Error: failed to open PDF for validation: {e}")
        return 3

    # Configure logging level
    if args.verbose and args.verbose > 0:
        logger.setLevel(logging.INFO)
    else:
        logger.setLevel(logging.WARNING)

    # Main redaction flow
    if args.verbose:
        print(f"Processing '{args.input}' into '{args.output}' with excludes: {args.exclude}")

    try:
        doc = fitz.open(args.input)
    except Exception as e:
        print(f"Error opening input PDF: {e}")
        return 3

    exclude_pairs = args.exclude or []
    notes_area = fitz.Rect(*args.notes_area)
    all_warnings: list[dict] = []
    page_redactions: dict[int, list[fitz.Rect]] = {}
    for i, page in enumerate(doc):
        redaction_rects, warnings = compute_redactions_for_page(page, notes_area, exclude_pairs, i)
        if redaction_rects:
            page_redactions[i] = redaction_rects
        if warnings:
            all_warnings.extend(warnings)
            for w in warnings:
                # Log per-warning info
                logger.info(f"Warning: Page {w.get('page')}: {w.get('reason')} at {w.get('location')} ({w.get('location_type')})")

    # Apply redactions per page (if any)
    for page_idx, rects in page_redactions.items():
        p = doc[page_idx]
        for r in rects:
            p.add_redact_annot(r, fill=(1, 1, 1))
        # apply redactions for this page
        p.apply_redactions()

    # Insert inline warnings after redactions so they are visible
    for w in all_warnings:
        page_idx = w.get("page", 0)
        p = doc[page_idx]
        insert_warning_in_page(p, notes_area, w)

    # Save output
    try:
        doc.save(args.output)
        doc.close()
    except Exception as e:
        print(f"Error saving output PDF: {e}")
        return 4

    # Write warnings if requested
    if args.warnings_file:
        try:
            with open(args.warnings_file, "w", encoding="utf-8") as wf:
                for w in all_warnings:
                    wf.write(f"Page {w.get('page')}: {w.get('reason')} at {w.get('location')} ({w.get('location_type')})\n")
        except Exception as e:
            logger.warning(f"Warning: failed to write warnings file: {e}")

    if args.verbose:
        logger.info(f"Processing complete. Warnings: {len(all_warnings)}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
