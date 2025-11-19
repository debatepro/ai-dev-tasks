# tasks-pdf-slide-section-remover.md

## Relevant Files

- `pdf_section_remover.py`  
  Main script using PyMuPDF (`fitz`) for PDF parsing, exclusion, redaction, and warning insertion.
- `cli.py`  
  Command-line interface for exclusion pair input and PDF file paths.
- `test_pdf_section_remover.py`  
  Unit tests (using `pytest`) to verify exclusion logic and warning behavior.
- `test_cases.pdf`  
  A comprehensive input PDF created specifically for QA and development, covering all edge cases.
  (stored in `tests/fixtures/test_cases.pdf`)
- `sample_output.pdf`  
  Reference output for correctness checks.
- `tests/fixtures/real-pdf-test.pdf`
  A user-provided, real-world PDF for sanity checks and additional validation.

## Notes

- PyMuPDF (`fitz`) is the primary PDF parsing/redaction library.
- All logic (including exclusion and warning insertion) is text-based, using PyMuPDF's span/block access.
- Exclusions: up to 4 marker pairs, each applied sequentially per slide note section.
- Inline warnings are inserted using PyMuPDF drawing APIs for visibility and formatting.
- No support for image-based PDFs: abort if text extraction fails.

## Instructions for Completing Tasks

- Use `git` for branch and commit management.
- Use `pytest` for writing and running unit tests.
- Update this markdown by checking off `[ ]` to `[x]` as each task/sub-task is complete.

---

## Tasks

-### 0.0 Setup and Test Data

- [x] 0.1 Create and checkout a new branch `feature/pdf-slide-section-remover`.
- [x] 0.2 Initialize/prepare repository folder structure for scripts, CLI, and tests.
- [x] 0.3 **Create `test_cases.pdf`**: Generate a comprehensive test PDF that includes:
  - Slides with and without notes.
  - Notes containing text that matches exclusion markers in the main slide body (to test for false positives).
  - All warning conditions: missing start/end markers, out-of-order markers.
  - Nested/overlapping marker pairs.
  - Multiline content between markers.

### 1.0 CLI Development

- [x] 1.1 Design argument parsing for 1-4 exclusion pairs (`--exclude` flags: start/end marker).
- [x] 1.2 Add mandatory flags for input (`--input`), output (`--output`), and the notes bounding box (`--notes-area x0 y0 x1 y1`).
- [x] 1.3 Add optional verbosity or warning-output flag.
- [x] 1.4 Validate user input for exclusion pair count, marker content, and valid `notes-area` coordinates.
- [x] 1.5 Implement help/usage output and error handling for CLI edge cases.

- [ ] 1.2 Add mandatory flags for input (`--input`), output (`--output`), and the notes bounding box (`--notes-area x0 y0 x1 y1`).
- [ ] 1.3 Add optional verbosity or warning-output flag.
- [ ] 1.4 Validate user input for exclusion pair count, marker content, and valid `notes-area` coordinates.
- [ ] 1.5 Implement help/usage output and error handling for CLI edge cases.

### 2.0 PDF Section Removal Logic (PyMuPDF)

- [ ] 2.1 Open input PDF and verify text-based validity (abort if no text is found).
- [ ] 2.2 For each slide, **isolate the notes text** by extracting only the text that falls within the user-provided `--notes-area` bounding box.
- [ ] 2.3 For each defined exclusion pair (processed sequentially):
  - [ ] 2.3.1 Search the isolated notes text for the **first** start marker and the **first** end marker that appears after it.
  - [ ] 2.3.2 If both are present in the correct order, add the entire area from the start of the start marker to the end of the end marker to a list of redactions for that page.
  - [ ] 2.3.3 If the marker pair is incomplete or the order is ambiguous, proceed to the warning logic (Section 3.0).
- [ ] 2.4 After checking all exclusion pairs, apply all collected redactions for the current page.
- [ ] 2.5 Confirm slide layout/images are preserved.

### 3.0 Inline Warning Insertion
 
- [x] 3.1 Implement warning insertion logic according to the **specific placement rules** defined in the PRD's "Exclusion and Warning Logic" section.
- [x] 3.2 Warning format: `%%%%%%%% WARNING: [Reason] %%%%%%%%`.
- [x] 3.3 Ensure warning does not disrupt PDF rendering or other formatting.

### 4.0 Output & Logging

- [ ] 4.1 Save new PDF to the specified output path, preserving all non-edited content.
- [ ] 4.2 Log every instance of warning insertion (page/slide, location, reason).
- [ ] 4.3 At end, print a summary of all warnings and any processing errors.

### 5.0 Automated Unit and Integration Tests

- [ ] 5.1 Use `pytest` for all tests, using the `test_cases.pdf` as the primary input.
- [ ] 5.2 Test correct marker-based exclusion and content removal.
- [ ] 5.3 Test warning logic for all specified ambiguity cases:
  - [ ] 5.3.1 Missing start marker.
  - [ ] 5.3.2 Missing end marker.
  - [ ] 5.3.3 Markers out of order.
  - [ ] 5.3.4 Multiple pairs in one note section.
  - [ ] 5.3.5 Empty/blank sections (should insert warning, not error).
  - [ ] 5.3.6 **Sequential/nested exclusion pairs.**
  - [ ] 5.3.7 **Markers present in slide body but outside the notes-area (should not be redacted).**
- [ ] 5.4 Test PDF integrity: output renders without error, non-edited notes/slides unchanged.
- [ ] 5.5 Check output PDF for in-place, visible warnings as specified in the PRD.

### 6.0 Merge & Release

- [ ] 6.1 Push feature branch to origin repository.
- [ ] 6.2 Open pull request to merge `feature/pdf-slide-section-remover` into `main`.
- [ ] 6.3 Complete code review and resolve any feedback.
- [ ] 6.4 Confirm all tests (including edge and warning cases) pass in CI.
- [ ] 6.5 Merge branch into `main` and close PR.
- [ ] 6.6 Create release/tag if desired; update documentation as needed.

---
