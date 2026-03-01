#!/usr/bin/env python3
"""Test scholarly with a well-known author"""
import asyncio
import sys

from scholarly import scholarly

async def test_scholar_search():
    """Test if scholarly can find a known author"""
    
    print("Testing scholarly library with known authors...")
    print("=" * 80)
    
    # Test 1: Try Ka-Ho Chow (last author, likely has Scholar profile)
    print("\n[Test 1] Searching for: Ka-Ho Chow")
    try:
        search = scholarly.search_author("Ka-Ho Chow")
        results = list(search)
        print(f"   Found {len(results)} results")
        
        if results:
            author = scholarly.fill(results[0])
            print(f"   ✓ Name: {author.get('name')}")
            print(f"   ✓ Affiliation: {author.get('affiliation')}")
            print(f"   ✓ Scholar ID: {author.get('scholar_id')}")
            print(f"   ✓ Interests: {', '.join(author.get('interests', [])[:3])}")
    except Exception as e:
        print(f"   ❌ Error: {e}")
    
    # Test 2: Try Geoffrey Hinton (very famous, definitely has profile)
    print("\n[Test 2] Searching for: Geoffrey Hinton")
    try:
        search = scholarly.search_author("Geoffrey Hinton")
        results = list(search)
        print(f"   Found {len(results)} results")
        
        if results:
            author = scholarly.fill(results[0])
            print(f"   ✓ Name: {author.get('name')}")
            print(f"   ✓ Affiliation: {author.get('affiliation')}")
            print(f"   ✓ Scholar ID: {author.get('scholar_id')}")
    except Exception as e:
        print(f"   ❌ Error: {e}")
    
    # Test 3: Try Ziling Wang (first author, might not have profile)
    print("\n[Test 3] Searching for: Ziling Wang")
    try:
        search = scholarly.search_author("Ziling Wang")
        results = list(search)
        print(f"   Found {len(results)} results")
        
        if results:
            for i, author in enumerate(results[:3], 1):
                filled = scholarly.fill(author)
                print(f"   Result {i}:")
                print(f"      Name: {filled.get('name')}")
                print(f"      Affiliation: {filled.get('affiliation')}")
        else:
            print("   ℹ️  No Google Scholar profile found (likely a student without public profile)")
    except Exception as e:
        print(f"   ❌ Error: {e}")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    asyncio.run(test_scholar_search())
