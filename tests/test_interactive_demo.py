#!/usr/bin/env python3
"""Simulate an interactive PaperExplorer session.

This script mimics the CLI interactive mode by calling process_input
and generate_daily_ideas programmatically and printing nicely formatted
responses, as if the user typed in the interactive prompt.
"""
import asyncio
import sys

from paperexplorer.pipeline import process_input, generate_daily_ideas

async def run_demo():
    print('=' * 80)
    print('PaperExplorer Interactive Demo')
    print('=' * 80)

    # 1) User enters an arXiv ID to analyze one paper
    user1 = '2508.02034'
    print('\n> user: ', user1)
    print('\n[assistant] Processing... (fetching, analyzing, saving)')
    res = await process_input(user1, language='en')
    print('\n' + res[:2000])  # print truncated CLI-style response

    # 2) User asks for ideas
    user2 = 'ideas'
    print('\n' + '-'*40)
    print('\n> user: ', user2)
    print('\n[assistant] Generating daily ideas...')
    ideas = await generate_daily_ideas(language='en')
    print('\n' + (ideas[:1000] if isinstance(ideas, str) else str(ideas)) )

    print('\n' + '=' * 80)
    print('Demo complete. Files and artifacts saved under output/ (see printed paths above).')
    print('=' * 80)

if __name__ == '__main__':
    asyncio.run(run_demo())
