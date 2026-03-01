#!/usr/bin/env python3
"""Test the fixed web enrichment"""
import asyncio
import sys

from paperexplorer.analysis.author_profile import AuthorProfiler
from paperexplorer.fetchers.base import FetchResult
from datetime import datetime

async def main():
    # Create a mock paper
    paper = FetchResult(
        title="Protego: Detecting Adversarial Examples for Vision Transformers via Intrinsic Capabilities of Self-Attention",
        authors=["Ziling Wang", "Weisong Sun", "Yiwei Zhang", "Hua Ma", "Hanspeter Pfister", "Ka-Ho Chow", "Wei Chen"],
        published=datetime(2025, 8, 4),
        source="https://arxiv.org/abs/2508.02034",
        full_text="Mock content",
        metadata={}
    )
    
    profiler = AuthorProfiler(language="Chinese")
    
    print("=" * 80)
    print("Testing AuthorProfiler with fixed DuckDuckGo parsing...")
    print("=" * 80)
    
    profile = await profiler.profile(paper)
    
    print("\n" + "=" * 80)
    print("Profile Result:")
    print("=" * 80)
    import json
    print(json.dumps(profile, indent=2, ensure_ascii=False))
    
if __name__ == "__main__":
    asyncio.run(main())
