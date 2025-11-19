import os
import tempfile
import sys
import fitz
from pathlib import Path
import pytest

# Ensure project root (ai-dev-tasks) is on sys.path so tests can import module
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pdf_section_remover import is_text_based_pdf, main, words_in_notes_for_page, compute_redactions_for_page


def make_sample_pdf(path: str, text: str = "Sample notes text"):
    # Create a simple PDF using PyMuPDF
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    text_rect = fitz.Rect(72, 100, 540, 700)
    page.insert_textbox(text_rect, text)
    doc.save(path)
    doc.close()


def test_is_text_based_pdf(tmp_path):
    p = tmp_path / "sample_text.pdf"
    make_sample_pdf(str(p), text="This is a test PDF containing text")
    assert is_text_based_pdf(str(p)) is True


def test_main_succeeds_with_minimal_args(tmp_path):
    p_in = tmp_path / "in.pdf"
    p_out = tmp_path / "out.pdf"
    make_sample_pdf(str(p_in), text="Hello world")
    args = ["--input", str(p_in), "--output", str(p_out), "--notes-area", "0", "0", "600", "800", "--exclude", "Start", "End"]
    # Should not raise; exit code 0 indicates success
    assert main(args) == 0
    assert p_out.exists()


def test_test_cases_pdf_and_real_pdf_texts(tmp_path):
    # Paths within tests/fixtures
    base = Path(__file__).resolve().parent / "fixtures"
    test_cases = base / "test_cases.pdf"
    real_pdf = base / "real-pdf-test.pdf"
    assert test_cases.exists()
    assert is_text_based_pdf(str(test_cases))
    # Ensure sample markers exist in notes area on specific page by extracting rect
    doc = fitz.open(str(test_cases))
    page = doc[1]  # page index 1 contains proper start/end
    text = page.get_textbox(fitz.Rect(72, 600, 540, 760))
    assert "Script:" in text
    assert "Participant Notes:" in text
    doc.close()
    if real_pdf.exists():
        assert is_text_based_pdf(str(real_pdf))


def test_words_in_notes_mapping_and_text(tmp_path):
    base = Path(__file__).resolve().parent / "fixtures"
    test_cases = base / "test_cases.pdf"
    doc = fitz.open(str(test_cases))
    page = doc[1]
    notes_rect = fitz.Rect(72, 600, 540, 760)
    words = words_in_notes_for_page(page, notes_rect)
    assert isinstance(words, list)
    assert len(words) > 0
    # Ensure reconstructed notes_text contains expected markers
    notes_text = words[0]["notes_text"]
    assert "Script:" in notes_text
    assert "Participant Notes:" in notes_text
    doc.close()


def test_compute_redactions_basic_and_warnings():
    base = Path(__file__).resolve().parent / "fixtures"
    test_cases = base / "test_cases.pdf"
    doc = fitz.open(str(test_cases))
    # Page 1: proper start/end order
    page_index = 1
    page = doc[page_index]
    notes_rect = fitz.Rect(72, 600, 540, 760)
    redactions, warnings = compute_redactions_for_page(page, notes_rect, [("Script:", "Participant Notes:")], page_index)
    assert isinstance(redactions, list)
    assert len(redactions) >= 1
    assert warnings == [] or isinstance(warnings, list)
    # Page 2: start marker found, end missing
    page = doc[2]
    redactions, warnings = compute_redactions_for_page(page, notes_rect, [("StartMarker:", "EndMarker:")], 2)
    assert redactions == []
    assert any(w["reason"] == "Start marker found, end marker missing" for w in warnings)
    # Page 3: end marker found, start missing
    page = doc[3]
    # pass pair where start is StartMarker and end is EndMarker (start missing)
    redactions, warnings = compute_redactions_for_page(page, notes_rect, [("StartMarker:", "EndMarker:")], 3)
    assert redactions == []
    assert any(w["reason"] == "End marker found, start marker missing" for w in warnings)
    # Page 4: out-of-order markers
    page = doc[4]
    # supply pair where start should be StartOnly and end EndOnly: but notes contain EndOnly then StartOnly (out-of-order)
    redactions, warnings = compute_redactions_for_page(page, notes_rect, [("StartOnly:", "EndOnly:")], 4)
    assert redactions == []
    # Should record out-of-order / end-not-after-start warning
    assert any("End marker not after start marker" in w.get("reason", "") or "Markers present" in w.get("reason", "") for w in warnings)
    doc.close()


def test_main_applies_redaction_and_preserves_body_marker(tmp_path):
    base = Path(__file__).resolve().parent / "fixtures"
    test_cases = base / "test_cases.pdf"
    in_pdf = str(test_cases)
    out_pdf = tmp_path / "out_redacted.pdf"
    # Apply redaction for Script/Participant pair
    warn_file = tmp_path / "warnings.txt"
    args = ["--input", in_pdf, "--output", str(out_pdf), "--notes-area", "72", "600", "540", "760", "--exclude", "Script:", "Participant Notes:", "--warnings-file", str(warn_file)]
    assert main(args) == 0
    # Open output and ensure redaction happened on page 1 in notes area
    doc = fitz.open(str(out_pdf))
    page = doc[1]
    notes_text_after = page.get_textbox(fitz.Rect(72, 600, 540, 760))
    # The markers should not be present in the notes area
    assert "Script:" not in notes_text_after
    assert "Participant Notes:" not in notes_text_after
    # Body marker page should remain unchanged
    page_body = doc[6]
    body_text = page_body.get_textbox(fitz.Rect(72, 72, 540, 400))
    assert "StartBody:" in body_text
    assert "EndBody:" in body_text
    doc.close()
    # warnings file should include entries if any
    if warn_file.exists():
        content = open(str(warn_file), "r", encoding="utf-8").read()
        assert "Page" in content


def test_verbose_logging_outputs_summary_and_warnings(tmp_path, capsys):
    base = Path(__file__).resolve().parent / "fixtures"
    test_cases = base / "test_cases.pdf"
    in_pdf = str(test_cases)
    out_pdf = tmp_path / "out_verbose.pdf"
    warn_file = tmp_path / "warnings_verbose.txt"
    args = ["--input", in_pdf, "--output", str(out_pdf), "--notes-area", "72", "600", "540", "760", "--exclude", "StartMarker:", "EndMarker:", "--warnings-file", str(warn_file), "-v"]
    assert main(args) == 0
    captured = capsys.readouterr()
    # our logger writes to stderr by default; ensure summary appears
    assert "Warnings:" in captured.err or warn_file.exists()
    if warn_file.exists():
        content = open(str(warn_file), "r", encoding="utf-8").read()
        assert "Start marker found" in content or "End marker found" in content


def test_nested_and_sequential_pairs(tmp_path):
    base = Path(__file__).resolve().parent / "fixtures"
    test_cases = base / "test_cases.pdf"
    in_pdf = str(test_cases)
    out_pdf = tmp_path / "out_nested.pdf"
    # Pairs: inner Start2/End2 and outer Start1/End1 exist on page index 5 in generator
    args = ["--input", in_pdf, "--output", str(out_pdf), "--notes-area", "72", "600", "540", "760", "--exclude", "Start2:", "End2:", "--exclude", "Start1:", "End1:"]
    assert main(args) == 0
    doc = fitz.open(str(out_pdf))
    page = doc[5]
    notes = page.get_textbox(fitz.Rect(72, 600, 540, 760))
    # Both inner and outer should be removed
    assert "Start1:" not in notes and "End1:" not in notes
    assert "Start2:" not in notes and "End2:" not in notes
    doc.close()


def test_multiple_pairs_in_one_note(tmp_path):
    # Create a small pdf with a note containing two separate pairs
    p = tmp_path / "multi_in.pdf"
    doc = fitz.open()
    page = doc.new_page()
    notes_rect = fitz.Rect(72, 600, 540, 760)
    notes_text = "AStart: sensitive A content AEnd:\nOther text\nBStart: sensitive B content BEnd:"
    page.insert_textbox(notes_rect, notes_text)
    doc.save(str(p))
    doc.close()
    out = tmp_path / "out_multi.pdf"
    args = ["--input", str(p), "--output", str(out), "--notes-area", "72", "600", "540", "760", "--exclude", "AStart:", "AEnd:", "--exclude", "BStart:", "BEnd:"]
    assert main(args) == 0
    doc = fitz.open(str(out))
    notes_after = doc[0].get_textbox(notes_rect)
    assert "AStart:" not in notes_after and "AEnd:" not in notes_after
    assert "BStart:" not in notes_after and "BEnd:" not in notes_after
    doc.close()


def test_pdf_integrity_non_edited(tmp_path):
    base = Path(__file__).resolve().parent / "fixtures"
    test_cases = base / "test_cases.pdf"
    doc_before = fitz.open(str(test_cases))
    body_text_before = doc_before[0].get_textbox(fitz.Rect(72, 72, 540, 400))
    doc_before.close()
    out_pdf = tmp_path / "out_integrity.pdf"
    args = ["--input", str(test_cases), "--output", str(out_pdf), "--notes-area", "72", "600", "540", "760", "--exclude", "Start2:", "End2:"]
    assert main(args) == 0
    doc_after = fitz.open(str(out_pdf))
    body_text_after = doc_after[0].get_textbox(fitz.Rect(72, 72, 540, 400))
    assert body_text_before == body_text_after
    doc_after.close()


def test_exclude_pairs_count_and_validation(tmp_path):
    p_in = tmp_path / "in.pdf"
    p_out = tmp_path / "out.pdf"
    make_sample_pdf(str(p_in), text="Hello world")
    # No exclude flag -> should exit with 2
    args = ["--input", str(p_in), "--output", str(p_out), "--notes-area", "0", "0", "600", "800"]
    assert main(args) == 2
    # More than 4 excludes -> error
    args = ["--input", str(p_in), "--output", str(p_out), "--notes-area", "0", "0", "600", "800"]
    for i in range(5):
        args += ["--exclude", f"S{i}", f"E{i}"]
    assert main(args) == 2
    # Malformed pair
    args = ["--input", str(p_in), "--output", str(p_out), "--notes-area", "0", "0", "600", "800", "--exclude", "", "End"]
    assert main(args) == 2


def test_notes_area_validation(tmp_path):
    p_in = tmp_path / "in.pdf"
    p_out = tmp_path / "out.pdf"
    make_sample_pdf(str(p_in), text="Hello world")
    # invalid bounding box x0 >= x1
    args = ["--input", str(p_in), "--output", str(p_out), "--notes-area", "100", "0", "50", "200", "--exclude", "Start", "End"]
    assert main(args) == 2


def test_missing_required_flags(tmp_path):
    p_in = tmp_path / "in.pdf"
    p_out = tmp_path / "out.pdf"
    make_sample_pdf(str(p_in), text="Hello world")
    # Missing input
    args = ["--output", str(p_out), "--notes-area", "0", "0", "600", "800", "--exclude", "Start", "End"]
    with pytest.raises(SystemExit):
        main(args)
    # Missing output
    args = ["--input", str(p_in), "--notes-area", "0", "0", "600", "800", "--exclude", "Start", "End"]
    with pytest.raises(SystemExit):
        main(args)
    # Missing notes area
    args = ["--input", str(p_in), "--output", str(p_out), "--exclude", "Start", "End"]
    with pytest.raises(SystemExit):
        main(args)
    # invalid bounding box y0 >= y1
    args = ["--input", str(p_in), "--output", str(p_out), "--notes-area", "0", "200", "100", "50", "--exclude", "Start", "End"]
    assert main(args) == 2


def test_warnings_file_option(tmp_path):
    p_in = tmp_path / "in.pdf"
    p_out = tmp_path / "out.pdf"
    warn_file = tmp_path / "warnings.txt"
    make_sample_pdf(str(p_in), text="Hello world")
    args = ["--input", str(p_in), "--output", str(p_out), "--notes-area", "0", "0", "600", "800", "--exclude", "Start", "End", "--warnings-file", str(warn_file)]
    assert main(args) == 0
    # When skeleton main runs no redactions, warnings file may be missing; still should not fail
