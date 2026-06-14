from __future__ import annotations

import hashlib
import json
import os
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from .books import chunk_text, default_rag_output_dir

FIRECRAWL_BASE_URL = "https://api.firecrawl.dev"


def load_dotenv_values(path: str | Path) -> dict[str, str]:
    env_path = Path(path)
    if not env_path.exists():
        return {}
    values: dict[str, str] = {}
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


@dataclass(frozen=True)
class FirecrawlConfig:
    api_key: str
    base_url: str = FIRECRAWL_BASE_URL
    timeout: int = 120

    def __post_init__(self) -> None:
        if not self.api_key:
            raise ValueError("FIRECRAWL_API_KEY is required. Put it in environment or H:/AI_LAB/parser_toolkit/.env")

    @classmethod
    def from_env(cls, env_path: str | Path | None = None) -> "FirecrawlConfig":
        values = load_dotenv_values(env_path or Path.cwd() / ".env")
        api_key = os.environ.get("FIRECRAWL_API_KEY") or values.get("FIRECRAWL_API_KEY", "")
        base_url = os.environ.get("FIRECRAWL_BASE_URL") or values.get("FIRECRAWL_BASE_URL", FIRECRAWL_BASE_URL)
        return cls(api_key=api_key, base_url=base_url.rstrip("/"))


class FirecrawlClient:
    def __init__(self, config: FirecrawlConfig, session: Any | None = None):
        self.config = config
        if session is None:
            import requests
            session = requests.Session()
        self.session = session

    @property
    def headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }

    def _post(self, endpoint: str, payload: dict) -> dict:
        response = self.session.post(
            f"{self.config.base_url}{endpoint}",
            headers=self.headers,
            json=payload,
            timeout=self.config.timeout,
        )
        response.raise_for_status()
        return response.json()

    def _get(self, endpoint: str) -> dict:
        response = self.session.get(
            f"{self.config.base_url}{endpoint}",
            headers=self.headers,
            timeout=self.config.timeout,
        )
        response.raise_for_status()
        return response.json()

    def scrape(self, url: str) -> dict:
        return self._post("/v1/scrape", {"url": url, "formats": ["markdown"]})

    def search(self, query: str, *, limit: int = 5) -> dict:
        return self._post(
            "/v1/search",
            {
                "query": query,
                "limit": limit,
                "scrapeOptions": {"formats": ["markdown"]},
            },
        )

    def crawl(
        self,
        url: str,
        *,
        limit: int = 20,
        max_depth: int | None = None,
        include_paths: list[str] | None = None,
        exclude_paths: list[str] | None = None,
        poll: bool = True,
        poll_interval: float = 2.0,
        max_polls: int = 60,
    ) -> dict:
        payload: dict[str, Any] = {
            "url": url,
            "limit": limit,
            "scrapeOptions": {"formats": ["markdown"]},
        }
        if max_depth is not None:
            payload["maxDepth"] = max_depth
        if include_paths:
            payload["includePaths"] = include_paths
        if exclude_paths:
            payload["excludePaths"] = exclude_paths

        result = self._post("/v1/crawl", payload)
        job_id = result.get("id")
        if not poll or not job_id or result.get("data"):
            return result

        for _ in range(max_polls):
            time.sleep(poll_interval)
            status = self._get(f"/v1/crawl/{job_id}")
            if status.get("status") in {"completed", "failed", "cancelled"}:
                return status
        raise TimeoutError(f"Firecrawl crawl job did not finish after {max_polls} polls: {job_id}")


def _as_list(payload: Any) -> list[Any]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        data = payload.get("data")
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and isinstance(data.get("data"), list):
            return data["data"]
        return [payload]
    return []


def normalize_firecrawl_document(payload: dict, *, fallback_url: str | None = None) -> dict:
    data = payload.get("data", payload) if isinstance(payload, dict) else {}
    if isinstance(data, list):
        data = data[0] if data else {}
    metadata = data.get("metadata") or payload.get("metadata") or {}
    source_url = (
        data.get("url")
        or data.get("source_url")
        or metadata.get("sourceURL")
        or metadata.get("url")
        or fallback_url
        or ""
    )
    title = data.get("title") or metadata.get("title") or source_url or "Без названия"
    markdown = data.get("markdown") or data.get("content") or data.get("text") or payload.get("markdown") or ""
    return {
        "source_type": "web_firecrawl",
        "source_url": source_url,
        "title": title,
        "markdown": markdown,
        "metadata": metadata,
        "extracted_at": datetime.now(timezone.utc).isoformat(),
    }


def normalize_firecrawl_documents(payload: dict, *, fallback_url: str | None = None) -> list[dict]:
    docs = []
    for item in _as_list(payload):
        if isinstance(item, dict):
            docs.append(normalize_firecrawl_document(item, fallback_url=fallback_url))
    return docs


def _record_id(source_url: str, chunk_index: int, text: str) -> str:
    digest = hashlib.sha1(f"{source_url}:{chunk_index}:{text[:200]}".encode("utf-8", errors="ignore")).hexdigest()[:12]
    return f"web:{chunk_index}:{digest}"


def chunk_markdown_records(docs: Sequence[dict], *, max_words: int = 800, overlap_words: int = 80) -> list[dict]:
    records: list[dict] = []
    for doc in docs:
        source_url = doc.get("source_url", "")
        title = doc.get("title") or source_url or "Без названия"
        markdown = doc.get("markdown") or ""
        for index, chunk in enumerate(chunk_text(markdown, max_words=max_words, overlap_words=overlap_words)):
            records.append(
                {
                    "id": _record_id(source_url, index, chunk),
                    "source_type": "web_firecrawl",
                    "source_url": source_url,
                    "source_path": source_url,
                    "title": title,
                    "chunk_index": index,
                    "text": chunk,
                    "extracted_at": datetime.now(timezone.utc).isoformat(),
                }
            )
    return records


def write_web_rag_outputs(
    docs: Sequence[dict],
    output_dir: str | Path,
    *,
    max_words: int = 800,
    overlap_words: int = 80,
) -> dict[str, Path]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    jsonl = output / "web_chunks.jsonl"
    markdown = output / "web_readable.md"
    manifest_path = output / "web_manifest.json"
    raw_path = output / "web_raw_documents.json"

    records = chunk_markdown_records(docs, max_words=max_words, overlap_words=overlap_words)

    with jsonl.open("w", encoding="utf-8") as fh:
        for record in records:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    raw_path.write_text(json.dumps(list(docs), ensure_ascii=False, indent=2), encoding="utf-8")

    grouped: dict[str, list[dict]] = defaultdict(list)
    for record in records:
        grouped[record["source_url"]].append(record)

    md_parts = ["# Firecrawl RAG-выход", "", f"Источников: {len(grouped)}", f"Чанков: {len(records)}", ""]
    for source_url, group in grouped.items():
        title = group[0].get("title") or source_url
        md_parts.extend([f"## {title}", "", f"Источник: `{source_url}`", ""])
        for record in group:
            md_parts.extend([f"### Chunk {record['chunk_index']}", "", record.get("text", ""), ""])
    markdown.write_text("\n".join(md_parts), encoding="utf-8")

    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_type": "web_firecrawl",
        "sources": sorted(grouped.keys()),
        "documents": len(docs),
        "chunks": len(records),
        "files": {
            "jsonl": str(jsonl),
            "markdown": str(markdown),
            "raw_documents": str(raw_path),
        },
        "note": "Firecrawl parsing does not call Hermes/LLM, but it may consume Firecrawl API credits.",
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"jsonl": jsonl, "markdown": markdown, "manifest": manifest_path, "raw": raw_path}


def default_web_output_dir() -> Path:
    return default_rag_output_dir() / "WEB_RAG"


def default_firecrawl_env_path() -> Path:
    cwd_env = Path.cwd() / ".env"
    if cwd_env.exists():
        return cwd_env
    project_env = Path(__file__).resolve().parents[2] / ".env"
    return project_env


def _firecrawl_client_from_env() -> FirecrawlClient:
    return FirecrawlClient(FirecrawlConfig.from_env(default_firecrawl_env_path()))


def firecrawl_scrape_to_rag(url: str, *, output_dir: str | Path | None = None, max_words: int = 800, overlap_words: int = 80) -> dict[str, Path]:
    client = _firecrawl_client_from_env()
    docs = normalize_firecrawl_documents(client.scrape(url), fallback_url=url)
    return write_web_rag_outputs(docs, output_dir or default_web_output_dir(), max_words=max_words, overlap_words=overlap_words)


def firecrawl_search_to_rag(query: str, *, output_dir: str | Path | None = None, limit: int = 5, max_words: int = 800, overlap_words: int = 80) -> dict[str, Path]:
    client = _firecrawl_client_from_env()
    docs = normalize_firecrawl_documents(client.search(query, limit=limit))
    return write_web_rag_outputs(docs, output_dir or default_web_output_dir(), max_words=max_words, overlap_words=overlap_words)


def firecrawl_crawl_to_rag(
    url: str,
    *,
    output_dir: str | Path | None = None,
    limit: int = 20,
    max_depth: int | None = None,
    include_paths: list[str] | None = None,
    exclude_paths: list[str] | None = None,
    max_words: int = 800,
    overlap_words: int = 80,
) -> dict[str, Path]:
    client = _firecrawl_client_from_env()
    docs = normalize_firecrawl_documents(
        client.crawl(url, limit=limit, max_depth=max_depth, include_paths=include_paths, exclude_paths=exclude_paths),
        fallback_url=url,
    )
    return write_web_rag_outputs(docs, output_dir or default_web_output_dir(), max_words=max_words, overlap_words=overlap_words)
