import os
import subprocess
import pytest
from pypdf import PdfReader

@pytest.mark.e2e
def test_prompt12b_task3_browser_caption_and_pdf_layout():
    """
    Task 3 E2E Test:
    1. Real browser test:
       - Candidate answers warm-up, wait for Q1 -> candidate line cleared.
       - Candidate answers Q1, wait for cross-question -> candidate line cleared.
       - Candidate answers cross-question, wait for Q2 -> candidate line cleared.
    2. Real PDF Generation & Readback:
       - Complete PDF generated via Playwright.
       - Verified via pypdf:
         - Notice text 'Notice: AI practice interview score' is complete.
         - Every page in the PDF has non-empty text (no blank page produced).
    """
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    script_path = os.path.join(project_root, "frontend", "scripts", "test_prompt12b_task3_browser.cjs")
    pdf_path = os.path.join(project_root, "reports", "test_prompt12b_report.pdf")

    if os.path.exists(pdf_path):
        os.remove(pdf_path)

    # Run browser test
    cmd = ["node", script_path]
    print(f"Executing: {' '.join(cmd)}")
    proc = subprocess.run(
        cmd,
        cwd=os.path.join(project_root, "frontend"),
        capture_output=True,
        text=True,
        timeout=180
    )
    print("STDOUT:\n", proc.stdout)
    if proc.stderr:
        print("STDERR:\n", proc.stderr)

    assert proc.returncode == 0, f"Browser script failed with code {proc.returncode}"

    # Verify generated PDF
    assert os.path.exists(pdf_path), f"Expected PDF at {pdf_path} was not created"
    assert os.path.getsize(pdf_path) > 5000, f"PDF file size {os.path.getsize(pdf_path)} is too small"

    reader = PdfReader(pdf_path)
    num_pages = len(reader.pages)
    print(f"Generated PDF has {num_pages} pages.")
    assert num_pages >= 1

    extracted_pages = []
    full_text = ""
    for idx, page in enumerate(reader.pages):
        page_text = (page.extract_text() or "").strip()
        print(f"--- Page {idx + 1} character count: {len(page_text)} ---")
        assert len(page_text) > 0, f"Page {idx + 1} of {num_pages} is completely blank!"
        extracted_pages.append(page_text)
        full_text += page_text + "\n"

    # Verify complete Notice text is present in the printed PDF
    norm_text = " ".join(full_text.split())
    assert "Notice:" in norm_text
    assert "AI practice interview score" in norm_text
    assert "Scoring evaluates substantive content, reasoning, and domain competence only" in norm_text
    assert "Accent, non-standard grammar, Hinglish, and demographic attributes are never judged or penalized" in norm_text
