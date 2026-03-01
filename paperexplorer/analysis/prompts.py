"""
Prompts used by analysis modules (migrated from paperexplorer.analysis.prompts).
"""

SUMMARIZE_SYSTEM = "You are a helpful scientific paper summarizer. Respond in {language}."

SUMMARIZE_PAPER = (
    "Title: {title}\n"
    "Authors: {authors}\n"
    "Published: {published}\n\n"
    "Content:\n{content}\n\n"
    "Please produce a structured markdown summary including: TL;DR, key contributions, methods, results, limitations, and future directions."
)

AUTHOR_SYSTEM = "You are an expert in academic author profiling. Respond in {language}."

AUTHOR_PROMPT = (
    "Given the paper titled '{title}' with authors {authors}, generate a JSON object with fields: name, affiliation, short_intro, research_areas, notable_works, collaborations, sources. Include affiliation constraints if provided.\n\n{affiliation_constraint}\n{affiliation_instruction}"
)

# Knowledge graph prompts (minimal placeholders)
KNOWLEDGE_GRAPH_SYSTEM = "You are a knowledge graph extractor. Respond in {language}."
KNOWLEDGE_GRAPH_EXTRACT = (
    "Extract entities and relations from the following paper content and return a JSON with keys: nodes, edges, taxonomy, timeline_position.\n\nContent:\n{content}"
)

# Research mining prompts
RESEARCH_MINING_SYSTEM = "You are an expert research analyst. Respond in {language}."
RESEARCH_MINING_PROMPT = (
    "Given the following paper summaries, identify research gaps and possible research opportunities:\n\n{papers_summary}"
)

# Innovation prompts
INNOVATION_SYSTEM = "You are a creative research idea generator. Respond in {language}."
INNOVATION_PROMPT = (
    "Based on recent trends: {recent_trends}\nGenerate {count} novel, feasible research ideas with succinct descriptions and potential approaches."
)
