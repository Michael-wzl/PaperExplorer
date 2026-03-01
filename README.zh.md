# 🔬 PaperExplorer

AI 驱动的论文分析、知识图谱与创新发现平台

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## ✨ 功能亮点

- 多格式输入：PDF、DOCX、PPTX、Markdown、纯文本
- URL 抓取：从 arXiv、会议页面等直接下载论文
- 最新论文：从 arXiv 与 HuggingFace 获取最新论文列表
- 深度分析：面向 CS/AI 的专业摘要、方法解析、优缺点评估
- 知识图谱：提取实体与关系并生成交互式可视化图谱
- 知识树：展示领域发展时间线与前驱/后继关系
- 研究挖掘：发现跨学科研究机会与潜在突破方向
- 每日创新：自动生成 N 条创意研究点子（默认 20 条）
- 多语言输出：支持中文、英文等多种语言
- 可扩展通道：CLI、REST API/Webhook、WebSocket（可对接 WhatsApp/QQ/X）
- 灵活的 LLM 支持：OpenAI、阿里千问 Qwen (DashScope)、Azure、Ollama，以及任意 OpenAI 兼容接口
- 灵活的 LLM 支持：OpenAI、阿里千问 Qwen (DashScope)、Azure、Ollama，以及任意 OpenAI 兼容接口
- 支持脱机测试模式（`--use-mock-llm` 或环境变量 `PAPEREXPLORER_USE_MOCK_LLM=1`），使用内置的 Mock LLM 有助于 CI 或无网络场景

---

## 🏗️ 项目结构

主要模块位于 `paperexplorer/` 包内：

- `cli.py` — Typer 命令行入口
- `config.py` — 基于 Pydantic 的配置（读取 .env）
- `llm.py` — LLM 抽象层（OpenAI、DashScope/Qwen、Ollama 等）
- `pipeline.py` — 核心流水线：抓取 → 分析 → 输出
- `scheduler.py` — 定时任务（每日想法）
- `fetchers/` — 抓取模块（PDF、URL、arXiv、HuggingFace）
- `analysis/` — 分析引擎（摘要、知识图谱、研究挖掘、创意生成）
- `utils/` — 各种辅助模块（如机构提取、文档解析等）
- `output/` — 报告与文件管理
  - 首位作者档案：对每篇分析论文将生成 `first_author.md`（作者简介与合作者关系），并在 `metadata.json` 中加入 `first_author` 概要。
- `channels/` — 通道适配器（CLI、Webhook 等）

其他模块：

- `tests/` — pytest 单元/集成测试。
- `doc/` — 开发文档、设计说明和分析报告（不随安装包发布）

---

## 🚀 快速开始

1）安装

```bash
git clone https://github.com/yourname/PaperExplorer.git
cd PaperExplorer
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,channels]"
```

2）配置

推荐将 DashScope API Key 配置到系统环境变量（更安全）：

```bash
export DASHSCOPE_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxx
cp .env.example .env
```

常用 `.env` 配置示例：

```ini
LLM_PROVIDER=qwen             # qwen / openai / azure / deepseek / ollama
LLM_MODEL=qwen-plus           # qwen-turbo / qwen-plus / qwen-max
# LLM_API_KEY=                # 留空则回退读取 DASHSCOPE_API_KEY
OUTPUT_LANGUAGE=中文          # or English, 日本語 等
```

3）常用用法示例

分析本地论文：

```bash
paperexplorer analyze paper.pdf

# 脱机/测试模式（不发起网络调用）
python -m paperexplorer.cli analyze paper.pdf --use-mock-llm
```

通过 URL 或 arXiv ID 分析：

```bash
paperexplorer analyze https://arxiv.org/abs/2301.07041
paperexplorer analyze 2301.07041
```

按关键词搜索并分析：

```bash
paperexplorer analyze "large language model safety"
```

拉取并分析最新论文：

```bash
paperexplorer analyze new
```

生成每日创新点子：

```bash
paperexplorer ideas --count 20 --lang 中文

# 脱机/测试模式
python -m paperexplorer.cli ideas --use-mock-llm
```

交互模式：

```bash
paperexplorer interactive
# 或直接运行：
paperexplorer
```

启动 API 服务：

```bash
paperexplorer serve --port 8000
```

启动调度守护进程：

```bash
paperexplorer daemon
```

---

## 📁 输出目录说明

所有结果保存在 `output/`：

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

启动 webhook 服务并向 `/api/v1/message` 发送 POST 请求：

```bash
curl -X POST http://localhost:8000/api/v1/message \
  -H "Content-Type: application/json" \
  -d '{"text":"2301.07041","sender":"user1"}'
```

健康检查：

```
curl http://localhost:8000/api/v1/health
```

---

## 🤖 支持的 LLM 提供者

- Qwen（DashScope）：`LLM_PROVIDER=qwen`、`LLM_MODEL=qwen-plus`（默认）。使用 DashScope 时请在环境变量设置 `DASHSCOPE_API_KEY`。
- OpenAI：`LLM_PROVIDER=openai`、`LLM_MODEL=gpt-4o`
- Azure OpenAI：`LLM_PROVIDER=azure`、`LLM_BASE_URL=https://xxx.openai.azure.com/`
- Ollama（本地）：`LLM_PROVIDER=ollama`、`LLM_MODEL=llama3`
- 任意 OpenAI 兼容服务：`LLM_PROVIDER=custom`、`LLM_BASE_URL=http://...`

**脱机/模拟选项：** 无论配置为何值，添加 `--use-mock-llm` 到任意 CLI 命令，或在 shell 中导出
`PAPEREXPLORER_USE_MOCK_LLM=1`，均可强制使用内置的 Mock LLM。适用于 CI 或没有网络/缺少密钥时。

---

## 🗺️ 路线图

- [x] 抓取（PDF、URL、arXiv、HuggingFace）
- [x] 深度分析与摘要
- [x] 知识图谱生成与可视化
- [x] 研究机会挖掘
- [x] 每日创新点子
- [x] CLI 与 Webhook 服务
- [ ] WhatsApp 集成
- [ ] QQ 机器人集成
- [ ] X (Twitter) 集成
- [ ] 向量数据库与语义搜索
- [ ] 引文网络分析
- [ ] Web 仪表盘

---

## 📝 许可证

MIT 许可证 — 详情见 LICENSE
