# Firecrawl Integration

Firecrawl используется только для открытых интернет-источников. Локальные книги и документы с рабочего стола не отправляются во внешний API.

## Настройка

Создай файл `.env` в корне проекта:

```env
FIRECRAWL_API_KEY=fc-...
```

В репозитории хранится только `.env.example`; реальный `.env` игнорируется через `.gitignore`.

## Команды

### Search

```bash
python -m parser_toolkit.cli firecrawl-search --query "YouTube монетизация 2026 Россия" --limit 5
```

Используется для сценария «найди информацию по теме и сохрани полный Markdown найденных страниц».

### Scrape

```bash
python -m parser_toolkit.cli firecrawl-scrape --url "https://example.com/article"
```

Используется, когда URL уже известен.

### Crawl

```bash
python -m parser_toolkit.cli firecrawl-crawl --url "https://example.com/docs" --limit 20 --max-depth 2 --include-path "/docs/*"
```

Всегда задавай `--limit`. Для больших сайтов сначала ограничивай раздел через `--include-path` и глубину через `--max-depth`.

## Выходные файлы

По умолчанию:

```text
H:/Рабочий Стол/RAG_OUTPUT/WEB_RAG
```

Файлы:

- `web_chunks.jsonl` — chunks для RAG/analyze-rag;
- `web_readable.md` — читабельный Markdown;
- `web_manifest.json` — сводка;
- `web_raw_documents.json` — нормализованные raw-документы Firecrawl.

## Стоимость

Firecrawl-парсинг не вызывает Hermes/LLM и не тратит LLM-токены. Но он может расходовать Firecrawl API credits.
