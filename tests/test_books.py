import json
from pathlib import Path

import pytest

from parser_toolkit.books import (
    chunk_text,
    default_desktop_path,
    default_rag_output_dir,
    extract_book_text,
    iter_book_files,
    make_rag_record,
    write_readable_rag_outputs,
)


def test_iter_book_files_accepts_single_supported_file(tmp_path: Path):
    book = tmp_path / "single.pdf"
    book.write_bytes(b"pdf")

    assert iter_book_files(book) == [book]


def test_iter_book_files_finds_supported_extensions_case_insensitive(tmp_path: Path):
    for name in ["A.PDF", "B.epub", "C.DOCX", "D.txt", "E.fb2"]:
        (tmp_path / name).write_text("x", encoding="utf-8")
    (tmp_path / "ignore.md").write_text("md", encoding="utf-8")

    names = [path.name for path in iter_book_files(tmp_path)]

    assert names == ["A.PDF", "B.epub", "C.DOCX", "D.txt", "E.fb2"]


def test_chunk_text_overlaps_words_without_exceeding_limit():
    text = " ".join(f"w{i}" for i in range(10))

    chunks = chunk_text(text, max_words=4, overlap_words=1)

    assert chunks == ["w0 w1 w2 w3", "w3 w4 w5 w6", "w6 w7 w8 w9"]


def test_make_rag_record_contains_metadata_and_stable_id(tmp_path: Path):
    source = tmp_path / "book.pdf"
    source.write_bytes(b"fake")

    record = make_rag_record(source, "Title", 2, "hello world")

    assert record["source_path"] == str(source)
    assert record["source_type"] == "book"
    assert record["title"] == "Title"
    assert record["chunk_index"] == 2
    assert record["text"] == "hello world"
    assert record["id"].startswith("book.pdf:2:")
    assert "extracted_at" in record


def test_extract_book_text_supports_plain_txt(tmp_path: Path):
    book = tmp_path / "note.txt"
    book.write_text("Привет\nмир", encoding="utf-8")

    assert extract_book_text(book) == "Привет\nмир"


def test_extract_book_text_supports_fb2_xml(tmp_path: Path):
    book = tmp_path / "book.fb2"
    book.write_text(
        """<?xml version='1.0' encoding='utf-8'?>
        <FictionBook><body><section><title><p>Заголовок</p></title><p>Первый абзац.</p><p>Второй абзац.</p></section></body></FictionBook>""",
        encoding="utf-8",
    )

    text = extract_book_text(book)

    assert "Заголовок" in text
    assert "Первый абзац." in text
    assert "Второй абзац." in text


def test_default_desktop_paths_match_user_layout(monkeypatch):
    monkeypatch.setenv("USERPROFILE", "C:/Users/acer")

    assert str(default_desktop_path()).endswith("Рабочий Стол")
    assert default_rag_output_dir().name == "RAG_OUTPUT"
    assert default_rag_output_dir().parent.name == "Рабочий Стол"


def test_write_readable_rag_outputs_creates_jsonl_markdown_and_manifest(tmp_path: Path):
    records = [
        make_rag_record(tmp_path / "book.txt", "book", 0, "first chunk"),
        make_rag_record(tmp_path / "book.txt", "book", 1, "second chunk"),
    ]

    result = write_readable_rag_outputs(records, tmp_path / "rag")

    assert result["jsonl"].exists()
    assert result["markdown"].exists()
    assert result["manifest"].exists()
    assert len(result["jsonl"].read_text(encoding="utf-8").splitlines()) == 2
    manifest = json.loads(result["manifest"].read_text(encoding="utf-8"))
    assert manifest["chunks"] == 2
    assert manifest["documents"] == 1
    assert "first chunk" in result["markdown"].read_text(encoding="utf-8")
