"""PDF export. Windows drives MS Word over COM; other platforms use docx2pdf."""

import atexit
import sys
from pathlib import Path


def count_pdf_pages(path: Path) -> int:
    from pypdf import PdfReader

    return len(PdfReader(str(path)).pages)


_word = None  # one private Word for the whole run: starting it takes longer than several exports


def _close_word() -> None:
    global _word
    word, _word = _word, None
    if word is not None:
        try:
            word.Quit()
        except Exception:  # Word often drops the link while quitting; the PDF already exists
            pass


def _convert_with_word(docx_path: Path, pdf_path: Path) -> None:
    """Export through Word's COM API directly. docx2pdf does the same, but it
    reuses any Word window you have open, prints progress bars, and treats
    Word dropping the COM link on Quit() (common, and harmless once the PDF
    exists) as a failure. A private DispatchEx instance avoids all three."""
    global _word
    import pythoncom
    import win32com.client

    if _word is None:
        pythoncom.CoInitialize()
        _word = win32com.client.DispatchEx("Word.Application")
        atexit.register(_close_word)
        _word.Visible = False
        _word.DisplayAlerts = 0
    try:
        doc = _word.Documents.Open(str(docx_path.resolve()), ReadOnly=True, AddToRecentFiles=False)
        try:
            doc.ExportAsFixedFormat(str(pdf_path.resolve()), 17)  # 17 = wdExportFormatPDF
        finally:
            doc.Close(False)
    except Exception:
        _close_word()  # the next export starts with a fresh one
        raise


def convert_to_pdf(docx_path: Path, pdf_path: Path) -> None:
    if pdf_path.exists():
        pdf_path.unlink()
    if sys.platform == "win32":
        _convert_with_word(docx_path, pdf_path)
    else:
        from docx2pdf import convert

        convert(str(docx_path), str(pdf_path))
    if not pdf_path.exists():
        raise RuntimeError("Word finished without producing a PDF")


def last_page_lines(pdf_path: Path) -> int:
    """How many lines of text the last page holds."""
    from pypdf import PdfReader

    return sum(1 for line in (PdfReader(pdf_path).pages[-1].extract_text() or "").splitlines() if line.strip())
