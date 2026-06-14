from __future__ import annotations

import argparse
from pathlib import Path

from .analysis import DEFAULT_QUESTION, write_analysis_pack
from .books import books_folder_to_jsonl, default_desktop_path, default_rag_output_dir, desktop_books_to_rag
from .firecrawl_web import default_web_output_dir, firecrawl_crawl_to_rag, firecrawl_scrape_to_rag, firecrawl_search_to_rag
from .js_site import BrowserPageConfig, parse_js_page
from .markdown_site import CrawlTarget, crawl_url_to_markdown


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Zero-token parsers for RAG prep and web extraction")
    sub = parser.add_subparsers(dest="command", required=True)

    books = sub.add_parser("books", help="Load local PDF/EPUB/DOCX/TXT/FB2 books into RAG JSONL chunks")
    books.add_argument("input_dir")
    books.add_argument("output_jsonl")
    books.add_argument("--max-words", type=int, default=800)
    books.add_argument("--overlap-words", type=int, default=80)

    desktop = sub.add_parser("desktop-books", help="Load books from H:/Рабочий Стол into H:/Рабочий Стол/RAG_OUTPUT")
    desktop.add_argument("--desktop-dir", default=None)
    desktop.add_argument("--output-dir", default=None)
    desktop.add_argument("--max-words", type=int, default=800)
    desktop.add_argument("--overlap-words", type=int, default=80)

    analyze = sub.add_parser("analyze-rag", help="Prepare selected RAG chunks and an analysis prompt for Hermes/LLM")
    analyze.add_argument("--rag-jsonl", default=str(default_rag_output_dir() / "rag_chunks.jsonl"))
    analyze.add_argument("--output-dir", default=str(default_rag_output_dir() / "ANALYSIS_REQUEST"))
    analyze.add_argument("--question", default=DEFAULT_QUESTION)
    analyze.add_argument("--top-k", type=int, default=8)

    fc_scrape = sub.add_parser("firecrawl-scrape", help="Firecrawl: scrape one URL to clean Markdown RAG files")
    fc_scrape.add_argument("--url", required=True)
    fc_scrape.add_argument("--output-dir", default=str(default_web_output_dir()))
    fc_scrape.add_argument("--max-words", type=int, default=800)
    fc_scrape.add_argument("--overlap-words", type=int, default=80)

    fc_search = sub.add_parser("firecrawl-search", help="Firecrawl: search web and save full-page Markdown results to RAG files")
    fc_search.add_argument("--query", required=True)
    fc_search.add_argument("--limit", type=int, default=5)
    fc_search.add_argument("--output-dir", default=str(default_web_output_dir()))
    fc_search.add_argument("--max-words", type=int, default=800)
    fc_search.add_argument("--overlap-words", type=int, default=80)

    fc_crawl = sub.add_parser("firecrawl-crawl", help="Firecrawl: bounded site/section crawl to Markdown RAG files")
    fc_crawl.add_argument("--url", required=True)
    fc_crawl.add_argument("--limit", type=int, default=20)
    fc_crawl.add_argument("--max-depth", type=int, default=None)
    fc_crawl.add_argument("--include-path", action="append", default=None)
    fc_crawl.add_argument("--exclude-path", action="append", default=None)
    fc_crawl.add_argument("--output-dir", default=str(default_web_output_dir()))
    fc_crawl.add_argument("--max-words", type=int, default=800)
    fc_crawl.add_argument("--overlap-words", type=int, default=80)

    js = sub.add_parser("js", help="Render complex JS site with Playwright")
    js.add_argument("url")
    js.add_argument("output_json")
    js.add_argument("--wait-for-selector")
    js.add_argument("--text-selector", default="body")
    js.add_argument("--headed", action="store_true")

    md = sub.add_parser("markdown", help="Fetch URL as markdown via Crawl4AI")
    md.add_argument("url")
    md.add_argument("output_json")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "books":
        count = books_folder_to_jsonl(args.input_dir, args.output_jsonl, max_words=args.max_words, overlap_words=args.overlap_words)
        print(f"Wrote {count} RAG chunks to {Path(args.output_jsonl)}")
        return 0
    if args.command == "desktop-books":
        result = desktop_books_to_rag(
            desktop_dir=args.desktop_dir or default_desktop_path(),
            output_dir=args.output_dir or default_rag_output_dir(),
            max_words=args.max_words,
            overlap_words=args.overlap_words,
        )
        print(f"RAG output written: JSONL={result['jsonl']} MARKDOWN={result['markdown']} MANIFEST={result['manifest']}")
        return 0
    if args.command == "analyze-rag":
        result = write_analysis_pack(args.rag_jsonl, args.output_dir, question=args.question, top_k=args.top_k)
        print(f"Analysis request written: PROMPT={result['prompt']} SELECTED={result['selected_jsonl']} MANIFEST={result['manifest']}")
        print("LLM was not called. Send analysis_prompt.md to Hermes when you want token-spending analysis.")
        return 0
    if args.command == "firecrawl-scrape":
        result = firecrawl_scrape_to_rag(args.url, output_dir=args.output_dir, max_words=args.max_words, overlap_words=args.overlap_words)
        print(f"Firecrawl RAG written: JSONL={result['jsonl']} MARKDOWN={result['markdown']} MANIFEST={result['manifest']} RAW={result['raw']}")
        print("Hermes/LLM was not called. Firecrawl API credits may have been used.")
        return 0
    if args.command == "firecrawl-search":
        result = firecrawl_search_to_rag(args.query, output_dir=args.output_dir, limit=args.limit, max_words=args.max_words, overlap_words=args.overlap_words)
        print(f"Firecrawl RAG written: JSONL={result['jsonl']} MARKDOWN={result['markdown']} MANIFEST={result['manifest']} RAW={result['raw']}")
        print("Hermes/LLM was not called. Firecrawl API credits may have been used.")
        return 0
    if args.command == "firecrawl-crawl":
        result = firecrawl_crawl_to_rag(
            args.url,
            output_dir=args.output_dir,
            limit=args.limit,
            max_depth=args.max_depth,
            include_paths=args.include_path,
            exclude_paths=args.exclude_path,
            max_words=args.max_words,
            overlap_words=args.overlap_words,
        )
        print(f"Firecrawl RAG written: JSONL={result['jsonl']} MARKDOWN={result['markdown']} MANIFEST={result['manifest']} RAW={result['raw']}")
        print("Hermes/LLM was not called. Firecrawl API credits may have been used.")
        return 0
    if args.command == "js":
        record = parse_js_page(
            BrowserPageConfig(args.url, wait_for_selector=args.wait_for_selector),
            args.output_json,
            text_selector=args.text_selector,
            headless=not args.headed,
        )
        print(f"Wrote JS page: {record['title']} -> {Path(args.output_json)}")
        return 0
    if args.command == "markdown":
        record = crawl_url_to_markdown(CrawlTarget(args.url), args.output_json)
        print(f"Wrote markdown chars={len(record['markdown'])} -> {Path(args.output_json)}")
        return 0
    return 2


# Compatibility for pyproject script name if typer is absent.
app = main

if __name__ == "__main__":
    raise SystemExit(main())
