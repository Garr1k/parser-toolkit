# Parser Toolkit Documentation

Parser Toolkit готовит локальные документы и web-источники к RAG/LLM-анализу без вызова LLM на этапе парсинга.

## Основной принцип

```text
Источник данных
↓
локальное/Firecrawl извлечение текста
↓
JSONL/Markdown RAG-файлы
↓
analyze-rag выбирает релевантные chunks
↓
LLM анализирует только подготовленный контекст
```

## Команды

### Локальные документы

```bash
python -m parser_toolkit.cli desktop-books
```

Вход по умолчанию:

```text
H:/Рабочий Стол
```

Выход:

```text
H:/Рабочий Стол/RAG_OUTPUT
```

Поддерживаемые форматы: PDF, EPUB, DOCX, TXT, FB2.

### Интернет через Firecrawl

```bash
python -m parser_toolkit.cli firecrawl-search --query "тема" --limit 5
python -m parser_toolkit.cli firecrawl-scrape --url "https://example.com"
python -m parser_toolkit.cli firecrawl-crawl --url "https://example.com/docs" --limit 20 --max-depth 2
```

Firecrawl требует `FIRECRAWL_API_KEY` в `.env` или переменной окружения.

### Подготовка анализа

```bash
python -m parser_toolkit.cli analyze-rag --rag-jsonl "H:/Рабочий Стол/RAG_OUTPUT/rag_chunks.jsonl" --question "Сделай анализ документа" --top-k 8
```

Команда создает `analysis_prompt.md`, но не вызывает LLM.
