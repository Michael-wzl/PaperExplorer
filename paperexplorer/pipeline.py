"""
Core pipeline – orchestrates fetch → analyze → output.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from paperexplorer.analysis.innovation import InnovationIdeaGenerator
from paperexplorer.analysis.knowledge_graph import KnowledgeGraphBuilder
from paperexplorer.analysis.research_miner import ResearchOpportunityMiner
from paperexplorer.analysis.summarizer import PaperSummarizer
from paperexplorer.config import get_settings
from paperexplorer.fetchers.base import FetchResult
from paperexplorer.fetchers.router import fetch, fetch_new
from paperexplorer.output.manager import OutputManager

logger = logging.getLogger(__name__)
console = Console()


async def process_input(
    user_input: str,
    language: str | None = None,
    skip_kg: bool = False,
    skip_research: bool = False,
) -> str:
    """
    Main entry point: take user input → fetch → analyze → save → return summary.

    Args:
        user_input: File path, URL, arXiv ID, search query, or "new"
        language: Output language override
        skip_kg: Skip knowledge graph generation
        skip_research: Skip research opportunity mining
    """
    settings = get_settings()
    lang = language or settings.output.language
    output_mgr = OutputManager()

    # ── 1. Fetch papers ──────────────────────────────────────
    console.print("\n[bold blue]📥 Fetching papers...[/bold blue]")
    papers = await fetch(user_input)

    if not papers:
        return "❌ No papers found. Please check your input."

    console.print(f"[green]✓ Found {len(papers)} paper(s)[/green]")
    for i, p in enumerate(papers, 1):
        console.print(f"  {i}. {p.title}")

    # ── 2. Analyze each paper ────────────────────────────────
    summarizer = PaperSummarizer(language=lang)
    kg_builder = KnowledgeGraphBuilder(language=lang)
    miner = ResearchOpportunityMiner(language=lang)
    from paperexplorer.analysis.author_profile import AuthorProfiler
    profiler = AuthorProfiler(language=lang)

    all_summaries: list[str] = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        for i, paper in enumerate(papers):
            task_id = progress.add_task(f"Analyzing [{i+1}/{len(papers)}]: {paper.title[:50]}...")

            # Summary
            summary = await summarizer.summarize(paper)
            summary_path = output_mgr.save_summary(paper, summary)
            all_summaries.append(summary)

            # Knowledge graph
            if not skip_kg:
                try:
                    graph_data = await kg_builder.extract(paper)
                    output_mgr.save_knowledge_graph(paper, graph_data)
                    # Generate interactive HTML
                    paper_dir = output_mgr.paper_dir(paper)
                    kg_builder.export_to_html(graph_data, paper_dir)
                except Exception as e:
                    logger.warning("KG generation failed for '%s': %s", paper.title, e)

            # Save metadata
            output_mgr.save_metadata(paper)

            # First author profile
            try:
                profile = await profiler.profile(paper)
                if profile:
                    output_mgr.save_author_profile(paper, profile)
            except Exception as e:
                logger.warning("Author profiling failed for '%s': %s", paper.title, e)

            progress.update(task_id, completed=True)

    # ── 3. Research opportunities (cross-paper) ──────────────
    research_report = ""
    if not skip_research and papers:
        console.print("\n[bold blue]🔬 Mining research opportunities...[/bold blue]")
        research_report = await miner.mine(papers)
        for paper in papers:
            output_mgr.save_research_opportunities(paper, research_report)

    # ── 4. Merged knowledge graph ────────────────────────────
    if not skip_kg and len(papers) > 1:
        console.print("[bold blue]🔗 Building merged knowledge graph...[/bold blue]")
        merged = await kg_builder.build_multi_paper_graph(papers)
        output_mgr.save_merged_graph(merged)
        kg_builder.export_to_html(merged, output_mgr.graphs_dir)

    # ── 5. Update index ──────────────────────────────────────
    output_mgr.update_index()

    # ── 6. Build response ────────────────────────────────────
    response_parts = [f"# 📊 Analysis Complete – {len(papers)} paper(s)\n"]
    for i, (paper, summary) in enumerate(zip(papers, all_summaries)):
        response_parts.append(f"\n---\n## Paper {i+1}: {paper.title}\n")
        response_parts.append(summary[:2000])  # Truncate for CLI display

    if research_report:
        response_parts.append("\n---\n## 🔬 Research Opportunities\n")
        response_parts.append(research_report[:2000])

    response_parts.append(f"\n\n📁 Full reports saved to: `{output_mgr.base}`")

    result = "\n".join(response_parts)
    console.print(f"\n[green]✅ All results saved to: {output_mgr.base}[/green]")
    return result


async def generate_daily_ideas(language: str | None = None) -> str:
    """Generate and save daily innovation ideas."""
    settings = get_settings()
    lang = language or settings.output.language
    output_mgr = OutputManager()

    console.print("\n[bold blue]🌟 Fetching latest papers for innovation ideas...[/bold blue]")
    papers = await fetch_new(max_results=20)

    if not papers:
        return "❌ Failed to fetch recent papers."

    console.print(f"[green]✓ Collected {len(papers)} recent papers[/green]")

    generator = InnovationIdeaGenerator(language=lang)
    ideas = await generator.generate(papers, count=settings.daily_push.count)

    path = output_mgr.save_daily_ideas(ideas)
    output_mgr.update_index()

    console.print(f"\n[green]✅ Daily ideas saved to: {path}[/green]")
    return ideas
