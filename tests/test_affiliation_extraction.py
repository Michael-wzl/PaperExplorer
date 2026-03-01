#!/usr/bin/env python3
"""Test affiliation extraction and confidence scoring"""
import asyncio
# no longer need to hack sys.path; pytest adds project root automatically
import sys

from paperexplorer.analysis.author_profile import AuthorProfiler
from paperexplorer.fetchers.arxiv_fetcher import ArxivFetcher
import json

async def main():
    print("=" * 80)
    print("Testing Affiliation Extraction and Confidence Scoring")
    print("=" * 80)
    
    # Fetch the paper
    print("\n1. Fetching paper from arXiv...")
    fetcher = ArxivFetcher()
    papers = await fetcher.search("2508.02034", max_results=1)
    
    if not papers:
        print("❌ Failed to fetch paper")
        return
    
    paper = papers[0]
    print(f"✓ Fetched: {paper.title}")
    print(f"  Authors: {', '.join(paper.authors[:3])}...")
    print(f"  PDF URL: {paper.metadata.get('pdf_url')}")
    
    # Generate author profile
    print("\n2. Generating author profile...")
    profiler = AuthorProfiler(language="Chinese")
    profile = await profiler.profile(paper)
    
    print("\n" + "=" * 80)
    print("Author Profile Result:")
    print("=" * 80)
    
    # Pretty print with emphasis on key fields
    print(f"\n📝 Name: {profile.get('name')}")
    print(f"🏛️  Affiliation: {profile.get('affiliation')}")
    print(f"📊 Confidence: {profile.get('confidence')}")
    print(f"💡 Confidence Reason: {profile.get('confidence_reason')}")
    print(f"\n📖 Short Intro:\n   {profile.get('short_intro')}")
    print(f"\n🔗 Sources ({len(profile.get('sources', []))}):")
    for i, source in enumerate(profile.get('sources', [])[:5], 1):
        print(f"   {i}. {source}")
    
    if profile.get('advisor'):
        print(f"\n👨‍🏫 Advisor: {profile.get('advisor')}")
        if profile.get('advisor_url'):
            print(f"   URL: {profile.get('advisor_url')}")
    
    print("\n" + "=" * 80)
    print("Full JSON:")
    print("=" * 80)
    print(json.dumps(profile, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    asyncio.run(main())
