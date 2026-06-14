from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

DEFAULT_QUESTION = "Сделай подробную аналитику документа: главные идеи, практические выводы, риски, возможности и план действий."

RU_STOPWORDS = {
    "и", "в", "во", "на", "но", "а", "по", "для", "из", "к", "ко", "с", "со", "от", "до", "за", "о", "об", "это",
    "как", "что", "или", "не", "же", "то", "при", "над", "под", "без", "про", "у", "я", "ты", "мы", "вы", "он", "она",
    "они", "оно", "его", "ее", "их", "быть", "будет", "будут", "уже", "так", "если", "чтобы", "только", "все",
}


def tokenize(text: str) -> list[str]:
    return [token.lower() for token in re.findall(r"[A-Za-zА-Яа-яЁё0-9_]{3,}", text) if token.lower() not in RU_STOPWORDS]


def load_rag_chunks(jsonl_path: str | Path) -> list[dict]:
    path = Path(jsonl_path)
    if not path.exists():
        raise FileNotFoundError(f"RAG JSONL not found: {path}")
    chunks: list[dict] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            chunks.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSONL at {path}:{line_no}: {exc}") from exc
    return chunks


def select_relevant_chunks(chunks: Sequence[dict], *, question: str = DEFAULT_QUESTION, top_k: int = 8) -> list[dict]:
    if top_k <= 0:
        raise ValueError("top_k must be positive")
    query_terms = Counter(tokenize(question))
    if not query_terms:
        return [dict(chunk, score=0) for chunk in chunks[:top_k]]

    scored: list[dict] = []
    for position, chunk in enumerate(chunks):
        text = str(chunk.get("text", ""))
        terms = Counter(tokenize(text))
        score = sum(terms.get(term, 0) * weight for term, weight in query_terms.items())
        # Small tie-breaker: keep original order stable but deterministic.
        item = dict(chunk)
        item["score"] = score
        item["_position"] = position
        scored.append(item)
    scored.sort(key=lambda item: (-item["score"], item["_position"]))
    selected = scored[:top_k]
    for item in selected:
        item.pop("_position", None)
    return selected


def build_analysis_prompt(selected_chunks: Sequence[dict], *, question: str = DEFAULT_QUESTION) -> str:
    parts = [
        "# Задание для анализа RAG-материалов",
        "",
        "Ты анализируешь только предоставленные ниже фрагменты документов.",
        "Не выдумывай факты, которых нет в фрагментах. Если данных недостаточно — прямо напиши, чего не хватает.",
        "",
        "## Вопрос / задача",
        question,
        "",
        "## Желаемый формат ответа",
        "1. Краткое резюме в 5–10 пунктах.",
        "2. Главные идеи и тезисы.",
        "3. Практические рекомендации.",
        "4. Риски и ограничения.",
        "5. Конкретный план действий.",
        "6. Цитаты/ссылки на chunks, на которых основаны выводы.",
        "",
        "## RAG-фрагменты",
        "",
    ]
    for chunk in selected_chunks:
        title = chunk.get("title", "Без названия")
        source = chunk.get("source_path", "")
        chunk_index = chunk.get("chunk_index", "?")
        score = chunk.get("score", 0)
        text = chunk.get("text", "")
        parts.extend([
            f"### {title} — Chunk {chunk_index} — score {score}",
            f"Источник: `{source}`",
            "",
            str(text),
            "",
        ])
    return "\n".join(parts).strip() + "\n"


def write_analysis_pack(
    rag_jsonl: str | Path,
    output_dir: str | Path,
    *,
    question: str = DEFAULT_QUESTION,
    top_k: int = 8,
) -> dict[str, Path]:
    chunks = load_rag_chunks(rag_jsonl)
    selected = select_relevant_chunks(chunks, question=question, top_k=top_k)

    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    prompt_path = output / "analysis_prompt.md"
    selected_path = output / "selected_chunks.jsonl"
    manifest_path = output / "analysis_manifest.json"

    prompt_path.write_text(build_analysis_prompt(selected, question=question), encoding="utf-8")
    with selected_path.open("w", encoding="utf-8") as fh:
        for item in selected:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")

    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "rag_jsonl": str(Path(rag_jsonl)),
        "question": question,
        "total_chunks": len(chunks),
        "selected_chunks": len(selected),
        "files": {
            "prompt": str(prompt_path),
            "selected_jsonl": str(selected_path),
        },
        "note": "This command does not call an LLM. It prepares a focused prompt/context pack for Hermes analysis.",
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"prompt": prompt_path, "selected_jsonl": selected_path, "manifest": manifest_path}
