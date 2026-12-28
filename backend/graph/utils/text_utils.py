import io
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from config import Config

import logging
import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

_OCR_ENGINE = None
_OCR_INIT_FAILED = False


def _get_rapidocr_engine():
    global _OCR_ENGINE, _OCR_INIT_FAILED
    if _OCR_ENGINE is not None:
        return _OCR_ENGINE
    if _OCR_INIT_FAILED:
        return None
    try:
        from rapidocr_onnxruntime import RapidOCR  # type: ignore

        _OCR_ENGINE = RapidOCR()
        return _OCR_ENGINE
    except Exception:
        _OCR_INIT_FAILED = True
        return None


def extract_text_from_bytes(filename: str, data: bytes) -> str:
    """Extract plain text from PDF, DOCX, or TXT/MD resume bytes."""
    ext = Path(filename or "").suffix.lower()

    if ext == ".pdf":
        text = _extract_pdf(data)
        return normalize_whitespace(text)

    if ext == ".docx":
        text = _extract_docx(data)
        return normalize_whitespace(text)

    if ext in {".txt", ".md", ""}:
        return normalize_whitespace(data.decode("utf-8", errors="ignore"))

    return normalize_whitespace(data.decode("utf-8", errors="ignore"))


def _extract_pdf(data: bytes) -> str:
    doc = None
    try:
        import fitz  # PyMuPDF

        parts: list[str] = []
        doc = fitz.open(stream=data, filetype="pdf")
        for page in doc:
            parts.append(page.get_text("text") or "")
        joined = "\n".join(parts).strip()
        if joined:
            return joined
    except Exception:
        doc = None

    try:
        import pdfplumber

        parts = []
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for page in pdf.pages:
                parts.append(page.extract_text() or "")
        joined = "\n".join(parts).strip()
        if joined:
            return joined
    except Exception:
        pass

    # Fallback for image-based / scanned PDFs
    ocr_text = _extract_pdf_with_rapidocr(data, existing_doc=doc)
    if doc is not None:
        try:
            doc.close()
        except Exception:
            pass
    return ocr_text


def _extract_pdf_with_rapidocr(data: bytes, existing_doc=None) -> str:
    engine = _get_rapidocr_engine()
    if engine is None:
        return ""

    doc = existing_doc
    owns_doc = False
    try:
        import fitz  # PyMuPDF

        if doc is None:
            doc = fitz.open(stream=data, filetype="pdf")
            owns_doc = True

        matrix = fitz.Matrix(2.0, 2.0)
        page_texts: list[str] = []

        for page in doc:
            pix = page.get_pixmap(matrix=matrix, alpha=False)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            result, _ = engine(np.array(img))
            if not result:
                continue
            lines = [
                str(item[1]).strip()
                for item in result
                if isinstance(item, (list, tuple)) and len(item) >= 2 and str(item[1]).strip()
            ]
            if lines:
                page_texts.append("\n".join(lines))

        return "\n".join(page_texts).strip()
    except Exception as exc:
        logger.warning("RapidOCR PDF extraction failed: %s", exc)
        return ""
    finally:
        if owns_doc and doc is not None:
            try:
                doc.close()
            except Exception:
                pass



def _extract_docx(data: bytes) -> str:
    try:
        import docx  # type: ignore

        document = docx.Document(io.BytesIO(data))
        lines = [p.text for p in document.paragraphs if p.text]
        for table in document.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    lines.append(row_text)
        return "\n".join(lines).strip()
    except Exception:
        pass

    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        paragraphs: list[str] = []
        for p in root.iter():
            if p.tag.endswith("}p"):
                texts = [t.text for t in p.iter() if t.tag.endswith("}t") and t.text]
                if texts:
                    paragraphs.append("".join(texts))
        return "\n".join(paragraphs).strip()
    except Exception:
        return ""


def normalize_whitespace(text: str) -> str:
    if not text:
        return ""
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.replace("\r\n", "\n").splitlines()]
    cleaned = "\n".join(line for line in lines if line)
    return cleaned.strip()


def chunk_text(
    text: str,
    chunk_words: int | None = None,
    overlap_words: int | None = None,
) -> list[str]:
    """Split text deterministically into overlapping word chunks within embedding token budget."""
    max_words = chunk_words or Config.EMBEDDING_CHUNK_WORDS
    overlap = overlap_words if overlap_words is not None else Config.EMBEDDING_CHUNK_OVERLAP
    words = (text or "").split()
    if not words:
        return [""]
    if len(words) <= max_words:
        return [" ".join(words)]

    chunks: list[str] = []
    step = max(1, max_words - overlap)
    start = 0
    while start < len(words):
        chunk = " ".join(words[start : start + max_words])
        chunks.append(chunk)
        if start + max_words >= len(words):
            break
        start += step
    return chunks
