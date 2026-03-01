"""
Knowledge Graph Builder – extract entities & relations, build graphs.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from paperexplorer.analysis.prompts import KNOWLEDGE_GRAPH_EXTRACT, KNOWLEDGE_GRAPH_SYSTEM
from paperexplorer.config import get_settings
from paperexplorer.fetchers.base import FetchResult
from paperexplorer.llm import get_llm

logger = logging.getLogger(__name__)


class KnowledgeGraphBuilder:
    """Build knowledge graphs from papers using LLM + NetworkX."""

    def __init__(self, language: str | None = None):
        self.llm = get_llm()
        self.language = language or get_settings().output.language

    async def extract(self, paper: FetchResult) -> dict:
        """Extract structured knowledge graph data from a paper."""
        content = paper.full_text or paper.abstract
        if not content:
            return {"nodes": [], "edges": [], "taxonomy": {}, "timeline_position": {}}

        max_chars = 40_000
        if len(content) > max_chars:
            content = content[:max_chars]

        system = KNOWLEDGE_GRAPH_SYSTEM.format(language=self.language)
        prompt = KNOWLEDGE_GRAPH_EXTRACT.format(title=paper.title, content=content)

        raw = await self.llm.ask(prompt, system=system)

        # Parse JSON from LLM response
        return self._parse_graph_json(raw)

    async def build_multi_paper_graph(self, papers: list[FetchResult]) -> dict:
        """Build a merged knowledge graph from multiple papers."""
        all_nodes: list[dict] = []
        all_edges: list[dict] = []
        taxonomies: list[dict] = []
        timelines: list[dict] = []

        for paper in papers:
            try:
                graph_data = await self.extract(paper)
                # Add paper source to each node
                for node in graph_data.get("nodes", []):
                    node["paper"] = paper.title
                all_nodes.extend(graph_data.get("nodes", []))
                all_edges.extend(graph_data.get("edges", []))
                if graph_data.get("taxonomy"):
                    taxonomies.append(graph_data["taxonomy"])
                if graph_data.get("timeline_position"):
                    timelines.append(graph_data["timeline_position"])
            except Exception as e:
                logger.error("KG extraction failed for '%s': %s", paper.title, e)

        # Merge and deduplicate
        merged = self._merge_graphs(all_nodes, all_edges)
        merged["taxonomies"] = taxonomies
        merged["timelines"] = timelines
        return merged

    def export_to_html(self, graph_data: dict, output_path: Path) -> Path:
        """Export knowledge graph as interactive HTML using pyvis."""
        import networkx as nx
        from pyvis.network import Network

        G = nx.DiGraph()

        # Color map for node types
        color_map = {
            "concept": "#4ECDC4",
            "method": "#FF6B6B",
            "dataset": "#45B7D1",
            "metric": "#96CEB4",
            "model": "#FFEAA7",
            "task": "#DDA0DD",
            "domain": "#98D8C8",
        }

        for node in graph_data.get("nodes", []):
            G.add_node(
                node["id"],
                label=node["label"],
                title=node.get("description", ""),
                color=color_map.get(node.get("type", ""), "#CCCCCC"),
                size=20,
            )

        for edge in graph_data.get("edges", []):
            G.add_edge(
                edge["source"],
                edge["target"],
                label=edge.get("relation", ""),
                title=edge.get("description", ""),
            )

        net = Network(height="800px", width="100%", directed=True, notebook=False)
        net.from_nx(G)
        net.set_options("""
        {
            "physics": {
                "forceAtlas2Based": {
                    "gravitationalConstant": -50,
                    "centralGravity": 0.01,
                    "springLength": 100
                },
                "solver": "forceAtlas2Based"
            },
            "interaction": { "hover": true }
        }
        """)

        html_path = output_path / "knowledge_graph.html"
        net.save_graph(str(html_path))
        logger.info("Knowledge graph saved to %s", html_path)
        return html_path

    @staticmethod
    def _parse_graph_json(raw: str) -> dict:
        """Robustly parse JSON from LLM output."""
        # Try to find JSON block
        if "```json" in raw:
            raw = raw.split("```json")[1].split("```")[0]
        elif "```" in raw:
            raw = raw.split("```")[1].split("```")[0]

        try:
            return json.loads(raw.strip())
        except json.JSONDecodeError:
            logger.warning("Failed to parse KG JSON, returning empty graph")
            return {"nodes": [], "edges": [], "taxonomy": {}, "timeline_position": {}}

    @staticmethod
    def _merge_graphs(nodes: list[dict], edges: list[dict]) -> dict:
        """Merge nodes/edges and deduplicate by ID."""
        seen_nodes: dict[str, dict] = {}
        for n in nodes:
            nid = n["id"]
            if nid not in seen_nodes:
                seen_nodes[nid] = n

        seen_edges: set[tuple] = set()
        unique_edges: list[dict] = []
        for e in edges:
            key = (e["source"], e["target"], e.get("relation", ""))
            if key not in seen_edges:
                seen_edges.add(key)
                unique_edges.append(e)

        return {"nodes": list(seen_nodes.values()), "edges": unique_edges}
