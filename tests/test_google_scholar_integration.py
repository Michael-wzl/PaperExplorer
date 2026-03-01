#!/usr/bin/env python3
"""
Test Google Scholar integration with detailed logging
"""

import asyncio
import logging
from pathlib import Path

# Setup detailed logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

from paperexplorer.analysis.author_profile import AuthorProfiler
from paperexplorer.fetchers.arxiv_fetcher import ArxivFetcher

async def test_scholar_integration():
    print("=" * 80)
    print("Testing Google Scholar Integration")
    print("=" * 80)
    
    # Test paper with known author
    arxiv_id = "2508.02034"
    
    print(f"\n1. Fetching paper: {arxiv_id}")
    fetcher = ArxivFetcher()
    papers = await fetcher.search(arxiv_id, max_results=1)
    
    if not papers:
        print("❌ Failed to fetch paper")
        return None
    
    paper = papers[0]
    print(f"   ✓ Title: {paper.title[:60]}...")
    print(f"   ✓ Authors: {', '.join(paper.authors[:3])}...")
    
    print("\n2. Initializing AuthorProfiler (web enrichment is enabled by default)...")
    profiler = AuthorProfiler(language="en")
    
    print("\n3. Generating profile (watch for Google Scholar queries)...")
    print("-" * 80)
    
    profile = await profiler.profile(paper)
    
    print("-" * 80)
    print("\n4. Results:")
    print(f"   📝 Name: {profile.get('name')}")
    print(f"   🏛️  Affiliation: {profile.get('affiliation')}")
    print(f"   📊 Confidence: {profile.get('confidence')}")
    print(f"   💡 Reason: {profile.get('confidence_reason')}")
    
    if profile.get('sources'):
        print(f"\n   🔗 Sources ({len(profile['sources'])}):")
        for i, source in enumerate(profile['sources'][:5], 1):
            print(f"      {i}. {source}")
    
    print("\n" + "=" * 80)
    print("Test Complete!")
    print("=" * 80)
    
    # Check if Google Scholar was used
    sources = profile.get('sources', [])
    scholar_found = any('scholar.google.com' in str(s) for s in sources)
    
    if scholar_found:
        print("✅ Google Scholar integration SUCCESSFUL")
    else:
        print("⚠️  No Google Scholar sources found (may be blocked or no profile exists)")
    
    return profile

if __name__ == "__main__":
    asyncio.run(test_scholar_integration())
