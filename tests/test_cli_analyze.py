from pathlib import Path

from parser_toolkit.cli import main


def test_analyze_rag_command_creates_analysis_pack(tmp_path: Path, capsys):
    rag = tmp_path / "rag_chunks.jsonl"
    rag.write_text(
        '{"title":"A","source_path":"a.pdf","chunk_index":0,"text":"youtube adsense доход"}\n'
        '{"title":"A","source_path":"a.pdf","chunk_index":1,"text":"камера свет"}\n',
        encoding="utf-8",
    )
    out = tmp_path / "analysis"

    exit_code = main(["analyze-rag", "--rag-jsonl", str(rag), "--output-dir", str(out), "--question", "adsense", "--top-k", "1"])

    assert exit_code == 0
    assert (out / "analysis_prompt.md").exists()
    assert (out / "selected_chunks.jsonl").exists()
    assert "analysis_prompt.md" in capsys.readouterr().out
