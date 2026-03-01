#!/usr/bin/env python3
"""Test web enrichment with logging"""
import asyncio
# sys module no longer needed for manual path manipulation
import sys
import logging

# Enable debug logging
logging.basicConfig(level=logging.DEBUG, format='%(name)s - %(levelname)s - %(message)s')

from paperexplorer.analysis.author_profile import AuthorProfiler
from paperexplorer.fetchers.base import FetchResult
from datetime import datetime

async def main():
    paper = FetchResult(
        title="Protego: Detecting Adversarial Examples for Vision Transformers via Intrinsic Capabilities of Self-Attention",
        authors=["Ziling Wang", "Weisong Sun", "Yiwei Zhang", "Hua Ma", "Hanspeter Pfister", "Ka-Ho Chow", "Wei Chen"],
        published=datetime(2025, 8, 4),
        source="https://arxiv.org/abs/2508.02034",
        full_text="Mock content",
        metadata={}
    )
    
    profiler = AuthorProfiler(language="Chinese")
    
    # Test just the web enrichment part
    print("=" * 80)
    print("Testing _enrich_with_web method...")
    print("=" * 80)
    
    # Create a minimal profile like LLM would return
    minimal_profile = {
        "name": "Ziling Wang",
        "affiliation": "Georgia Institute of Technology",
        "short_intro": "Test intro",
    }
    
    web_info = await profiler._enrich_with_web(minimal_profile, paper)
    
    print("\n" + "=" * 80)
    print("Web Enrichment Result:")
    print("=" * 80)
    import json
    print(json.dumps(web_info, indent=2, ensure_ascii=False))
    
if __name__ == "__main__":
    asyncio.run(main())
