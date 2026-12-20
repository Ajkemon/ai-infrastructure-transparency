#!/usr/bin/env python3
"""Validate collected source files and map relevant PDF pages.

Reads data/documents.csv, checks each local file against its recorded size and
SHA-256 checksum, validates PDF signatures, and (for PDFs) uses pypdf to count
pages and locate pages containing sustainability-related terms.

Install/run without changing the project's dependency files:
    uv run --with pypdf python inspect_documents.py
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DEFAULT_REGISTRY = ROOT / "data" / "documents.csv"
DEFAULT_OUTPUT = ROOT / "data" / "processed" / "document_inventory.csv"

# Page-level search aids only. A hit is not proof that the page contains a
# comparable metric; values and reporting boundaries still require review.
KEYWORDS: dict[str, re.Pattern[str]] = {
    "electricity_energy": re.compile(
        r"\belectricity\b|\benergy consumption\b|\bpower consumption\b|\benergy use\b",
        re.IGNORECASE,
    ),
    "emissions_scopes": re.compile(
        r"\bscope\s*[123]\b|\bgreenhouse gas(?:es)?\b|\bGHG emissions\b|\bCO2e\b",
        re.IGNORECASE,
    ),
    "water": re.compile(
        r"\bwater\b|\bWUE\b|\bwater usage effectiveness\b",
        re.IGNORECASE,
    ),
    "efficiency_PUE": re.compile(
        r"\bPUE\b|\bpower usage effectiveness\b|\bWUE\b",
        re.IGNORECASE,
    ),
    "data_centres": re.compile(r"data[\s-]?cent(?:er|re)s?", re.IGNORECASE),
    "AI_compute": re.compile(
        r"\bartificial intelligence\b|\bAI workloads?\b|\bcompute\b|\bGPU\b",
        re.IGNORECASE,
    ),
    "targets_commitments": re.compile(
        r"\bnet[\s-]?zero\b|\bcarbon neutral(?:ity)?\b|\brenewable electricity\b|\brenewable energy\b|\btarget year\b",
        re.IGNORECASE,
    ),
}

OUTPUT_EXTRA_FIELDS = [
    "file_exists",
    "actual_file_size_bytes",
    "file_size_matches_registry",
    "actual_sha256",
    "sha256_matches_registry",
    "signature_valid",
    "inspection_status",
    "pdf_page_count",
    "pdf_pages_with_text",
    "pdf_pages_without_text",
    "pdf_metadata_title",
    "pdf_metadata_author",
    "keyword_pages",
    "inspection_error",
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_local_path(value: str) -> Path:
    relative = Path(value)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"Unsafe local_filename path: {value}")
    path = (ROOT / relative).resolve()
    if ROOT.resolve() not in path.parents:
        raise ValueError(f"local_filename points outside the project: {value}")
    return path


def inspect_pdf(path: Path, row: dict[str, str]) -> dict[str, Any]:
    result: dict[str, Any] = {field: "" for field in OUTPUT_EXTRA_FIELDS}
    result["file_exists"] = "yes"
    size = path.stat().st_size
    result["actual_file_size_bytes"] = size
    result["file_size_matches_registry"] = (
        "yes" if str(size) == str(row.get("file_size_bytes", "")).strip() else "no"
    )
    digest = sha256_file(path)
    result["actual_sha256"] = digest
    expected_digest = row.get("sha256", "").strip().lower()
    result["sha256_matches_registry"] = "yes" if expected_digest and digest == expected_digest else "no"

    with path.open("rb") as handle:
        signature = handle.read(8)
    valid_signature = signature.startswith(b"%PDF-")
    result["signature_valid"] = "yes" if valid_signature else "no"
    if not valid_signature:
        result["inspection_status"] = "invalid_pdf_signature"
        result["inspection_error"] = f"Expected %PDF- signature; found {signature!r}"
        return result

    try:
        from pypdf import PdfReader  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "pypdf is not installed. Run: uv run --with pypdf python inspect_documents.py"
        ) from exc

    try:
        reader = PdfReader(str(path), strict=False)
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:  # encrypted PDFs may have no empty-password access
                result["inspection_status"] = "encrypted_pdf"
                result["inspection_error"] = str(exc)
                return result

        page_count = len(reader.pages)
        pages_with_text = 0
        pages_without_text = 0
        keyword_matches: dict[str, list[int]] = {key: [] for key in KEYWORDS}

        for page_number, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if text.strip():
                pages_with_text += 1
            else:
                pages_without_text += 1
            for key, pattern in KEYWORDS.items():
                if pattern.search(text):
                    keyword_matches[key].append(page_number)

        metadata = reader.metadata
        result.update(
            inspection_status="ok",
            pdf_page_count=page_count,
            pdf_pages_with_text=pages_with_text,
            pdf_pages_without_text=pages_without_text,
            pdf_metadata_title=(str(metadata.title) if metadata and metadata.title else ""),
            pdf_metadata_author=(str(metadata.author) if metadata and metadata.author else ""),
            keyword_pages="; ".join(
                f"{key}={','.join(map(str, pages))}"
                for key, pages in keyword_matches.items()
                if pages
            ),
        )
    except Exception as exc:
        result["inspection_status"] = "pdf_parse_failed"
        result["inspection_error"] = f"{type(exc).__name__}: {exc}"

    return result


def inspect_html(path: Path, row: dict[str, str]) -> dict[str, Any]:
    result: dict[str, Any] = {field: "" for field in OUTPUT_EXTRA_FIELDS}
    result["file_exists"] = "yes"
    size = path.stat().st_size
    result["actual_file_size_bytes"] = size
    result["file_size_matches_registry"] = (
        "yes" if str(size) == str(row.get("file_size_bytes", "")).strip() else "no"
    )
    digest = sha256_file(path)
    result["actual_sha256"] = digest
    expected_digest = row.get("sha256", "").strip().lower()
    result["sha256_matches_registry"] = "yes" if expected_digest and digest == expected_digest else "no"
    prefix = path.read_bytes()[:1000].lstrip().lower()
    result["signature_valid"] = "yes" if (
        prefix.startswith(b"<!doctype html") or prefix.startswith(b"<html") or b"<html" in prefix
    ) else "no"
    result["inspection_status"] = "ok" if result["signature_valid"] == "yes" else "unexpected_html_content"
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate downloaded documents and find relevant pages.")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    registry_path = args.registry if args.registry.is_absolute() else ROOT / args.registry
    output_path = args.output if args.output.is_absolute() else ROOT / args.output
    if not registry_path.exists():
        print(f"ERROR: registry not found: {registry_path}", file=sys.stderr)
        return 2

    with registry_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        input_fields = reader.fieldnames or []
        rows = list(reader)

    if not rows:
        print("The registry has no document rows.", file=sys.stderr)
        return 2
    if "local_filename" not in input_fields:
        print("ERROR: registry is missing local_filename column.", file=sys.stderr)
        return 2

    output_rows: list[dict[str, Any]] = []
    missing_count = 0
    invalid_count = 0
    mismatch_count = 0

    for index, row in enumerate(rows, start=1):
        print(f"[{index}/{len(rows)}] {row.get('company', '')}: {row.get('document_title', '')}")
        try:
            path = safe_local_path(row.get("local_filename", ""))
            if not path.is_file():
                extra = {field: "" for field in OUTPUT_EXTRA_FIELDS}
                extra.update(file_exists="no", inspection_status="file_missing")
                missing_count += 1
            elif row.get("document_type", "").lower() == "pdf":
                extra = inspect_pdf(path, row)
            elif row.get("document_type", "").lower() == "html":
                extra = inspect_html(path, row)
            else:
                extra = {field: "" for field in OUTPUT_EXTRA_FIELDS}
                extra.update(file_exists="yes", inspection_status="unknown_document_type")

            if extra.get("inspection_status") not in {"ok"}:
                invalid_count += 1
            if extra.get("file_size_matches_registry") == "no" or extra.get("sha256_matches_registry") == "no":
                mismatch_count += 1
            output_rows.append({**row, **extra})
            print(f"    {extra.get('inspection_status')}; pages={extra.get('pdf_page_count', '')}")
        except Exception as exc:
            extra = {field: "" for field in OUTPUT_EXTRA_FIELDS}
            extra.update(file_exists="unknown", inspection_status="inspection_error", inspection_error=f"{type(exc).__name__}: {exc}")
            output_rows.append({**row, **extra})
            invalid_count += 1
            print(f"    ERROR: {extra['inspection_error']}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_fields = input_fields + [field for field in OUTPUT_EXTRA_FIELDS if field not in input_fields]
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=output_fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(output_rows)

    print("\nInspection summary:")
    print(f"  Documents in registry: {len(rows)}")
    print(f"  Missing local files: {missing_count}")
    print(f"  Non-OK inspection statuses: {invalid_count}")
    print(f"  Size/checksum mismatches: {mismatch_count}")
    print(f"  Inventory written to: {output_path}")
    return 0 if missing_count == 0 and invalid_count == 0 and mismatch_count == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
