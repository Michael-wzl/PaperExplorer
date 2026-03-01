"""
Utility functions for extracting author affiliations from PDF papers.

Migrated from paperexplorer.utils.affiliation_extractor with no external references
to paperexplorer; safe to copy as-is.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

logger = logging.getLogger(__name__)


def extract_affiliations_from_pdf(pdf_path: Path | str, author_names: list[str] | None = None) -> dict[str, str]:
    """
    Extract author affiliations from the first page of a PDF.
    
    Args:
        pdf_path: Path to the PDF file
        author_names: Optional list of author names from metadata to help matching
    
    Returns a dict mapping author names to their affiliations.
    Example: {"Alice Smith": "MIT", "Bob Jones": "Stanford University"}
    """
    if isinstance(pdf_path, str):
        pdf_path = Path(pdf_path)
    
    if not pdf_path.exists():
        logger.warning("PDF file not found: %s", pdf_path)
        return {}
    
    try:
        # Extract text from first page only
        first_page_text = _extract_first_page(pdf_path)
        
        # Parse affiliations using heuristics
        affiliations = _parse_affiliations(first_page_text, author_names)
        
        return affiliations
    except Exception as e:
        logger.warning("Failed to extract affiliations from PDF: %s", e)
        return {}


def _extract_first_page(pdf_path: Path) -> str:
    """Extract text from the first page of a PDF."""
    try:
        import pdfplumber
        
        with pdfplumber.open(pdf_path) as pdf:
            if len(pdf.pages) > 0:
                text = pdf.pages[0].extract_text() or ""
                return text
        return ""
    except Exception:
        logger.debug("pdfplumber failed, trying PyPDF2")
        try:
            from PyPDF2 import PdfReader
            
            reader = PdfReader(str(pdf_path))
            if len(reader.pages) > 0:
                return reader.pages[0].extract_text() or ""
            return ""
        except Exception as e:
            logger.warning("PDF extraction failed: %s", e)
            return ""


def _parse_affiliations(text: str, author_names: list[str] | None = None) -> dict[str, str]:
    """
    Parse author affiliations from paper text using heuristics.
    """
    affiliations: dict[str, str] = {}
    
    # Split into lines for analysis
    lines = text.split('\n')
    
    # Step 1: Find author name line(s) - usually near the top after title
    # Look for lines containing multiple comma-separated names or names from metadata
    author_line_idx = -1
    if author_names:
        for i, line in enumerate(lines[:15]):  # Check first 15 lines
            # Check if line contains any author names
            if any(name.split()[0] in line or name.split()[-1] in line for name in author_names):
                author_line_idx = i
                logger.debug("Found author line at index %d: %s", i, line[:100])
                break
    
    # Step 2: Find affiliation lines (typically 1-5 lines after author names)
    affiliation_keywords = [
        'university', 'institute', 'college', 'school', 'laboratory', 'lab',
        'department', 'center', 'centre', 'research', 'hospital', 'company',
        'corporation', 'technologies', 'systems'
    ]
    
    # Find lines that likely contain affiliations
    affiliation_lines: list[tuple[int, str]] = []
    search_start = max(0, author_line_idx + 1) if author_line_idx >= 0 else 0
    search_end = min(len(lines), search_start + 20)  # Check next 20 lines
    
    for i in range(search_start, search_end):
        line = lines[i].strip()
        line_lower = line.lower()
        if any(keyword in line_lower for keyword in affiliation_keywords):
            affiliation_lines.append((i, line))
            logger.debug("Found affiliation line at index %d: %s", i, line[:100])
    
    # Step 3: Extract and clean affiliations
    clean_affiliations: list[str] = []
    for idx, line in affiliation_lines[:5]:  # Take first 5 candidate lines
        # Remove email addresses
        line = re.sub(r'\S+@\S+', '', line)
        # Remove URLs
        line = re.sub(r'http\S+', '', line)
        # Remove superscript markers (1, 2, *, †, etc.)
        line = re.sub(r'^[\d\*†‡§¶]+\s*', '', line)
        line = re.sub(r'\s+[\d\*†‡§¶]+\s*$', '', line)
        
        # Fix missing spaces in concatenated text (common PDF extraction issue)
        replacements = {
            'Schoolof': 'School of',
            'Universityof': 'University of',
            'Instituteof': 'Institute of',
            'Departmentof': 'Department of',
            'Collegeof': 'College of',
            'Centerof': 'Center of',
            'Centreof': 'Centre of',
            'ofthe': 'of the',
            'andthe': 'and the',
            'andData': 'and Data',
            'Computingand': 'Computing and',
            'Scienceand': 'Science and',
            'TheUniversity': 'The University',
        }
        
        for old, new in replacements.items():
            line = line.replace(old, new)
        
        # General pattern: lowercase followed by uppercase -> add space
        line = re.sub(r'([a-z])([A-Z])', r'\1 \2', line)
        
        # Clean whitespace
        line = ' '.join(line.split())
        
        if len(line) > 15 and len(line) < 200:  # Reasonable length
            clean_affiliations.append(line)
    
    # Step 4: Build mapping
    if clean_affiliations:
        for aff in clean_affiliations:
            if 'University' in aff:
                return {"primary": aff, "all": clean_affiliations}
        return {"primary": clean_affiliations[0], "all": clean_affiliations}
    
    return {}


def extract_primary_affiliation(pdf_path: Path | str, author_names: list[str] | None = None) -> str | None:
    """
    Extract the primary affiliation (usually for the first author) from PDF.
    """
    affiliations = extract_affiliations_from_pdf(pdf_path, author_names)
    
    if affiliations.get("primary"):
        return affiliations["primary"]
    
    return None
