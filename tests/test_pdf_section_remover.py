import os
import tempfile
import sys
import fitz

# Ensure project root (ai-dev-tasks) is on sys.path so tests can import module
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pdf_section_remover import is_text_based_pdf, main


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
