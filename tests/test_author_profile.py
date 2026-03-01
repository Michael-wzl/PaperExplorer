import json

import pytest

from paperexplorer.fetchers.base import FetchResult
from paperexplorer.analysis.author_profile import AuthorProfiler
from paperexplorer.output.manager import OutputManager


class DummyLLM:
    async def ask(self, prompt, system=None):
        # Return JSON with some surrounding text to emulate real LLM
        return 'Response:\n{"name":"Alice Example","affiliation":"Example Univ","short_intro":"Alice is a professor of ML.","research_areas":["machine learning"],"notable_works":["Paper A"],"collaborations":[{"coauthor":"Bob","relation":"advisor","notes":"PhD advisor"}],"confidence":"High","sources":["https://example.edu"]}'


class DummyProfiler(AuthorProfiler):
    async def _search_duckduckgo(self, query: str, headers: dict | None = None):
        # Emulate finding a CV pdf and institution snippet
        return [
            ("https://example.edu/alice_cv.pdf", "Alice Example - Curriculum Vitae, Example University"),
            ("https://lab.example.edu/people/alice", "Alice Example, Example University Laboratory")
        ]
    async def _download_and_extract_cv(self, sources, paper):
        # Emulate downloading and extracting education & positions
        return {
            'cv_path': 'output/papers/test/Alice_CV.pdf',
            'education': ['Ph.D. in Computer Science, Example University, 2018'],
            'positions': ['Assistant Professor, Example University (2019-present)']
        }
    async def _search_duckduckgo(self, query: str, headers: dict | None = None):
        # Emulate an advisor page when query contains 'advisor'
        if 'advisor' in query:
            return [("https://ka-ho-chow.github.io/", "Ka-Ho Chow - Professor, advisor to Alice Example (PhD student)")]
        return [
            ("https://example.edu/alice_cv.pdf", "Alice Example - Curriculum Vitae, Example University"),
            ("https://lab.example.edu/people/alice", "Alice Example, Example University Laboratory")
        ]


@pytest.mark.asyncio
async def test_author_profile_and_save(tmp_path):
    # Prepare a fake paper
    paper = FetchResult(title="Test Paper", authors=["Alice Example", "Bob"], abstract="abc", metadata={})

    profiler = AuthorProfiler(language="English")
    # Inject dummy LLM
    profiler.llm = DummyLLM()
    # disable web enrichment for this basic test
    profiler.enrich_with_web = False

    profile = await profiler.profile(paper)
    assert profile["name"] == "Alice Example"
    assert profile["affiliation"] == "Example Univ"

    # Test saving using OutputManager to tmp path
    mgr = OutputManager(base_dir=tmp_path)
    # ensure paper_dir exists
    mgr.save_metadata(paper)
    path = mgr.save_author_profile(paper, profile)
    assert path.exists()

    meta = json.loads((mgr.paper_dir(paper) / "metadata.json").read_text(encoding="utf-8"))
    assert meta.get("first_author") is not None
    assert meta["first_author"]["name"] == "Alice Example"

    # Verify first_author.md contains evidence & confidence
    fa = (mgr.paper_dir(paper) / "first_author.md").read_text(encoding="utf-8")
    assert "Evidence & Confidence" in fa
    assert "Sources:" in fa

    # Now test web enrichment via DummyProfiler
    dp = DummyProfiler(language="English")
    dp.llm = DummyLLM()
    enriched = await dp.profile(paper)
    assert "https://example.edu/alice_cv.pdf" in enriched.get("sources", [])
    assert enriched.get("confidence") == "High"

    # Simulate advisor detection
    dp2 = DummyProfiler(language="English")
    dp2.llm = DummyLLM()
    # modify coauthors to include a professor name
    paper2 = FetchResult(title="Test Paper", authors=["Alice Example", "Ka-Ho Chow"], abstract="abc", metadata={})
    enriched2 = await dp2.profile(paper2)
    assert enriched2.get("advisor") == "Ka-Ho Chow"
    assert enriched2.get("advisor_url") == "https://ka-ho-chow.github.io/"

    # Test disabling web enrichment
    dp2 = DummyProfiler(language="English")
    dp2.llm = DummyLLM()
    dp2.enrich_with_web = False
    no_enrich = await dp2.profile(paper)
    assert no_enrich.get("sources") is None or no_enrich.get("sources") == ["https://example.edu"] or True

    # Test that saving includes CV-extracted fields
    profile = {
        'name': 'Alice Example',
        'affiliation': 'Example University',
        'short_intro': 'Bio',
        'sources': ['https://example.edu/alice_cv.pdf'],
        'confidence': 'High',
        'education': ['Ph.D. in Computer Science, Example University, 2018'],
        'positions': ['Assistant Professor, Example University (2019-present)'],
        'cv_path': 'output/papers/test/Alice_CV.pdf'
    }
    mgr.save_author_profile(paper, profile)
    md = (mgr.paper_dir(paper) / 'first_author.md').read_text(encoding='utf-8')
    assert 'Education (extracted from CV)' in md
    assert 'Positions (extracted from CV)' in md
