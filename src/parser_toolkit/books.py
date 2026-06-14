from __future__ import annotations

import hashlib
import json
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Sequence

SUPPORTED_BOOK_EXTENSIONS = {".pdf", ".epub", ".docx", ".txt", ".fb2"}


def iter_book_files(folder: str | Path) -> list[Path]:
    """Return supported book files in deterministic order from a folder or one file."""
    root = Path(folder)
    if not root.exists():
        raise FileNotFoundError(f"Folder not found: {root}")
    if root.is_file():
        if root.suffix.lower() not in SUPPORTED_BOOK_EXTENSIONS:
            raise ValueError(f"Unsupported book extension: {root.suffix}")
        return [root]
    if not root.is_dir():
        raise NotADirectoryError(f"Expected folder or file: {root}")
    return sorted(
        path for path in root.rglob("*")
        if path.is_file() and path.suffix.lower() in SUPPORTED_BOOK_EXTENSIONS
    )


def chunk_text(text: str, max_words: int = 800, overlap_words: int = 80) -> list[str]:
    if max_words <= 0:
        raise ValueError("max_words must be positive")
    if overlap_words < 0:
        raise ValueError("overlap_words must be non-negative")
    if overlap_words >= max_words:
        raise ValueError("overlap_words must be smaller than max_words")

    words = text.split()
    if not words:
        return []

    chunks: list[str] = []
    step = max_words - overlap_words
    for start in range(0, len(words), step):
        chunk_words = words[start:start + max_words]
        if not chunk_words:
            break
        chunks.append(" ".join(chunk_words))
        if start + max_words >= len(words):
            break
    return chunks


def make_rag_record(source_path: str | Path, title: str, chunk_index: int, text: str) -> dict:
    path = Path(source_path)
    digest = hashlib.sha1(f"{path.resolve()}:{chunk_index}:{text[:200]}".encode("utf-8", errors="ignore")).hexdigest()[:12]
    return {
        "id": f"{path.name}:{chunk_index}:{digest}",
        "source_type": "book",
        "source_path": str(path),
        "title": title,
        "chunk_index": chunk_index,
        "text": text,
        "extracted_at": datetime.now(timezone.utc).isoformat(),
    }


def extract_pdf_text(path: str | Path) -> str:
    """Extract text from a PDF with PyMuPDF. Import is lazy to keep tests/token cost zero."""
    try:
        import fitz  # PyMuPDF
    except ImportError as exc:
        raise RuntimeError("PyMuPDF is required: python -m pip install pymupdf") from exc

    parts: list[str] = []
    with fitz.open(str(path)) as doc:
        for page in doc:
            parts.append(page.get_text("text"))
    return "\n".join(parts).strip()


def extract_txt_text(path: str | Path) -> str:
    raw = Path(path).read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "cp1251", "latin-1"):
        try:
            return raw.decode(encoding).replace("\r\n", "\n").replace("\r", "\n").strip()
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="ignore").replace("\r\n", "\n").replace("\r", "\n").strip()


def _normalize_text(text: str) -> str:
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_fb2_text(path: str | Path) -> str:
    root = ET.fromstring(Path(path).read_text(encoding="utf-8", errors="ignore"))
    parts: list[str] = []
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag in {"p", "subtitle", "text-author"} and elem.text:
            parts.append(elem.text.strip())
    return _normalize_text("\n".join(part for part in parts if part))


def extract_docx_text(path: str | Path) -> str:
    try:
        from docx import Document
    except ImportError as exc:
        raise RuntimeError("python-docx is required: python -m pip install python-docx") from exc

    document = Document(str(path))
    parts = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return _normalize_text("\n".join(parts))


def extract_epub_text(path: str | Path) -> str:
    try:
        from bs4 import BeautifulSoup
        from ebooklib import ITEM_DOCUMENT, epub
    except ImportError as exc:
        raise RuntimeError("EPUB support requires: python -m pip install ebooklib beautifulsoup4") from exc

    book = epub.read_epub(str(path))
    parts: list[str] = []
    for item in book.get_items_of_type(ITEM_DOCUMENT):
        soup = BeautifulSoup(item.get_content(), "html.parser")
        text = soup.get_text("\n", strip=True)
        if text:
            parts.append(text)
    return _normalize_text("\n\n".join(parts))


def extract_book_text(path: str | Path) -> str:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return extract_pdf_text(path)
    if suffix == ".epub":
        return extract_epub_text(path)
    if suffix == ".docx":
        return extract_docx_text(path)
    if suffix == ".txt":
        return extract_txt_text(path)
    if suffix == ".fb2":
        return extract_fb2_text(path)
    raise ValueError(f"Unsupported book extension: {path.suffix}")


def records_from_books_folder(
    input_dir: str | Path,
    *,
    max_words: int = 800,
    overlap_words: int = 80,
) -> list[dict]:
    records: list[dict] = []
    for book_path in iter_book_files(input_dir):
        text = extract_book_text(book_path)
        title = book_path.stem
        for index, chunk in enumerate(chunk_text(text, max_words=max_words, overlap_words=overlap_words)):
            records.append(make_rag_record(book_path, title, index, chunk))
    return records


def write_readable_rag_outputs(records: Sequence[dict], output_dir: str | Path) -> dict[str, Path]:
    """Write JSONL plus human-readable Markdown and a small manifest."""
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    jsonl = output / "rag_chunks.jsonl"
    markdown = output / "rag_readable.md"
    manifest_path = output / "manifest.json"

    with jsonl.open("w", encoding="utf-8") as fh:
        for record in records:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    grouped: dict[str, list[dict]] = defaultdict(list)
    for record in records:
        grouped[record["source_path"]].append(record)

    md_parts = ["# RAG-выход", "", f"Документов: {len(grouped)}", f"Чанков: {len(records)}", ""]
    for source_path, group in grouped.items():
        title = group[0].get("title") or Path(source_path).stem
        md_parts.extend([f"## {title}", "", f"Источник: `{source_path}`", ""])
        for record in group:
            md_parts.extend([f"### Chunk {record['chunk_index']}", "", record.get("text", ""), ""])

    markdown.write_text("\n".join(md_parts), encoding="utf-8")

    manifest = {
        "documents": len(grouped),
        "chunks": len(records),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "files": {
            "jsonl": str(jsonl),
            "markdown": str(markdown),
        },
        "sources": sorted(grouped.keys()),
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"jsonl": jsonl, "markdown": markdown, "manifest": manifest_path}


def books_folder_to_jsonl(
    input_dir: str | Path,
    output_jsonl: str | Path,
    *,
    max_words: int = 800,
    overlap_words: int = 80,
) -> int:
    """Extract local books into JSONL chunks for RAG without using LLM tokens."""
    records = records_from_books_folder(input_dir, max_words=max_words, overlap_words=overlap_words)
    output = Path(output_jsonl)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as fh:
        for record in records:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    return len(records)


def default_desktop_path() -> Path:
    """Default user drop-zone for books.

    The user explicitly uses H:/Рабочий Стол as the desktop-like folder.
    """
    return Path("H:/Рабочий Стол")


def default_rag_output_dir() -> Path:
    return default_desktop_path() / "RAG_OUTPUT"


def desktop_books_to_rag(
    *,
    desktop_dir: str | Path | None = None,
    output_dir: str | Path | None = None,
    max_words: int = 800,
    overlap_words: int = 80,
) -> dict[str, Path]:
    input_dir = Path(desktop_dir) if desktop_dir else default_desktop_path()
    out_dir = Path(output_dir) if output_dir else default_rag_output_dir()
    records = records_from_books_folder(input_dir, max_words=max_words, overlap_words=overlap_words)
    return write_readable_rag_outputs(records, out_dir)
