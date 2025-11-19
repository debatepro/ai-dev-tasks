"""Generate test_cases.pdf with various notes scenarios for unit testing.

Creates a PDF with multiple pages, each page containing a 'notes area' bitmap with
different marker configurations to exercise the redaction logic.
"""
from __future__ import annotations

import fitz
from pathlib import Path


NOTES_RECT = fitz.Rect(72, 600, 540, 760)  # area near page bottom for notes


def create_page_with_notes(doc: fitz.Document, text: str):
    page = doc.new_page()
    # Add some slide content in body (to test non-notes text)
    page.insert_text((72, 72), "Slide title\nSlide content here")
    # Insert notes text inside the NOTES_RECT
    page.insert_textbox(NOTES_RECT, text, fontsize=10)


def make_test_cases_pdf(target: Path):
    doc = fitz.open()

    # 1: No notes (empty)
    create_page_with_notes(doc, "")

    # 2: Proper start/end ordered markers
    create_page_with_notes(doc, "Script: This is secret content\nParticipant Notes: End")

    # 3: Start marker found, end missing
    create_page_with_notes(doc, "StartMarker: Here is content but no end marker")

    # 4: End marker found, start missing
    create_page_with_notes(doc, "EndMarker: Here but missing the start marker")

    # 5: Out-of-order markers (end before start)
    create_page_with_notes(doc, "EndOnly: unexpected\nStartOnly: appears after end")

    # 6: Nested markers
    create_page_with_notes(doc, "Start1: outer start\nStart2: inner start\nEnd2: inner end\nEnd1: outer end")

    # 7: Marker in body (outside notes) — should not be removed
    p = doc.new_page()
    p.insert_text((72, 72), "StartBody: This marker is in the slide body and should be ignored\nEndBody: End")
    # add an otherwise empty notes rect
    p.insert_textbox(NOTES_RECT, "Notes area with nothing to remove")

    # 8: Multiline content between markers
    create_page_with_notes(doc, "Script: First line\nSecond line\nThird line\nParticipant Notes: End")

    # Save file
    target.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(target))
    doc.close()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, help="Output path for test_cases.pdf")
    args = parser.parse_args()
    make_test_cases_pdf(Path(args.out))
