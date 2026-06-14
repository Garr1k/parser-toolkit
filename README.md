# Parser Toolkit

Набор локальных «0-токенных» парсеров: данные извлекаются обычным кодом, а LLM подключается только после подготовки текста — для анализа, выводов и документов.

## Что внутри

1. `books` — загрузить PDF/EPUB/DOCX/TXT/FB2-книги из папки или один файл в JSONL chunks для RAG.
2. `desktop-books` — взять книгу/документы с `H:/Рабочий Стол` и создать читабельный RAG-выход в `H:/Рабочий Стол/RAG_OUTPUT`.
3. `firecrawl-search` / `firecrawl-scrape` / `firecrawl-crawl` — интернет → Firecrawl → clean Markdown/RAG.
4. `js` — распарсить сложную JS-страницу через Playwright/Chromium.
5. `markdown` — быстро получить markdown с сайта через Crawl4AI.

## Установка

```bash
cd H:/AI_LAB/parser_toolkit
python -m pip install -e .
python -m pip install pymupdf python-docx ebooklib beautifulsoup4 playwright crawl4ai
python -m playwright install chromium
```

Для Firecrawl-интернет-парсинга нужен API key. Создай `H:/AI_LAB/parser_toolkit/.env` по примеру `.env.example`:

```env
FIRECRAWL_API_KEY=fc-...
```

Локальные книги с рабочего стола во внешний API не отправляются.

## Команды

### 1. Книги/документы из папки или один файл → RAG JSONL

```bash
python -m parser_toolkit.cli books H:/books H:/rag/books.jsonl --max-words 800 --overlap-words 80
```

Один файл тоже поддерживается:

```bash
python -m parser_toolkit.cli books "H:/Рабочий Стол/YouTube 2026.pdf" "H:/Рабочий Стол/RAG_OUTPUT/rag_chunks.jsonl"
```

### 1.1. Самый простой режим: рабочий стол → RAG_OUTPUT

```bash
python -m parser_toolkit.cli desktop-books
```

Для конкретной книги на рабочем столе:

```bash
python -m parser_toolkit.cli desktop-books --desktop-dir "H:/Рабочий Стол/YouTube 2026.pdf" --output-dir "H:/Рабочий Стол/RAG_OUTPUT"
```

Выход:

- `rag_chunks.jsonl` — машинный JSONL для RAG;
- `rag_readable.md` — читабельная Markdown-версия для человека;
- `manifest.json` — краткая сводка: источники, документы, chunks.

Выход: JSONL, по одной строке на chunk:

```json
{"id":"...","source_type":"book","source_path":"...","title":"...","chunk_index":0,"text":"...","extracted_at":"..."}
```

### 2. Подготовить RAG к анализу через Hermes/LLM

Команда **не вызывает LLM**. Она выбирает релевантные chunks и создает готовый prompt/context pack. Токены начнут тратиться только когда ты попросишь Hermes проанализировать этот файл.

```bash
python -m parser_toolkit.cli analyze-rag
```

С вопросом:

```bash
python -m parser_toolkit.cli analyze-rag --question "Сделай стратегический анализ книги: главные идеи, монетизация, алгоритмы и план действий" --top-k 8
```

Выход по умолчанию:

- `H:/Рабочий Стол/RAG_OUTPUT/ANALYSIS_REQUEST/analysis_prompt.md`
- `H:/Рабочий Стол/RAG_OUTPUT/ANALYSIS_REQUEST/selected_chunks.jsonl`
- `H:/Рабочий Стол/RAG_OUTPUT/ANALYSIS_REQUEST/analysis_manifest.json`

### 3. Firecrawl: интернет → Markdown/RAG

Поиск по теме с получением полного Markdown найденных страниц:

```bash
python -m parser_toolkit.cli firecrawl-search --query "YouTube монетизация 2026 Россия" --limit 5
```

Один URL → Markdown/RAG:

```bash
python -m parser_toolkit.cli firecrawl-scrape --url "https://example.com/article"
```

Ограниченный crawl сайта/раздела:

```bash
python -m parser_toolkit.cli firecrawl-crawl --url "https://example.com/docs" --limit 20 --max-depth 2 --include-path "/docs/*"
```

Выход по умолчанию:

- `H:/Рабочий Стол/RAG_OUTPUT/WEB_RAG/web_chunks.jsonl`
- `H:/Рабочий Стол/RAG_OUTPUT/WEB_RAG/web_readable.md`
- `H:/Рабочий Стол/RAG_OUTPUT/WEB_RAG/web_manifest.json`
- `H:/Рабочий Стол/RAG_OUTPUT/WEB_RAG/web_raw_documents.json`

После этого можно готовить анализ:

```bash
python -m parser_toolkit.cli analyze-rag --rag-jsonl "H:/Рабочий Стол/RAG_OUTPUT/WEB_RAG/web_chunks.jsonl" --output-dir "H:/Рабочий Стол/RAG_OUTPUT/WEB_RAG/ANALYSIS_REQUEST" --question "Сделай аналитический документ по найденным источникам" --top-k 8
```

Важно: Firecrawl-парсинг не вызывает Hermes/LLM, но может расходовать Firecrawl API credits.

### 4. Сложный сайт с JS → JSON

```bash
python -m parser_toolkit.cli js https://example.com H:/rag/page.json --wait-for-selector main --text-selector body
```

Выход: `title`, `text`, `html`, `source_url`.

### 5. Любой сайт → Markdown через Crawl4AI

```bash
python -m parser_toolkit.cli markdown https://example.com H:/rag/page_markdown.json
```

Выход: `markdown`, `success`, `error`, `source_url`.

## Токены

- Парсинг PDF/HTML/JS/Markdown: **0 LLM-токенов**.
- Токены тратятся только когда подготовленный `text`/`markdown` передается мне для аналитики, резюме, PRD, отчета или RAG-ответа.

## Проверка

```bash
cd H:/AI_LAB/parser_toolkit
pytest tests -q
```
