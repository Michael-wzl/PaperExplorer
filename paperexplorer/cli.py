"""
PaperExplorer CLI – Typer-based command-line interface (migrated to paperexplorer).

This file contains the real CLI implementation (copied from the original
`paperexplorer.cli`) but imports the internal modules from `paperexplorer.*` so
`paperexplorer` becomes the canonical implementation.
"""

from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from paperexplorer import __version__
try:
	# Prefer reading the installed package metadata (works for installed wheels)
	from importlib.metadata import version as _pkg_version, PackageNotFoundError
except Exception:  # pragma: no cover - platform/pyversion differences
	_pkg_version = None
	PackageNotFoundError = Exception
from paperexplorer.config import get_settings

app = typer.Typer(
	name="paperexplorer",
	help=(
		"🔬 PaperExplorer – AI-powered paper analysis & innovation discovery tool.\n\n"
		"Overview:\n"
		"  • Import and deeply analyze papers from PDF/DOCX/PPTX, local paths or URLs.\n"
		"  • Fetch latest papers automatically (arXiv & HuggingFace) and support batch processing via the 'new' keyword.\n"
		"  • Produce summaries, knowledge graphs, research opportunity reports and daily innovation ideas.\n"
		"  • Pluggable LLM providers supported; override per-run with --llm-provider/--llm-model/--llm-api-key.\n\n"
		"Examples:\n"
		"  paperexplorer analyze paper.pdf --llm-provider qwen --llm-model qwen-plus\n"
		"  paperexplorer analyze https://arxiv.org/abs/2301.07041\n"
		"  paperexplorer analyze new --lang English  # fetch & analyze latest papers\n"
		"  paperexplorer ideas --count 20 --lang English --llm-provider openai --llm-model gpt-4\n"
		"\nNote: passing API keys on the command line will be stored in your shell history and is a security risk. Prefer using environment variables (LLM_API_KEY or DASHSCOPE_API_KEY) or a .env file for persistent configuration.\n"
	),
	add_completion=False,
)
console = Console()


# ── Logging setup ────────────────────────────────────────────


def _setup_logging(verbose: bool = False):
	level = logging.DEBUG if verbose else logging.INFO
	logging.basicConfig(
		level=level,
		format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
		datefmt="%H:%M:%S",
	)


# ── Commands ─────────────────────────────────────────────────


@app.command()
def analyze(
	sources: list[str] = typer.Argument(
		..., help="Paper file paths, URLs, arXiv IDs, or 'new' for latest papers."
	),
	language: Optional[str] = typer.Option(None, "--lang", "-l", help="Output language (e.g. English, 中文)"),
	use_mock_llm: bool = typer.Option(False, "--use-mock-llm", help="Use a deterministic mock LLM for offline testing"),
	llm_provider: Optional[str] = typer.Option(None, "--llm-provider", help="Override LLM provider (e.g. qwen, openai)"),
	llm_model: Optional[str] = typer.Option(None, "--llm-model", help="Override LLM model name"),
	llm_api_key: Optional[str] = typer.Option(None, "--llm-api-key", help="Override LLM API key (use with caution)"),
	skip_kg: bool = typer.Option(False, "--no-kg", help="Skip knowledge graph generation"),
	skip_research: bool = typer.Option(False, "--no-research", help="Skip research opportunity mining"),
	verbose: bool = typer.Option(False, "--verbose", "-v", help="Verbose logging"),
):
	"""
	Analyze one or more papers.
	"""
	_setup_logging(verbose)
	from paperexplorer.pipeline import process_input

	# If requested, enable the MockLLM shortcut (does not persist beyond this process)
	if use_mock_llm:
		import os
		os.environ.setdefault("PAPEREXPLORER_USE_MOCK_LLM", "1")
		# also ensure runtime settings use mock provider for consistency
		settings = get_settings()
		settings.llm.provider = "mock"

	# Apply any LLM overrides from CLI options to runtime settings
	if llm_provider or llm_model or llm_api_key:
		settings = get_settings()
		if llm_provider:
			settings.llm.provider = llm_provider
		if llm_model:
			settings.llm.model = llm_model
		if llm_api_key:
			settings.llm.api_key = llm_api_key

	for source in sources:
		console.print(Panel(f"[bold]📄 Processing: {source}[/bold]", style="blue"))
		result = asyncio.run(
			process_input(source, language=language, skip_kg=skip_kg, skip_research=skip_research)
		)
		console.print()


@app.command()
def ideas(
	language: Optional[str] = typer.Option(None, "--lang", "-l", help="Output language"),
	count: Optional[int] = typer.Option(None, "--count", "-n", help="Number of ideas to generate"),
	llm_provider: Optional[str] = typer.Option(None, "--llm-provider", help="Override LLM provider (e.g. qwen, openai)"),
	llm_model: Optional[str] = typer.Option(None, "--llm-model", help="Override LLM model name"),
	llm_api_key: Optional[str] = typer.Option(None, "--llm-api-key", help="Override LLM API key (use with caution)"),
	verbose: bool = typer.Option(False, "--verbose", "-v"),
):
	"""
	Generate daily innovation paper ideas based on latest research.
	"""
	_setup_logging(verbose)
	from paperexplorer.pipeline import generate_daily_ideas

	# Apply LLM cli overrides
	if llm_provider or llm_model or llm_api_key:
		settings = get_settings()
		if llm_provider:
			settings.llm.provider = llm_provider
		if llm_model:
			settings.llm.model = llm_model
		if llm_api_key:
			settings.llm.api_key = llm_api_key

	result = asyncio.run(generate_daily_ideas(language=language))
	console.print()


@app.command()
def serve(
	host: str = typer.Option("0.0.0.0", "--host", help="API host"),
	port: int = typer.Option(8000, "--port", "-p", help="API port"),
	verbose: bool = typer.Option(False, "--verbose", "-v"),
):
	"""
	Start the webhook API server for external integrations.
	"""
    
	_setup_logging(verbose)
	from paperexplorer.channels.webhook import WebhookChannel

	console.print(Panel(
	f"[bold green]🌐 Starting PaperExplorer API server on {host}:{port}[/bold green]\n"
		f"  POST /api/v1/message  – Send a message\n"
		f"  GET  /api/v1/health   – Health check",
	title="PaperExplorer Server",
	))
	channel = WebhookChannel()
	channel.run_server(host=host, port=port)


@app.command()
def daemon(
	llm_provider: Optional[str] = typer.Option(None, "--llm-provider", help="Override LLM provider (e.g. qwen, openai)"),
	llm_model: Optional[str] = typer.Option(None, "--llm-model", help="Override LLM model name"),
	llm_api_key: Optional[str] = typer.Option(None, "--llm-api-key", help="Override LLM API key (use with caution)"),
	verbose: bool = typer.Option(False, "--verbose", "-v"),
):
	"""
	Run the scheduler daemon for periodic tasks (daily ideas, etc.)
	"""
	_setup_logging(verbose)
	from paperexplorer.scheduler import Scheduler

	# Apply LLM cli overrides for daemon
	if llm_provider or llm_model or llm_api_key:
		settings = get_settings()
		if llm_provider:
			settings.llm.provider = llm_provider
		if llm_model:
			settings.llm.model = llm_model
		if llm_api_key:
			settings.llm.api_key = llm_api_key

	console.print(Panel(
	"[bold yellow]⏰ Starting PaperExplorer Scheduler Daemon[/bold yellow]\n"
		"  Daily innovation ideas will be generated automatically.",
	title="PaperExplorer Daemon",
	))
	scheduler = Scheduler()
	scheduler.start()

	try:
		asyncio.get_event_loop().run_forever()
	except KeyboardInterrupt:
		scheduler.stop()
		console.print("\n[yellow]Scheduler stopped.[/yellow]")

@app.command(name="interactive")
def interactive_mode(
	language: Optional[str] = typer.Option(None, "--lang", "-l", help="Output language"),
	llm_provider: Optional[str] = typer.Option(None, "--llm-provider", help="Override LLM provider (e.g. qwen, openai)"),
	llm_model: Optional[str] = typer.Option(None, "--llm-model", help="Override LLM model name"),
	llm_api_key: Optional[str] = typer.Option(None, "--llm-api-key", help="Override LLM API key (use with caution)"),
	verbose: bool = typer.Option(False, "--verbose", "-v"),
):
	"""
	Interactive chat mode – enter papers, URLs, queries, or commands in a loop.
	"""
	_setup_logging(verbose)
	from paperexplorer.channels.cli_channel import CLIChannel
	from paperexplorer.pipeline import process_input

	channel = CLIChannel()

	console.print(Panel(
		"[bold cyan]🔬 PaperExplorer Interactive Mode[/bold cyan]\n\n"
		"Enter any of the following:\n"
		"  • A PDF/DOCX/PPTX file path\n"
		"  • A URL to a paper\n"
		"  • An arXiv ID (e.g. 2301.07041)\n"
		"  • A search query\n"
		"  • [bold]new[/bold] – latest papers from arXiv & HuggingFace\n"
		"  • [bold]ideas[/bold] – generate innovation ideas\n"
		"  • [bold]quit[/bold] – exit\n",
		title="Welcome",
	))

	# Apply LLM cli overrides for interactive session
	if llm_provider or llm_model or llm_api_key:
		settings = get_settings()
		if llm_provider:
			settings.llm.provider = llm_provider
		if llm_model:
			settings.llm.model = llm_model
		if llm_api_key:
			settings.llm.api_key = llm_api_key

	while True:
		try:
			msg = asyncio.run(channel.receive())
			text = msg.text.strip()

			if text.lower() in ("quit", "exit", "q"):
				console.print("[yellow]Goodbye! 👋[/yellow]")
				break
			elif text.lower() == "ideas":
				from paperexplorer.pipeline import generate_daily_ideas

				result = asyncio.run(generate_daily_ideas(language=language))
				asyncio.run(channel.send(result))
			elif text:
				result = asyncio.run(process_input(text, language=language))
				asyncio.run(channel.send(result))
		except KeyboardInterrupt:
			console.print("\n[yellow]Goodbye! 👋[/yellow]")
			break
		except Exception as e:
			console.print(f"[red]Error: {e}[/red]")


@app.callback(invoke_without_command=True)
def main(
	ctx: typer.Context,
	version: bool = typer.Option(False, "--version", "-V", help="Show version"),
):
	"""PaperExplorer – AI-powered research paper analysis platform."""
	if version:
		pkg_v = None
		if _pkg_version is not None:
			try:
				pkg_v = _pkg_version("paperexplorer")
			except PackageNotFoundError:
				pkg_v = None
		if not pkg_v:
			pkg_v = __version__
		console.print(f"PaperExplorer v{pkg_v}")
		raise typer.Exit()
	if ctx.invoked_subcommand is None:
		# Default to interactive mode
		interactive_mode(language=None, verbose=False)


if __name__ == "__main__":
	app()
