#!/usr/bin/env python3
"""Quick test for Google Scholar integration"""
import asyncio
import logging

# Only show important logs
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logging.getLogger('pdfminer').setLevel(logging.WARNING)
logging.getLogger('httpx').setLevel(logging.WARNING)
logging.getLogger('httpcore').setLevel(logging.WARNING)
logging.getLogger('arxiv').setLevel(logging.WARNING)

from paperexplorer.analysis.author_profile import AuthorProfiler
from paperexplorer.fetchers.arxiv_fetcher import ArxivFetcher
import json

async def main():
    print("=" * 80)
    print("Testing Google Scholar Integration (scholarly library)")
    print("=" * 80)
    
    # Fetch paper
    print("\n[1] Fetching arXiv paper 2508.02034...")
    fetcher = ArxivFetcher()
    papers = await fetcher.search("2508.02034", max_results=1)
    
    if not papers:
        print("❌ Failed to fetch paper")
        return
    
    paper = papers[0]
    print(f"    ✓ {paper.title[:70]}...")
    print(f"    ✓ Authors: {', '.join(paper.authors[:3])}...")
    
    # Generate profile
    print("\n[2] Generating author profile with web enrichment...")
    profiler = AuthorProfiler(language="en")
    profile = await profiler.profile(paper)
    
    # Display results
    print("\n" + "=" * 80)
    print("RESULTS")
    print("=" * 80)
    print(f"📝 Name:        {profile.get('name')}")
    print(f"🏛️  Affiliation: {profile.get('affiliation')}")
    print(f"📊 Confidence:  {profile.get('confidence')}")
    print(f"💡 Reason:      {profile.get('confidence_reason')}")
    
    if profile.get('sources'):
        print(f"\n🔗 Sources ({len(profile['sources'])}):")
        for i, source in enumerate(profile['sources'][:5], 1):
            source_str = str(source)
            if 'scholar.google.com' in source_str:
                print(f"   {i}. {source_str} ⭐ [Google Scholar]")
            else:
                print(f"   {i}. {source_str[:80]}...")
    
    # Check success
    print("\n" + "=" * 80)
    scholar_found = any('scholar.google.com' in str(s) for s in profile.get('sources', []))
    high_confidence = profile.get('confidence') == 'High'
    
    if scholar_found and high_confidence:
        print("✅ SUCCESS: Google Scholar verified with High confidence!")
    elif scholar_found:
        print("✅ Google Scholar found (Confidence: {})".format(profile.get('confidence')))
    else:
        print("⚠️  No Google Scholar verification (using PDF only)")
    print("=" * 80)

if __name__ == "__main__":
    asyncio.run(main())
