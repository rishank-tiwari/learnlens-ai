"""PDF, JSON, and CSV curriculum extraction pipeline requiring human review."""

from __future__ import annotations

import csv
import hashlib
from io import StringIO
import json
from pathlib import Path
import re
from typing import Any

from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationAppError
from app.models.curriculum import CurriculumExtractionItem, OfficialSource


def compute_file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_learning_outcomes_from_pdf(
    pdf_path: Path,
    *,
    keyword_filter: str | None = None,
    max_pages: int | None = None,
) -> list[dict[str, Any]]:
    """Extract raw text snippets and exact 1-based page numbers from a PDF."""
    if not pdf_path.exists():
        raise ValidationAppError(f"PDF file not found: {pdf_path.name}")
    reader = PdfReader(str(pdf_path))
    findings: list[dict[str, Any]] = []
    limit = min(len(reader.pages), max_pages) if max_pages else len(reader.pages)
    kw = keyword_filter.strip().lower() if keyword_filter else None

    for idx in range(limit):
        text = (reader.pages[idx].extract_text() or "").strip()
        if not text:
            continue
        if kw and kw not in text.lower():
            continue
        # Capture bullet/line items preserving exact PDF page number
        lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines() if len(ln.strip()) > 20]
        findings.append(
            {
                "page": idx + 1,
                "char_count": len(text),
                "lines": lines,
                "preview": " ".join(lines[:4])[:500],
            }
        )
    return findings


def stage_pdf_extraction(
    db: Session,
    pdf_path: Path,
    *,
    official_source: OfficialSource | None,
    board_code: str,
    grade_number: int,
    subject_code: str,
    academic_year: str = "2026-2027",
    keyword_filter: str | None = None,
    max_pages: int = 120,
) -> list[CurriculumExtractionItem]:
    """Queue extracted PDF lines as pending_review items (never auto-verified)."""
    pages = extract_learning_outcomes_from_pdf(
        pdf_path, keyword_filter=keyword_filter, max_pages=max_pages
    )
    staged: list[CurriculumExtractionItem] = []
    for pinfo in pages:
        item = CurriculumExtractionItem(
            official_source_id=official_source.id if official_source else None,
            board_code=board_code.strip().upper(),
            grade_number=grade_number,
            subject_code=subject_code.strip().upper(),
            academic_year=academic_year,
            source_document=pdf_path.name,
            page_references=f"p. {pinfo['page']}",
            raw_excerpt=pinfo["preview"],
            extraction_method="pdf_text",
            needs_human_review=True,
            review_status="pending_review",
        )
        db.add(item)
        staged.append(item)
    if official_source and pdf_path.exists():
        official_source.sha256_checksum = compute_file_sha256(pdf_path)
    db.commit()
    for s in staged:
        db.refresh(s)
    return staged


def stage_json_or_csv_extraction(
    db: Session,
    *,
    source_format: str,
    content_text: str,
    board_code: str,
    grade_number: int,
    subject_code: str,
    source_document: str,
    academic_year: str = "2026-2027",
    official_source_id: str | None = None,
) -> list[CurriculumExtractionItem]:
    """Stage structured JSON or CSV extraction rows for mandatory human review."""
    rows: list[dict[str, Any]] = []
    if source_format == "csv":
        for r in csv.DictReader(StringIO(content_text.strip())):
            rows.append(dict(r))
    elif source_format == "json":
        parsed = json.loads(content_text)
        rows = parsed if isinstance(parsed, list) else parsed.get("items", [])
    else:
        raise ValidationAppError("Unsupported extraction format. Use 'pdf', 'json', or 'csv'.")

    staged: list[CurriculumExtractionItem] = []
    for r in rows:
        item = CurriculumExtractionItem(
            official_source_id=official_source_id,
            board_code=str(r.get("board_code") or board_code).strip().upper(),
            grade_number=int(r.get("grade_number") or grade_number),
            subject_code=str(r.get("subject_code") or subject_code).strip().upper(),
            chapter_number=int(r["chapter_number"]) if str(r.get("chapter_number") or "").isdigit() else None,
            chapter_name=(r.get("chapter_name") or None),
            topic_name=(r.get("topic_name") or None),
            learning_outcome_code=(r.get("learning_outcome_code") or None),
            learning_outcome_text=(r.get("learning_outcome_text") or None),
            skill_name=(r.get("skill_name") or None),
            academic_year=str(r.get("academic_year") or academic_year),
            source_document=str(r.get("source_document") or source_document),
            page_references=(r.get("page_references") or None),
            raw_excerpt=str(r.get("raw_excerpt") or r.get("learning_outcome_text") or "")[:500] or None,
            extraction_method=source_format,
            needs_human_review=True,
            review_status="pending_review",
        )
        db.add(item)
        staged.append(item)
    db.commit()
    for s in staged:
        db.refresh(s)
    return staged
