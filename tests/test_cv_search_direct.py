#!/usr/bin/env python3
"""Test CV download with known authors"""
import asyncio
import sys

from paperexplorer.analysis.author_profile import AuthorProfiler

async def test_cv_search():
    """Test CV search functionality directly"""
    profiler = AuthorProfiler(language="en")
    
    print("=" * 80)
    print("Testing CV Search Functionality")
    print("=" * 80)
    
    # Test 1: Search for a known professor with CV
    test_cases = [
        ("Andrew Ng", "Stanford University"),
        ("Yann LeCun", "New York University"),
        ("Geoffrey Hinton", "University of Toronto"),
        ("Ziling Wang", "The University of Hong Kong"),
    ]
    
    for author_name, institution in test_cases:
        print(f"\n[Test] Searching CV for: {author_name} ({institution})")
        print("-" * 80)
        
        try:
            result = await profiler._search_for_cv(author_name, [], institution)
            
            if result:
                print(f"✓ Found results:")
                if result.get('cv_url'):
                    print(f"  CV URL: {result['cv_url']}")
                if result.get('affiliation'):
                    print(f"  Affiliation: {result['affiliation']}")
                if result.get('sources'):
                    print(f"  Sources ({len(result['sources'])}):")
                    for i, src in enumerate(result['sources'][:3], 1):
                        print(f"    {i}. {src[:80]}...")
            else:
                print("  ✗ No results found")
                
        except Exception as e:
            print(f"  ❌ Error: {e}")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    asyncio.run(test_cv_search())
