#!/usr/bin/env python3
"""Test CV search and download"""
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
from pathlib import Path

async def main():
    print("=" * 80)
    print("Testing CV Search and Download")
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
    print(f"    ✓ First author: {paper.authors[0]}")
    
    # Generate profile with CV search
    print("\n[2] Generating author profile (including CV search)...")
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
    
    # Check for CV
    cv_path = profile.get('cv_path') or (profile.get('sources', [{}])[0] if isinstance(profile.get('sources', [None])[0], dict) and 'cv_path' in profile.get('sources', [{}])[0] else None)
    
    # Look for CV in various places
    cv_found = False
    cv_location = None
    
    # Check if cv_path is in profile
    if profile.get('cv_path'):
        cv_found = True
        cv_location = profile['cv_path']
    
    # Check if any source is a CV file
    for source in profile.get('sources', []):
        source_str = str(source).lower()
        if 'cv' in source_str and ('.pdf' in source_str or 'curriculum' in source_str):
            cv_found = True
            if not cv_location:
                cv_location = str(source)
    
    # Check paper directory
    paper_dir = Path.cwd() / "output" / "papers"
    if paper_dir.exists():
        for subdir in paper_dir.iterdir():
            if subdir.is_dir():
                cv_pdf = subdir / "first_author_cv.pdf"
                cv_html = subdir / "first_author_cv.html"
                if cv_pdf.exists():
                    cv_found = True
                    cv_location = str(cv_pdf)
                    print(f"\n📄 CV Downloaded: {cv_pdf}")
                    print(f"   Size: {cv_pdf.stat().st_size / 1024:.1f} KB")
                elif cv_html.exists():
                    cv_found = True
                    cv_location = str(cv_html)
                    print(f"\n📄 CV Downloaded: {cv_html}")
                    print(f"   Size: {cv_html.stat().st_size / 1024:.1f} KB")
    
    # Education and positions
    if profile.get('education'):
        print(f"\n🎓 Education:")
        for edu in profile['education'][:3]:
            print(f"   • {edu[:80]}...")
    
    if profile.get('positions'):
        print(f"\n💼 Positions:")
        for pos in profile['positions'][:3]:
            print(f"   • {pos[:80]}...")
    
    # Sources
    if profile.get('sources'):
        print(f"\n🔗 Sources ({len(profile['sources'])}):")
        for i, source in enumerate(profile['sources'][:5], 1):
            source_str = str(source)[:100]
            if 'cv' in source_str.lower():
                print(f"   {i}. {source_str}... 📄 [CV]")
            else:
                print(f"   {i}. {source_str}...")
    
    # Summary
    print("\n" + "=" * 80)
    if cv_found:
        print(f"✅ SUCCESS: CV found and downloaded!")
        if cv_location:
            print(f"   Location: {cv_location}")
    else:
        print("⚠️  No CV found (may not be publicly available)")
        print("   Note: Many PhD students don't have public CVs yet")
    print("=" * 80)

if __name__ == "__main__":
    asyncio.run(main())
