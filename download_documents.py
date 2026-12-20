#!/usr/bin/env python3
"""Download public source documents listed in sources.csv and build data/documents.csv.

Uses only the Python standard library. No AWS credentials or API keys are required.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
DEFAULT_MANIFEST = ROOT / "sources.csv"
DEFAULT_REGISTRY = ROOT / "data" / "documents.csv"
USER_AGENT = "CEU-Environmental-Disclosure-Research/1.0 (academic research; public document collection)"
TIMEOUT_SECONDS = 40

MANIFEST_FIELDS = [
    "company",
    "document_id",
    "company_group",
    "document_title",
    "reporting_period",
    "publication_date",
    "document_type",
    "source_url",
    "download_url",
    "local_filename",
    "priority",
    "notes",
]
REGISTRY_EXTRA_FIELDS = [
    "download_status",
    "resolved_url",
    "http_status",
    "file_size_bytes",
    "sha256",
    "downloaded_at_utc",
    "error",
]


class AnchorParser(HTMLParser):
    """Collect anchor hrefs and their visible text from a source landing page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.anchors: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "a":
            self._href = next((value for key, value in attrs if key.lower() == "href"), None)
            self._text = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._href:
            self.anchors.append((self._href.strip(), " ".join(self._text).strip()))
            self._href = None
            self._text = []


def fetch(url: str) -> tuple[bytes, str, int, str]:
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/pdf,text/html,*/*"})
    with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        body = response.read()
        return body, response.headers.get("Content-Type", "").lower(), response.status, response.geturl()


def looks_like_pdf(body: bytes, content_type: str) -> bool:
    return body.startswith(b"%PDF-") or "application/pdf" in content_type


def looks_like_html(body: bytes, content_type: str) -> bool:
    prefix = body[:500].lstrip().lower()
    return "text/html" in content_type or prefix.startswith(b"<!doctype html") or prefix.startswith(b"<html")


def discover_pdf_url(page_url: str, html_body: bytes) -> str | None:
    parser = AnchorParser()
    try:
        parser.feed(html_body.decode("utf-8", errors="replace"))
    except Exception:
        return None

    candidates: list[tuple[int, str]] = []
    for href, label in parser.anchors:
        absolute = urljoin(page_url, href)
        parsed = urlparse(absolute)
        if parsed.scheme not in {"http", "https"}:
            continue
        combined = f"{href} {label}".lower()
        score = 0
        if ".pdf" in parsed.path.lower() or ".pdf" in parsed.query.lower():
            score += 10
        if any(term in combined for term in ("download", "report", "sustainability", "impact")):
            score += 2
        if absolute.rstrip("/") == page_url.rstrip("/"):
            continue
        if score:
            candidates.append((score, absolute))

    if not candidates:
        return None
    candidates.sort(key=lambda item: (-item[0], item[1]))
    # Prefer a URL explicitly ending in/containing .pdf. Only auto-select a non-.pdf
    # URL when there is exactly one plausible report/download candidate.
    pdf_candidates = [url for score, url in candidates if ".pdf" in urlparse(url).path.lower() or ".pdf" in urlparse(url).query.lower()]
    if len(pdf_candidates) == 1:
        return pdf_candidates[0]
    if len(pdf_candidates) > 1:
        return pdf_candidates[0]
    if len(candidates) == 1:
        return candidates[0][1]
    return None


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_destination(relative_path: str) -> Path:
    candidate = Path(relative_path)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise ValueError(f"local_filename must be a relative path inside the project: {relative_path}")
    destination = (ROOT / candidate).resolve()
    if ROOT.resolve() not in destination.parents and destination != ROOT.resolve():
        raise ValueError(f"local_filename escapes the project folder: {relative_path}")
    return destination


def read_manifest(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"Manifest not found: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = [field for field in MANIFEST_FIELDS if field not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"Manifest is missing required columns: {', '.join(missing)}")
        rows = list(reader)
    for index, row in enumerate(rows, start=2):
        if not row.get("company") or not row.get("source_url"):
            raise ValueError(f"Row {index} must include company and source_url")
        if row.get("document_type") not in {"pdf", "html"}:
            raise ValueError(f"Row {index}: document_type must be 'pdf' or 'html'")
        if not row.get("local_filename"):
            raise ValueError(f"Row {index}: local_filename is required")
    return rows


def save_registry(rows: list[dict[str, Any]], registry_path: Path) -> None:
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    fields = MANIFEST_FIELDS + REGISTRY_EXTRA_FIELDS
    with registry_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def attempt_download(row: dict[str, str], force: bool) -> dict[str, Any]:
    result: dict[str, Any] = {**row}
    result.update({field: "" for field in REGISTRY_EXTRA_FIELDS})
    destination = safe_destination(row["local_filename"])
    destination.parent.mkdir(parents=True, exist_ok=True)

    if destination.exists() and destination.stat().st_size > 0 and not force:
        existing = destination.read_bytes()
        expected_ok = row["document_type"] == "html" or looks_like_pdf(existing, "")
        if expected_ok:
            result.update(
                download_status="already_present",
                file_size_bytes=len(existing),
                sha256=sha256_bytes(existing),
            )
            return result

    requested_url = row.get("download_url", "").strip() or row["source_url"].strip()
    try:
        body, content_type, status, resolved_url = fetch(requested_url)
        result.update(http_status=status, resolved_url=resolved_url)

        if row["document_type"] == "html":
            if not looks_like_html(body, content_type):
                raise ValueError(f"Expected an HTML page, received Content-Type={content_type!r}")
        else:
            if not looks_like_pdf(body, content_type):
                if looks_like_html(body, content_type):
                    discovered = discover_pdf_url(resolved_url, body)
                    if not discovered:
                        result.update(download_status="manual_url_required", error="Landing page did not expose one unambiguous PDF download link.")
                        return result
                    body, content_type, status, resolved_url = fetch(discovered)
                    result.update(http_status=status, resolved_url=resolved_url)
                if not looks_like_pdf(body, content_type):
                    raise ValueError(f"Expected a PDF, received Content-Type={content_type!r} and no valid PDF signature.")

        destination.write_bytes(body)
        result.update(
            download_status="downloaded",
            file_size_bytes=len(body),
            sha256=sha256_bytes(body),
            downloaded_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            error="",
        )
        return result
    except HTTPError as exc:
        result.update(download_status="failed", http_status=exc.code, error=f"HTTP {exc.code}: {exc.reason}")
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        result.update(download_status="failed", error=f"{type(exc).__name__}: {exc}")
    except Exception as exc:  # Keep processing the remaining sources if an unusual site fails.
        result.update(download_status="failed", error=f"Unexpected {type(exc).__name__}: {exc}")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Download official reports and create a documents registry.")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST, help="Path to sources.csv")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY, help="Output path for documents.csv")
    parser.add_argument("--force", action="store_true", help="Download again even when a local file already exists")
    parser.add_argument("--manifest-only", action="store_true", help="Create a pending registry without attempting network downloads")
    args = parser.parse_args()

    manifest_path = args.manifest if args.manifest.is_absolute() else ROOT / args.manifest
    registry_path = args.registry if args.registry.is_absolute() else ROOT / args.registry

    try:
        sources = read_manifest(manifest_path)
    except (FileNotFoundError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.manifest_only:
        rows: list[dict[str, Any]] = []
        for source in sources:
            row: dict[str, Any] = {**source}
            row.update({field: "" for field in REGISTRY_EXTRA_FIELDS})
            row["download_status"] = "not_attempted"
            rows.append(row)
        save_registry(rows, registry_path)
        print(f"Created {registry_path.relative_to(ROOT) if ROOT in registry_path.parents else registry_path} with {len(rows)} pending source records.")
        return 0

    results: list[dict[str, Any]] = []
    for number, source in enumerate(sources, start=1):
        print(f"[{number}/{len(sources)}] {source['company']}: {source['document_title']}")
        result = attempt_download(source, force=args.force)
        results.append(result)
        print(f"    {result['download_status']}: {result.get('local_filename', '')}")
        if result.get("error"):
            print(f"    {result['error']}")
        time.sleep(0.25)

    save_registry(results, registry_path)
    counts: dict[str, int] = {}
    for row in results:
        status = str(row.get("download_status", "unknown"))
        counts[status] = counts.get(status, 0) + 1
    print("\nCollection summary:")
    for status, count in sorted(counts.items()):
        print(f"  {status}: {count}")
    print(f"Registry written to: {registry_path}")
    return 0 if all(row.get("download_status") in {"downloaded", "already_present"} for row in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
