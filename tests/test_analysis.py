import json
from pathlib import Path

from parser_toolkit.analysis import (
    build_analysis_prompt,
    load_rag_chunks,
    select_relevant_chunks,
    write_analysis_pack,
)


def write_jsonl(path: Path, records: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n", encoding="utf-8")


def test_load_rag_chunks_reads_jsonl(tmp_path: Path):
    jsonl = tmp_path / "rag_chunks.jsonl"
    write_jsonl(jsonl, [{"title": "A", "text": "hello", "chunk_index": 0}])

    chunks = load_rag_chunks(jsonl)

    assert chunks == [{"title": "A", "text": "hello", "chunk_index": 0}]


def test_select_relevant_chunks_prefers_question_terms(tmp_path: Path):
    chunks = [
        {"title": "book", "chunk_index": 0, "text": "монетизация youtube adsense доход"},
        {"title": "book", "chunk_index": 1, "text": "монтаж камера свет"},
        {"title": "book", "chunk_index": 2, "text": "алгоритмы удержание ctr показы"},
    ]

    selected = select_relevant_chunks(chunks, question="как работает монетизация и adsense", top_k=2)

    assert [item["chunk_index"] for item in selected] == [0, 1]
    assert selected[0]["score"] > selected[1]["score"]


def test_build_analysis_prompt_contains_instruction_question_and_chunks():
    selected = [
        {"title": "YouTube 2026", "chunk_index": 0, "source_path": "book.pdf", "text": "важный текст", "score": 2},
    ]

    prompt = build_analysis_prompt(selected, question="сделай стратегию")

    assert "сделай стратегию" in prompt
    assert "YouTube 2026" in prompt
    assert "Chunk 0" in prompt
    assert "важный текст" in prompt
    assert "Не выдумывай" in prompt


def test_write_analysis_pack_creates_prompt_and_selected_jsonl(tmp_path: Path):
    rag_jsonl = tmp_path / "rag_chunks.jsonl"
    write_jsonl(
        rag_jsonl,
        [
            {"title": "A", "source_path": "a.pdf", "chunk_index": 0, "text": "youtube adsense доход"},
            {"title": "A", "source_path": "a.pdf", "chunk_index": 1, "text": "монтаж свет камера"},
        ],
    )

    result = write_analysis_pack(rag_jsonl, tmp_path / "analysis", question="adsense", top_k=1)

    assert result["prompt"].exists()
    assert result["selected_jsonl"].exists()
    assert result["manifest"].exists()
    assert "adsense" in result["prompt"].read_text(encoding="utf-8")
    selected_lines = result["selected_jsonl"].read_text(encoding="utf-8").splitlines()
    assert len(selected_lines) == 1
    assert json.loads(selected_lines[0])["chunk_index"] == 0
