from pathlib import Path

from parser_toolkit.cli import main


def test_desktop_books_command_uses_desktop_defaults(monkeypatch, tmp_path: Path, capsys):
    desktop = tmp_path / "Рабочий Стол"
    desktop.mkdir()
    (desktop / "book.txt").write_text("one two three four five six", encoding="utf-8")
    monkeypatch.setattr("parser_toolkit.cli.default_desktop_path", lambda: desktop)
    monkeypatch.setattr("parser_toolkit.cli.default_rag_output_dir", lambda: desktop / "RAG_OUTPUT")

    exit_code = main(["desktop-books", "--max-words", "3", "--overlap-words", "0"])

    assert exit_code == 0
    assert (desktop / "RAG_OUTPUT" / "rag_chunks.jsonl").exists()
    assert (desktop / "RAG_OUTPUT" / "rag_readable.md").exists()
    assert "RAG output" in capsys.readouterr().out
