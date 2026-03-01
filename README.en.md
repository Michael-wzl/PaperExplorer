# 🔬 PaperExplorer

AI-powered Research Paper Analysis, Knowledge Graph & Innovation Discovery Platform

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## ✨ Features

- Multi-format input: PDF, DOCX, PPTX, Markdown, plain text
- URL fetching: download papers from URLs (arXiv, conference pages, preprints)
- Latest papers: fetch latest lists from arXiv & HuggingFace
- Deep analysis: professional CS/AI-focused summaries, methods, strengths & weaknesses
- Knowledge graph: extract entities, relations and visualize as interactive graphs
- Domain timeline: knowledge tree showing predecessors and successors
- Research mining: detect cross-disciplinary opportunities and promising directions
- Daily innovation: generate N creative research ideas (default 20)
- Multi-language output: English, Chinese, or other languages
- Extensible channels: CLI, REST API / Webhook, WebSocket (ready for WhatsApp/QQ/X integrations)
- Flexible LLM providers: OpenAI, Alibaba Qwen (DashScope), Azure, Ollama, and any OpenAI-compatible API
- Flexible LLM providers: OpenAI, Alibaba Qwen (DashScope), Azure, Ollama, and any OpenAI-compatible API
- Support for deterministic offline mode (`--use-mock-llm` or `PAPEREXPLORER_USE_MOCK_LLM=1`) which uses a built-in mock LLM for CI or disconnected environments

---

## 🏗️ Project Structure

See the `paperexplorer/` package for the main modules:

- `cli.py` — Typer CLI entry point
- `config.py` — Pydantic Settings (.env-driven)
- `llm.py` — LLM abstraction (OpenAI, DashScope/Qwen, Ollama, etc.)
- `pipeline.py` — Core orchestration: fetch → analyze → output
- `scheduler.py` — Scheduler for periodic tasks
- `fetchers/` — Paper acquisition (PDF, URL, arXiv, HuggingFace)
- `analysis/` — AI analysis engines (summarizer, KG builder, research miner, innovation generator)
- `utils/` — miscellaneous helper modules (affiliation extractor, document parser, etc.)
- `output/` — Report & directory management
  - First author profile: for each analyzed paper we now generate `first_author.md` (biography and co-author relationships) and include a `first_author` summary in `metadata.json`.
- `channels/` — Messaging channel adapters (CLI, webhook, ...)

Other modules:

- `tests/` — pytest-based unit/integration tests .
- `doc/` — supporting documentation, design notes and analysis reports

---

## 🚀 Quick Start

1) Install

```bash
git clone https://github.com/yourname/PaperExplorer.git
cd PaperExplorer
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,channels]"
```

2) Configure

Preferred approach: set the DashScope API key in your shell environment (recommended):

```bash
export DASHSCOPE_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxx
cp .env.example .env
```

Key `.env` options:

```ini
LLM_PROVIDER=qwen             # qwen / openai / azure / deepseek / ollama
LLM_MODEL=qwen-plus           # qwen-turbo / qwen-plus / qwen-max
# LLM_API_KEY=                # leave blank to use DASHSCOPE_API_KEY
OUTPUT_LANGUAGE=English       # or Chinese, 日本語, etc.
```

3) Usage Examples

Analyze a local paper:

```bash
paperexplorer analyze paper.pdf

# offline/testing mode (no network calls)
python -m paperexplorer.cli analyze paper.pdf --use-mock-llm
```

Analyze from URL or arXiv ID:

```bash
paperexplorer analyze https://arxiv.org/abs/2301.07041
paperexplorer analyze 2301.07041
```

Search & analyze (query):

```bash
paperexplorer analyze "large language model safety"
```

Fetch and analyze the latest papers:

```bash
paperexplorer analyze new
```

Generate daily innovation ideas:

```bash
paperexplorer ideas --count 20 --lang English

# offline/testing mode for ideas
python -m paperexplorer.cli ideas --use-mock-llm
```

Interactive mode:

```bash
paperexplorer interactive
# or just run:
paperexplorer
```

Start the API server:

```bash
paperexplorer serve --port 8000
```

Run the scheduler daemon:

```bash
paperexplorer daemon
```

---

## 📁 Output Layout

All outputs are saved under `output/`:

```
output/
├── index.md
├── papers/
│   ├── 2026-02-07_Paper_Title/
│   │   ├── summary.md
│   │   ├── knowledge_graph.html
│   │   ├── knowledge_graph.json
│   │   ├── research_opportunities.md
│   │   └── metadata.json
│   └── ...
├── daily/
│   ├── 2026-02-07_innovation_ideas.md
│   └── ...
└── graphs/
    └── merged_knowledge_graph.html
```

---

## 🔌 Webhook API

Start the webhook server and POST messages to `/api/v1/message`:

```bash
curl -X POST http://localhost:8000/api/v1/message \
  -H "Content-Type: application/json" \
  -d '{"text":"2301.07041","sender":"user1"}'
```

Health check:

```
curl http://localhost:8000/api/v1/health
```

---

## 🤖 Supported LLM Providers

- Qwen (DashScope): `LLM_PROVIDER=qwen` `LLM_MODEL=qwen-plus` (default). For DashScope, set `DASHSCOPE_API_KEY` in your environment.
- OpenAI: `LLM_PROVIDER=openai` `LLM_MODEL=gpt-4o`
- Azure OpenAI: `LLM_PROVIDER=azure` `LLM_BASE_URL=https://xxx.openai.azure.com/`
- Ollama (local): `LLM_PROVIDER=ollama` `LLM_MODEL=llama3`
- Any OpenAI-compatible provider: `LLM_PROVIDER=custom` `LLM_BASE_URL=http://...`

**Offline/mock option:** regardless of provider settings, you can force the built-in mock LLM by passing `--use-mock-llm` to any CLI command or by exporting
`PAPEREXPLORER_USE_MOCK_LLM=1` in your shell. This is useful for CI or when no network/keys are available.

---

## 🗺️ Roadmap

- [x] Paper fetching (PDF, URL, arXiv, HuggingFace)
- [x] Deep analysis & summarization
- [x] Knowledge graph generation & visualization
- [x] Research opportunity mining
- [x] Daily innovation ideas
- [x] CLI & Webhook server
- [ ] WhatsApp integration
- [ ] QQ Bot integration
- [ ] X (Twitter) integration
- [ ] Vector DB for memory and similarity search
- [ ] Citation network analysis
- [ ] Web dashboard UI

---

## 📝 License

MIT License — see LICENSE for details
