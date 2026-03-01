"""
Author profiling – generate a short introduction for the paper's first author
and describe relationships to co-authors.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from paperexplorer.analysis.prompts import AUTHOR_PROMPT, AUTHOR_SYSTEM
from paperexplorer.config import get_settings
from paperexplorer.fetchers.base import FetchResult
from paperexplorer.llm import get_llm
from paperexplorer.utils.affiliation_extractor import extract_primary_affiliation
import httpx
import re
from pathlib import Path
from paperexplorer.fetchers.document import DocumentParser

logger = logging.getLogger(__name__)

try:
    from scholarly import scholarly
    SCHOLARLY_AVAILABLE = True
except ImportError:
    SCHOLARLY_AVAILABLE = False
    logger.warning("scholarly library not available. Install with: pip install scholarly")


class AuthorProfiler:
    """Generate an author profile for the first author of a paper."""

    def __init__(self, language: str | None = None):
        self.llm = get_llm()
        self.language = language or get_settings().output.language
        # whether to perform web enrichment (search for CV / affiliations)
        self.enrich_with_web = True

    async def profile(self, paper: FetchResult) -> dict[str, Any]:
        """Return a parsed JSON object with author profile information.

        If no authors are available, returns an empty dict.
        """
        if not paper.authors:
            return {}

        first = paper.authors[0]
        
        # Step 1: Ensure we have a local PDF to extract affiliation from
        pdf_path = paper.local_path
        
        # If no local_path, try to download PDF for arXiv papers
        if not pdf_path and paper.source_type.value == "arxiv":
            pdf_url = paper.metadata.get("pdf_url")
            if pdf_url:
                logger.debug("Downloading arXiv PDF from: %s", pdf_url)
                pdf_path = await self._download_arxiv_pdf(pdf_url, paper)
        
        # Step 2: Try to extract affiliation from PDF if available
        pdf_affiliation: str | None = None
        if pdf_path and pdf_path.exists():
            logger.debug("Extracting affiliation from PDF: %s", pdf_path)
            # Pass author names to help matching
            pdf_affiliation = extract_primary_affiliation(pdf_path, paper.authors)
            if pdf_affiliation:
                logger.info("Found affiliation from PDF: %s", pdf_affiliation)
        
        # Step 2: Build prompt with affiliation constraint if available
        system = AUTHOR_SYSTEM.format(language=self.language)
        
        if pdf_affiliation:
            affiliation_constraint = f"- **First Author Affiliation (from paper PDF)**: {pdf_affiliation}"
            affiliation_instruction = f"IMPORTANT: The author's affiliation MUST be '{pdf_affiliation}' as stated in the paper. If your training data conflicts with this, TRUST THE PAPER."
        else:
            affiliation_constraint = ""
            affiliation_instruction = ""
        
        prompt = AUTHOR_PROMPT.format(
            title=paper.title,
            authors=", ".join(paper.authors),
            affiliation_constraint=affiliation_constraint,
            affiliation_instruction=affiliation_instruction
        )

        logger.info("Generating author profile for: %s", first)
        text = await self.llm.ask(prompt, system=system)

        # Try to parse JSON; be forgiving if model returns additional text
        try:
            # Find first JSON object in text
            start = text.find("{")
            end = text.rfind("}")
            if start != -1 and end != -1:
                j = json.loads(text[start : end + 1])
            else:
                j = json.loads(text)
        except Exception as e:
            logger.warning("Failed to parse author profile JSON: %s; raw: %s", e, text[:200])
            # fallback: return minimal structure
            j = {
                "name": first,
                "affiliation": pdf_affiliation or paper.metadata.get("affiliation", "Unknown"),
                "short_intro": f"No reliable bio found for {first}.",
                "research_areas": [],
                "notable_works": [],
                "collaborations": [],
                "confidence": "Low",
                "sources": ["PDF" if pdf_affiliation else "unknown"],
            }

        # Ensure name present
        if "name" not in j or not j.get("name"):
            j["name"] = first

        # Attempt to enrich by web lookups to disambiguate and find CV if possible
        try:
            if self.enrich_with_web:
                web_info = await self._enrich_with_web(j, paper)
            else:
                web_info = None
            # merge web_info into j
            if web_info:
                # merge fields
                old_affiliation = j.get("affiliation", "")
                web_affiliation = web_info.get("affiliation", "")
                
                # Prioritize PDF affiliation over web if we have it
                if pdf_affiliation:
                    # Keep PDF affiliation, but log if web differs
                    if web_affiliation and web_affiliation != pdf_affiliation:
                        logger.info(
                            "Web affiliation (%s) differs from PDF (%s). Using PDF.",
                            web_affiliation, pdf_affiliation
                        )
                    j["affiliation"] = pdf_affiliation
                elif web_affiliation:
                    # No PDF affiliation, use web
                    j["affiliation"] = web_affiliation
                    if old_affiliation and web_affiliation != old_affiliation:
                        logger.warning(
                            "Web enrichment found different affiliation: %s (was: %s). "
                            "LLM-generated bio may contain outdated information.",
                            web_affiliation, old_affiliation
                        )
                        # Try to replace old affiliation in short_intro with new one
                        if "short_intro" in j and old_affiliation in j["short_intro"]:
                            j["short_intro"] = j["short_intro"].replace(old_affiliation, web_affiliation)
                
                if web_info.get("sources"):
                    existing = j.get("sources", []) or []
                    # prepend web sources
                    j["sources"] = list(dict.fromkeys(web_info["sources"] + existing))
                # advisor info
                if web_info.get("advisor"):
                    j["advisor"] = web_info.get("advisor")
                if web_info.get("advisor_url"):
                    j["advisor_url"] = web_info.get("advisor_url")
        except Exception as e:
            logger.debug("Web enrichment failed: %s", e)
            web_info = None
        
        # If web_info provided CV links, attempt to download & extract structured info
        cv_info = None
        try:
            # Priority 1: Check if we found a direct CV URL
            cv_sources = []
            if web_info and web_info.get('cv_url'):
                cv_sources.append(web_info['cv_url'])
                logger.info(f"Found direct CV URL: {web_info['cv_url']}")
            
            # Priority 2: Check all sources for potential CV links
            if web_info and web_info.get('sources'):
                cv_sources.extend(web_info.get('sources', []))
            
            if cv_sources:
                cv_info = await self._download_and_extract_cv(cv_sources, paper)
                if cv_info:
                    if cv_info.get('cv_path'):
                        j.setdefault('sources', [])
                        # ensure local path included
                        j['sources'].insert(0, cv_info['cv_path'])
                    if cv_info.get('education'):
                        j['education'] = cv_info['education']
                    if cv_info.get('positions'):
                        j['positions'] = cv_info['positions']
        except Exception as e:
            logger.debug("CV download/extract failed: %s", e)
            cv_info = None
        
        # Step 3: Calculate confidence level based on available evidence
        # Check if web_info comes from Google Scholar
        is_scholar_verified = bool(
            web_info 
            and web_info.get("source_type") == "google_scholar"
            and web_info.get("affiliation")
        )
        scholar_affiliation = web_info.get("affiliation") if is_scholar_verified else None
        
        confidence = self._calculate_confidence(
            has_pdf_affiliation=bool(pdf_affiliation),
            has_web_validation=bool(web_info and web_info.get("sources")),
            has_cv=bool(cv_info and cv_info.get("cv_path")),
            pdf_matches_web=(
                pdf_affiliation and web_info and web_info.get("affiliation") 
                and (
                    pdf_affiliation.lower() in web_info.get("affiliation", "").lower()
                    or web_info.get("affiliation", "").lower() in pdf_affiliation.lower()
                )
            ) if pdf_affiliation and web_info else False,
            is_scholar_verified=is_scholar_verified
        )
        j["confidence"] = confidence
        j["confidence_reason"] = self._get_confidence_reason(
            has_pdf_affiliation=bool(pdf_affiliation),
            has_web_validation=bool(web_info and web_info.get("sources")),
            has_cv=bool(cv_info and cv_info.get("cv_path")),
            is_scholar_verified=is_scholar_verified,
            scholar_affiliation=scholar_affiliation,
            pdf_affiliation=pdf_affiliation
        )

        return j
    
    def _calculate_confidence(
        self,
        has_pdf_affiliation: bool,
        has_web_validation: bool,
        has_cv: bool,
        pdf_matches_web: bool,
        is_scholar_verified: bool = False
    ) -> str:
        """
        Calculate confidence level based on available evidence.
        
        Confidence levels:
        - High: PDF affiliation + Google Scholar confirms it, or has CV
        - Medium: PDF affiliation only, or web validation only
        - Low: No PDF, no web validation (LLM guess only)
        
        Args:
            has_pdf_affiliation: Affiliation extracted from paper PDF
            has_web_validation: Found affiliation via web search
            has_cv: Found author's CV online
            pdf_matches_web: PDF affiliation matches web search results
            is_scholar_verified: Affiliation verified via Google Scholar (most reliable)
        """
        # Google Scholar verification is highest priority
        if is_scholar_verified and has_pdf_affiliation:
            return "High"  # Scholar + PDF = gold standard
        # If we found a CV (downloaded & parsed), treat it as High confidence
        elif has_cv:
            return "High"
        elif is_scholar_verified or (has_pdf_affiliation and has_cv):
            return "High"  # Scholar alone or PDF+CV
        elif has_pdf_affiliation and has_web_validation:
            if pdf_matches_web:
                return "High"  # PDF and web agree
            else:
                return "Medium"  # PDF and web disagree
        elif has_pdf_affiliation:
            return "Medium"  # Only PDF, no web validation
        elif has_web_validation or has_cv:
            return "Medium"  # Only web/CV, no PDF
        else:
            return "Low"  # No external evidence, LLM only
    
    def _get_confidence_reason(
        self,
        has_pdf_affiliation: bool,
        has_web_validation: bool,
        has_cv: bool,
        is_scholar_verified: bool = False,
        scholar_affiliation: str | None = None,
        pdf_affiliation: str | None = None
    ) -> str:
        """Generate human-readable explanation for confidence level."""
        reasons = []
        
        # Prioritize Google Scholar info
        if is_scholar_verified:
            reasons.append(f"verified by Google Scholar")
            if scholar_affiliation and pdf_affiliation:
                if scholar_affiliation.lower() in pdf_affiliation.lower() or pdf_affiliation.lower() in scholar_affiliation.lower():
                    reasons.append("matches paper PDF affiliation")
                else:
                    reasons.append(f"(Scholar: {scholar_affiliation}, PDF: {pdf_affiliation})")
        
        if has_pdf_affiliation and not is_scholar_verified:
            reasons.append("affiliation extracted from paper PDF")
        
        if has_web_validation and not is_scholar_verified:
            reasons.append("validated by web search")
        
        if has_cv:
            reasons.append("CV downloaded and parsed")
        
        if not reasons:
            return "No external validation (LLM inference only)"
        
        return "; ".join(reasons)

    async def _enrich_with_web(self, profile: dict[str, Any], paper: FetchResult) -> dict[str, Any] | None:
        """Try to disambiguate author by searching web for co-author affiliations and CV links.

        Returns a dict with possible keys: affiliation, sources (list of URLs), confidence
        """
        first = profile.get("name")
        coauthors = [a for a in paper.authors if a != first]

        # Priority 0: Try scholarly library first (most reliable, direct API access)
        if SCHOLARLY_AVAILABLE:
            scholar_info = await self._search_google_scholar_direct(first, coauthors, paper)
            if scholar_info and scholar_info.get("affiliation"):
                logger.info(f"✓ Found affiliation via scholarly: {scholar_info['affiliation']}")
                return scholar_info
        
        # Priority 1: Try Google general search (advisor + institution + author)
        # Get PDF affiliation if available to use as context
        pdf_affiliation = profile.get("affiliation") if "University" in profile.get("affiliation", "") else None
        google_info = await self._search_google_general(first, coauthors, pdf_affiliation)
        if google_info and google_info.get("affiliation"):
            logger.info(f"✓ Found affiliation via Google search: {google_info['affiliation']}")
            return google_info
        
        # Priority 1.5: Dedicated CV search (higher priority for first author)
        cv_info = await self._search_for_cv(first, coauthors, pdf_affiliation)
        if cv_info and cv_info.get("cv_url"):
            logger.info(f"✓ Found CV for first author: {cv_info['cv_url']}")
            # If we found a CV, try to enrich it further (e.g., find advisor) before returning.
            # The CV will be downloaded and parsed later, but advisor info may be present on
            # related pages (advisor pages) and is useful to capture.
            try:
                if coauthors and not cv_info.get("advisor"):
                    # Perform a targeted advisor-focused search for the first coauthor
                    advisor_query = f'"{coauthors[0]}" advisor "{first}"'
                    try:
                        # Use lightweight browser-like headers for targeted search
                        _headers = {
                            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                        }
                        urls = await self._search_duckduckgo(advisor_query, headers=_headers)
                    except Exception:
                        urls = []

                    for url, snippet in (urls or [])[:5]:
                        if any(word in snippet.lower() for word in ("advisor", "supervisor", "supervised by", "phd advisor", "advisor to")):
                            # if snippet mentions the coauthor name, treat them as advisor
                            for c in coauthors[:3]:
                                if c.split()[0] in snippet or c in snippet:
                                    cv_info["advisor"] = c
                                    cv_info["advisor_url"] = url
                                    # ensure url included in sources
                                    srcs = cv_info.get("sources", [])
                                    if url not in srcs:
                                        srcs.insert(0, url)
                                        cv_info["sources"] = srcs
                                    break
                        if cv_info.get("advisor"):
                            break
            except Exception:
                # Non-fatal; continue and return cv_info even if advisor search failed
                pass

            # Return CV info even if no affiliation found in snippet
            # The CV will be downloaded and parsed later
            return cv_info

        # Priority 2: Fallback to DuckDuckGo scraping (less reliable)
        # Build queries: prioritize academic sources
        queries = []
        
        # University homepage / academic profile
        queries.append(f'"{first}" university homepage OR profile OR faculty')
        
        # Advisor-focused queries (limited to avoid rate limiting)
        if coauthors:
            queries.append(f'"{coauthors[0]}" advisor "{first}"')
        
        # CV search (academic domains only)
        queries.append(f'"{first}" CV OR curriculum vitae site:.edu')

        found_sources: list[str] = []
        found_aff: str | None = None
        advisor_name: str | None = None
        advisor_url: str | None = None

        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }

        for i, q in enumerate(queries):
            # Add delay between requests to avoid rate limiting (except first query)
            if i > 0:
                import asyncio
                await asyncio.sleep(2.0)  # 2 second delay
                
            try:
                urls = await self._search_duckduckgo(q, headers=headers)
            except Exception as e:
                logger.debug("Search failed for query '%s': %s", q, e)
                urls = []
            
            if not urls:
                continue  # Skip to next query if this one failed

            # Scan urls for pdf (cv) or affiliation hints
            for url, snippet in urls[:5]:  # Limit to first 5 results per query
                # Special handling for Google Scholar profile pages (high priority)
                if "scholar.google.com" in url and "/citations?user=" in url:
                    try:
                        # Extract affiliation from Google Scholar profile
                        scholar_info = await self._extract_scholar_profile(url, headers=headers)
                        if scholar_info and scholar_info.get("affiliation"):
                            found_aff = scholar_info["affiliation"]
                            found_sources.append(url)
                            logger.info(f"✓ Found Google Scholar affiliation: {found_aff}")
                            # Google Scholar is high-priority, return immediately
                            return {
                                "affiliation": found_aff,
                                "sources": [url],
                                "source_type": "google_scholar",
                                "confidence": "high"
                            }
                    except Exception as e:
                        logger.debug(f"Failed to extract Scholar profile from {url}: {e}")
                
                # prefer pdf cv links
                if url.lower().endswith(".pdf") and ("cv" in url.lower() or "vita" in url.lower() or "curriculum" in snippet.lower()):
                    found_sources.append(url)
                # look for affiliation keywords in snippet
                m = re.search(r"([A-Z][A-Za-z\s&\-]+University|Institute|Laboratory|College|School)", snippet)
                if m and not found_aff:
                    found_aff = m.group(0).strip()
                # detect advisor indications: if snippet mentions 'advisor' or 'supervisor', capture advisor
                if any(word in snippet.lower() for word in ("advisor", "supervisor", "supervised by", "phd advisor", "advisor to")):
                    # try to find a coauthor name in snippet to identify advisor
                    for c in coauthors[:3]:
                        if c.split()[0] in snippet or c in snippet:
                            advisor_name = c
                            advisor_url = url
                            found_sources.append(url)
                # detect faculty pages listing lab members (lab page may mention first author's name)
                if any(word in snippet.lower() for word in ("lab", "group", "members", "students", "researchers")):
                    # if first name appears on that page snippet, consider it supporting evidence
                    if first.split()[0] in snippet or first in snippet:
                        found_sources.append(url)
                # if snippet contains both first and coauthor names, prefer that url
                if any(c in snippet for c in coauthors[:3]):
                    found_sources.append(url)

            # early exit if we found convincing CV
            if found_sources and any(s.lower().endswith('.pdf') for s in found_sources):
                break

        if not found_aff and not found_sources and not advisor_name:
            return None

        confidence = "Medium"
        if any(s.lower().endswith('.pdf') for s in found_sources):
            confidence = "High"

        result = {"affiliation": found_aff, "sources": found_sources, "confidence": confidence}
        if advisor_name:
            result["advisor"] = advisor_name
            result["advisor_url"] = advisor_url
        return result

    async def _download_and_extract_cv(self, sources: list[str], paper: FetchResult) -> dict[str, Any]:
        """Download first available CV (pdf/html) and extract education/position information."""
        if not sources:
            return {}

        out: dict[str, Any] = {"cv_path": None, "education": [], "positions": []}
        headers = {"User-Agent": "PaperExplorerBot/1.0 (+https://github.com)"}

        for s in sources:
            try:
                async with httpx.AsyncClient(timeout=20.0, headers=headers) as client:
                    r = await client.get(s)
                    if r.status_code != 200:
                        continue
                    content_type = r.headers.get("content-type", "")
                    # Save to paper directory
                    paper_dir = Path.cwd() / "output" / "papers" / f"{paper.published.strftime('%Y-%m-%d') if paper.published else 'unknown'}_{paper.short_id or paper.title[:40]}"
                    paper_dir.mkdir(parents=True, exist_ok=True)
                    if s.lower().endswith('.pdf') or 'pdf' in content_type.lower():
                        fp = paper_dir / "first_author_cv.pdf"
                        fp.write_bytes(r.content)
                        out['cv_path'] = str(fp)
                        text = DocumentParser._parse_pdf(fp)
                    else:
                        # Save HTML/text
                        fp = paper_dir / "first_author_cv.html"
                        fp.write_text(r.text, encoding='utf-8')
                        out['cv_path'] = str(fp)
                        text = fp.read_text(encoding='utf-8')

                # Extract education lines (simple heuristic)
                edu = []
                pos = []
                # Look for typical education patterns
                for m in re.finditer(r"(Ph\.?D\.?|PhD|MSc|BSc|Bachelor|Master)[^\n,.]{0,80}" , text, re.I):
                    snippet = text[m.start():m.start()+200].replace('\n',' ').strip()
                    edu.append(snippet)
                # Look for position patterns
                for m in re.finditer(r"(Professor|Assistant Professor|Associate Professor|Postdoc|Postdoctoral|Researcher|Lecturer|Engineer|Staff Scientist)[^\n,.]{0,80}", text, re.I):
                    snippet = text[m.start():m.start()+200].replace('\n',' ').strip()
                    pos.append(snippet)

                # Deduplicate
                out['education'] = list(dict.fromkeys(edu))
                out['positions'] = list(dict.fromkeys(pos))
                # If we found any info, return
                if out['education'] or out['positions']:
                    return out
            except Exception as e:
                logger.debug("Failed to download/extract CV from %s: %s", s, e)

        return out

    async def _search_google_scholar_direct(
        self, 
        author_name: str, 
        coauthors: list[str], 
        paper: FetchResult
    ) -> dict[str, Any] | None:
        """
        Search Google Scholar directly using scholarly library.
        
        Args:
            author_name: First author name
            coauthors: List of coauthor names
            paper: Paper metadata
            
        Returns:
            Dict with affiliation, sources, source_type, confidence
        """
        try:
            import asyncio
            
            # Run scholarly search in thread pool (it's blocking)
            loop = asyncio.get_event_loop()
            
            def _search_scholar():
                """Blocking scholarly search"""
                try:
                    # Configure scholarly to be more robust
                    scholarly.set_timeout(10)  # 10 second timeout
                    scholarly.set_retries(2)   # Retry twice
                    
                    # Add delay to avoid rate limiting
                    import time
                    time.sleep(1)
                    
                    # Search for author
                    search_query = scholarly.search_author(author_name)
                    author_results = []
                    
                    # Limit to first 3 results to avoid long waits
                    for i, result in enumerate(search_query):
                        if i >= 3:
                            break
                        author_results.append(result)
                    
                    if not author_results:
                        logger.debug(f"No Google Scholar results for: {author_name}")
                        return None
                    
                    # Take first result and fill details
                    first_result = author_results[0]
                    author_info = scholarly.fill(first_result)
                    
                    affiliation = author_info.get("affiliation", "")
                    scholar_id = author_info.get("scholar_id", "")
                    
                    if not affiliation:
                        logger.debug(f"No affiliation in Scholar profile for: {author_name}")
                        return None
                    
                    # Build Scholar profile URL
                    profile_url = f"https://scholar.google.com/citations?user={scholar_id}" if scholar_id else None
                    
                    result = {
                        "affiliation": affiliation,
                        "source_type": "google_scholar",
                        "confidence": "high",
                        "sources": [profile_url] if profile_url else []
                    }
                    
                    # Add additional info if available
                    if author_info.get("email_domain"):
                        result["email_domain"] = author_info["email_domain"]
                    
                    if author_info.get("interests"):
                        result["interests"] = author_info["interests"]
                    
                    logger.info(f"✓ Found Google Scholar profile: {affiliation}")
                    return result
                    
                except StopIteration:
                    logger.debug(f"No Google Scholar results (StopIteration) for: {author_name}")
                    return None
                except Exception as e:
                    logger.debug(f"Scholarly search failed: {e}")
                    return None
            
            # Execute in thread pool to avoid blocking (with timeout)
            try:
                result = await asyncio.wait_for(
                    loop.run_in_executor(None, _search_scholar),
                    timeout=30.0  # 30 second timeout for entire operation
                )
                return result
            except asyncio.TimeoutError:
                logger.debug("Google Scholar search timed out")
                return None
            
        except Exception as e:
            logger.debug(f"Error in _search_google_scholar_direct: {e}")
            return None

    async def _search_google_general(
        self,
        author_name: str,
        coauthors: list[str],
        institution: str | None = None
    ) -> dict[str, Any] | None:
        """
        Search Google.com for author information using advisor, institution, and author name.
        
        Args:
            author_name: First author name
            coauthors: List of coauthor names (potential advisors)
            institution: Known institution from PDF
            
        Returns:
            Dict with affiliation, sources
        """
        try:
            # Build search query: "advisor name" + "institution" + "first author"
            # This is more likely to find faculty pages, lab pages, etc.
            queries = []
            
            # Query 1: Advisor + author (if we have coauthors)
            if coauthors:
                for advisor in coauthors[:2]:  # Try first 2 coauthors as potential advisors
                    queries.append(f'"{advisor}" advisor "{author_name}"')
            
            # Query 2: Institution + author + "PhD" or "student"
            if institution:
                queries.append(f'"{institution}" "{author_name}" (PhD OR student OR researcher)')
            
            # Query 3: Author + university homepage
            queries.append(f'"{author_name}" (university OR faculty) homepage')
            
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            }
            
            found_sources = []
            found_aff = None
            
            for i, query in enumerate(queries):
                if i > 0:
                    import asyncio
                    await asyncio.sleep(2.0)  # Delay between queries
                
                try:
                    # Use DuckDuckGo as fallback for general Google-style search
                    urls = await self._search_duckduckgo(query, headers=headers)
                    
                    advisor_name = None
                    advisor_url = None

                    for url, snippet in urls[:3]:
                        # Look for university/institution in snippet
                        m = re.search(r"([A-Z][A-Za-z\s&\-]+(?:University|Institute|College|Laboratory))", snippet)
                        if m and not found_aff:
                            found_aff = m.group(0).strip()
                            found_sources.append(url)
                        
                        # Look for .edu domains (academic institutions)
                        if ".edu" in url or "university" in url.lower():
                            found_sources.append(url)

                        # Detect advisor mentions in snippets and capture advisor info
                        if any(word in snippet.lower() for word in ("advisor", "supervisor", "supervised by", "phd advisor", "advisor to")):
                            for c in coauthors[:3]:
                                if c.split()[0] in snippet or c in snippet:
                                    advisor_name = c
                                    advisor_url = url
                                    # ensure url included in sources
                                    if url not in found_sources:
                                        found_sources.insert(0, url)
                                    break
                    
                    if found_aff or advisor_name:
                        # If we found an affiliation or advisor info, stop searching
                        break
                        
                except Exception as e:
                    logger.debug(f"Google general search failed for query '{query}': {e}")
                    continue
            
            if found_aff or found_sources or advisor_name:
                result = {
                    "affiliation": found_aff,
                    "sources": found_sources[:3],  # Limit to top 3
                    "source_type": "web_search"
                }
                if advisor_name:
                    result["advisor"] = advisor_name
                    result["advisor_url"] = advisor_url
                return result
            
            return None
            
        except Exception as e:
            logger.debug(f"Error in _search_google_general: {e}")
            return None

    async def _search_for_cv(
        self,
        author_name: str,
        coauthors: list[str],
        institution: str | None = None
    ) -> dict[str, Any] | None:
        """
        Dedicated CV search for first author.
        
        Args:
            author_name: First author name
            coauthors: List of coauthor names
            institution: Known institution from PDF
            
        Returns:
            Dict with cv_url, affiliation (if found), sources
        """
        try:
            # Strategy 1: Try common CV URL patterns first (faster)
            cv_url = await self._try_common_cv_patterns(author_name, institution)
            if cv_url:
                logger.info(f"✓ Found CV via common pattern: {cv_url}")
                return {
                    "cv_url": cv_url,
                    "sources": [cv_url],
                    "source_type": "cv_direct",
                    "affiliation": institution
                }
            
            # Strategy 2: Search via DuckDuckGo (if not blocked)
            # Build CV-specific search queries
            queries = []
            
            # Query 1: Author name + CV + institution (most specific)
            if institution:
                # Extract main university name (remove department)
                uni_name = institution
                if "University" in institution:
                    # Extract "University of X" or "X University"
                    uni_match = re.search(r'((?:[A-Z][a-z]+\s+)*University(?:\s+of\s+[A-Z][a-z]+)?)', institution)
                    if uni_match:
                        uni_name = uni_match.group(1)
                queries.append(f'"{author_name}" CV "{uni_name}" filetype:pdf')
                queries.append(f'"{author_name}" curriculum vitae "{uni_name}" site:.edu')
            
            # Query 2: Author name + CV on .edu domains
            queries.append(f'"{author_name}" (CV OR "curriculum vitae") site:.edu filetype:pdf')
            
            # Query 3: Author name + homepage with CV link
            queries.append(f'"{author_name}" homepage CV')
            
            # Query 4: Author name + "my CV" or "resume" (common page titles)
            queries.append(f'"{author_name}" ("my CV" OR "my resume" OR "personal page")')
            
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            }
            
            cv_url = None
            found_sources = []
            found_aff = None
            
            for i, query in enumerate(queries):
                if i > 0:
                    import asyncio
                    await asyncio.sleep(2.0)  # Delay between queries
                
                try:
                    # Use DuckDuckGo search
                    urls = await self._search_duckduckgo(query, headers=headers)
                    
                    for url, snippet in urls[:5]:  # Check top 5 results
                        # Priority 1: Direct PDF links with "cv" in URL
                        if url.lower().endswith('.pdf') and any(keyword in url.lower() for keyword in ['cv', 'resume', 'vita', 'curriculum']):
                            cv_url = url
                            found_sources.append(url)
                            logger.info(f"Found CV PDF: {url}")
                            
                            # Try to extract affiliation from snippet
                            aff_match = re.search(r"([A-Z][A-Za-z\s&\-]+(?:University|Institute|College))", snippet)
                            if aff_match:
                                found_aff = aff_match.group(0).strip()
                            
                            # Found CV, can return early
                            break
                        
                        # Priority 2: Homepage URLs that might link to CV
                        if any(keyword in url.lower() for keyword in ['homepage', 'personal', 'people', 'faculty', '~']):
                            found_sources.append(url)
                            
                            # Check if snippet mentions CV
                            if any(keyword in snippet.lower() for keyword in ['cv', 'curriculum vitae', 'resume']):
                                logger.info(f"Found potential CV link on: {url}")
                        
                        # Priority 3: .edu domain pages
                        if '.edu' in url and not cv_url:
                            found_sources.append(url)
                    
                    if cv_url:
                        break  # Found CV, stop searching
                        
                except Exception as e:
                    logger.debug(f"CV search failed for query '{query}': {e}")
                    continue
            
            if cv_url or found_sources:
                result = {
                    "sources": list(dict.fromkeys(found_sources[:5])),  # Remove duplicates, limit to 5
                    "source_type": "cv_search"
                }
                
                if cv_url:
                    result["cv_url"] = cv_url
                
                if found_aff:
                    result["affiliation"] = found_aff
                
                return result
            
            return None
            
        except Exception as e:
            logger.debug(f"Error in _search_for_cv: {e}")
            return None

    async def _try_common_cv_patterns(
        self,
        author_name: str,
        institution: str | None = None
    ) -> str | None:
        """
        Try to find CV by constructing common URL patterns.
        
        Many academics host CVs at predictable URLs like:
        - https://university.edu/~username/cv.pdf
        - https://university.edu/people/username/CV.pdf
        - https://cs.university.edu/~username/cv.pdf
        
        Args:
            author_name: First author name
            institution: Institution name from PDF
            
        Returns:
            CV URL if found, None otherwise
        """
        try:
            # Extract potential username patterns
            name_parts = author_name.lower().split()
            if len(name_parts) < 2:
                return None
            
            first_name = name_parts[0]
            last_name = name_parts[-1]
            
            # Common username patterns
            usernames = [
                f"{first_name}{last_name}",  # johndoe
                f"{first_name}.{last_name}",  # john.doe
                f"{first_name[0]}{last_name}",  # jdoe
                f"{first_name}_{last_name}",  # john_doe
                f"{last_name}",  # doe
            ]
            
            # Extract domain from institution if possible
            domains = []
            if institution:
                # Common patterns: "University of X" -> x.edu
                if "Hong Kong" in institution or "HKU" in institution:
                    domains.extend(["hku.hk", "cs.hku.hk"])
                elif "Stanford" in institution:
                    domains.extend(["stanford.edu", "cs.stanford.edu"])
                elif "MIT" in institution:
                    domains.extend(["mit.edu", "csail.mit.edu"])
                elif "Berkeley" in institution or "UC Berkeley" in institution:
                    domains.extend(["berkeley.edu", "cs.berkeley.edu"])
                elif "CMU" in institution or "Carnegie Mellon" in institution:
                    domains.extend(["cmu.edu", "cs.cmu.edu"])
                # Generic pattern: extract university name
                else:
                    # Try to extract domain from university name
                    uni_match = re.search(r'([A-Z][a-z]+)\s+University', institution)
                    if uni_match:
                        uni_name = uni_match.group(1).lower()
                        domains.append(f"{uni_name}.edu")
            
            if not domains:
                return None
            
            # Try common CV URL patterns
            cv_patterns = [
                "~{username}/cv.pdf",
                "~{username}/CV.pdf",
                "{username}/cv.pdf",
                "{username}/CV.pdf",
                "people/{username}/cv.pdf",
                "people/{username}/CV.pdf",
                "~{username}/files/cv.pdf",
                "{username}/files/CV.pdf",
            ]
            
            tested_urls = []
            async with httpx.AsyncClient(timeout=5.0, follow_redirects=True) as client:
                for domain in domains:
                    for username in usernames:
                        for pattern in cv_patterns:
                            url = f"https://{domain}/{pattern.format(username=username)}"
                            
                            # Avoid testing same URL twice
                            if url in tested_urls:
                                continue
                            tested_urls.append(url)
                            
                            try:
                                # HEAD request to check if URL exists
                                response = await client.head(url, timeout=3.0)
                                if response.status_code == 200:
                                    content_type = response.headers.get('content-type', '').lower()
                                    if 'pdf' in content_type or url.endswith('.pdf'):
                                        logger.info(f"Found CV at common pattern: {url}")
                                        return url
                            except:
                                # URL doesn't exist, continue
                                pass
                            
                            # Don't test too many URLs
                            if len(tested_urls) > 20:
                                return None
            
            return None
            
        except Exception as e:
            logger.debug(f"Error trying common CV patterns: {e}")
            return None

    async def _download_arxiv_pdf(self, pdf_url: str, paper: FetchResult) -> Path | None:
        """Download arXiv PDF and save to paper directory."""
        try:
            # Create paper directory
            paper_dir = Path.cwd() / "output" / "papers" / f"{paper.published.strftime('%Y-%m-%d') if paper.published else 'unknown'}_{paper.short_id}"
            paper_dir.mkdir(parents=True, exist_ok=True)
            
            pdf_path = paper_dir / "paper.pdf"
            
            # Check if already downloaded
            if pdf_path.exists():
                logger.debug("PDF already exists: %s", pdf_path)
                return pdf_path
            
            # Download PDF
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                logger.info("Downloading PDF from: %s", pdf_url)
                response = await client.get(pdf_url)
                response.raise_for_status()
                
                pdf_path.write_bytes(response.content)
                logger.info("PDF downloaded to: %s", pdf_path)
                return pdf_path
        except Exception as e:
            logger.warning("Failed to download arXiv PDF: %s", e)
            return None

    async def _search_duckduckgo(self, query: str, headers: dict | None = None) -> list[tuple[str, str]]:
        """Simple DuckDuckGo HTML search scraper returning list of (url, snippet)."""
        # Use the HTML endpoint
        url = "https://html.duckduckgo.com/html/"
        params = {"q": query, "kl": "us-en"}
        
        # Use realistic browser headers to avoid being blocked
        if not headers:
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.5",
                "Accept-Encoding": "gzip, deflate, br",
                "DNT": "1",
                "Connection": "keep-alive",
                "Upgrade-Insecure-Requests": "1",
                "Sec-Fetch-Dest": "document",
                "Sec-Fetch-Mode": "navigate",
                "Sec-Fetch-Site": "none",
            }
        
        async with httpx.AsyncClient(timeout=10.0, headers=headers, follow_redirects=True) as client:
            r = await client.post(url, data=params)
            text = r.text
            
            # Check if we got blocked (Lite version without results)
            if 'class="result__a"' not in text:
                logger.debug("DuckDuckGo search returned no results (possibly blocked). Query: %s", query)
                return []

        # Extract links and snippets using regex
        results: list[tuple[str, str]] = []
        # results are in <a rel="nofollow" class="result__a" href="..."> ...</a>
        for m in re.finditer(r'<a [^>]*class="result__a"[^>]*href="([^\"]+)"[^>]*>(.*?)</a>', text, re.S):
            link = m.group(1)
            title_html = m.group(2)
            # get snippet nearby - DuckDuckGo uses <a class="result__snippet" href="...">snippet text</a>
            snippet = ""
            # try to find snippet following this match
            post = text[m.end() : m.end() + 800]
            s = re.search(r'<a class="result__snippet"[^>]*>(.*?)</a>', post, re.S)
            if s:
                snippet = re.sub(r'<[^>]+>', '', s.group(1)).strip()
                from html import unescape
                snippet = unescape(snippet)
            else:
                snippet = re.sub(r'<[^>]+>', '', title_html).strip()
            results.append((link, snippet))

        return results

    async def _extract_scholar_profile(self, url: str, headers: dict | None = None) -> dict[str, str] | None:
        """Extract affiliation from Google Scholar profile page.
        
        Args:
            url: Google Scholar profile URL (e.g., https://scholar.google.com/citations?user=XXXXX)
            headers: Optional HTTP headers
            
        Returns:
            Dict with 'affiliation' key, or None if extraction fails
        """
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(url, headers=headers or {}, follow_redirects=True)
                
                if resp.status_code != 200:
                    logger.debug(f"Google Scholar returned status {resp.status_code}")
                    return None
                
                html = resp.text
                
                # Method 1: Find affiliation in <div class="gsc_prf_il"> (most reliable)
                # Example: <div class="gsc_prf_il">University of Hong Kong</div>
                aff_match = re.search(r'<div class="gsc_prf_il">([^<]+)</div>', html)
                if aff_match:
                    affiliation = aff_match.group(1).strip()
                    logger.debug(f"Extracted affiliation from Scholar: {affiliation}")
                    return {"affiliation": affiliation}
                
                # Method 2: Look for affiliation in profile section
                # Sometimes appears as: <span class="gsc_prf_il">University Name</span>
                aff_match2 = re.search(r'<span class="gsc_prf_il">([^<]+)</span>', html)
                if aff_match2:
                    affiliation = aff_match2.group(1).strip()
                    return {"affiliation": affiliation}
                
                # Method 3: Search for common academic institution keywords in profile area
                # Extract text after author name, before "Verified email"
                profile_section = re.search(
                    r'<div id="gsc_prf_i">.*?<div class="gsc_prf_il">(.*?)</div>',
                    html, re.DOTALL
                )
                if profile_section:
                    text = re.sub(r'<[^>]+>', '', profile_section.group(1)).strip()
                    # Look for university/institute keywords
                    inst_match = re.search(
                        r'((?:[A-Z][a-z]+\s+){0,3}(?:University|Institute|College|School|Laboratory)(?:\s+of\s+[A-Z][a-z]+)?)',
                        text
                    )
                    if inst_match:
                        return {"affiliation": inst_match.group(1).strip()}
                
                logger.debug("Could not extract affiliation from Google Scholar page")
                return None
                
        except Exception as e:
            logger.debug(f"Error extracting Scholar profile: {e}")
            return None
