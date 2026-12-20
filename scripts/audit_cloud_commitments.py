#!/usr/bin/env python3
"""Check commitment anchors and reported numbers in the cited PDFs."""
import argparse
import csv
import re
import shutil
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from pypdf import PdfReader
from scripts.build_cloud_comparison import ROOT, OUT, REG, AMZ, MS, MSN, GOOG, read
from scripts.validate_cloud_comparison import sha256

# Each expression identifies the target statement. Progress may be on another page.
RULES = {
    (AMZ, 7, "climate"): (r"net.zero carbon emissions", None),
    (AMZ, 14, "water"): (r"water positive", 14),
    (MS, 9, "climate", "qualitative_commitment"): (r"carbon negative", None),
    (MS, 9, "climate", "quantitative_target"): (r"more than half", None),
    (MS, 10, "renewable_electricity"): (r"100% direct renewable electricity", 6),
    (MSN, 8, "water"): (r"water positive", None),
    (MSN, 24, "water"): (r"40% reduction", 24),
    (GOOG, 74, "climate", "qualitative_commitment"): (r"net.zero emissions", None),
    (GOOG, 74, "climate", "quantitative_target"): (r"50% from a 2019 base year", None),
    (GOOG, 72, "other"): (r"24/7 carbon.free energy", 94),
    (GOOG, 78, "water"): (r"120% of the freshwater", 78),
}


def page_text(reader, page):
    return " ".join((reader.pages[page-1].extract_text() or "").split())


def contains_number(text, number):
    numbers = {Decimal(s.replace(",", "")) for s in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}
    return Decimal(number) in numbers


def audit():
    rows = read(OUT / "environmental_commitments.csv")
    docs = {r["document_id"] for r in rows}
    readers = {}
    for doc in docs:
        path = ROOT / REG[doc]["local_filename"]
        if sha256(path) != REG[doc]["sha256"]:
            raise ValueError(f"{doc}: source checksum mismatch")
        readers[doc] = PdfReader(str(path))
    results = []
    for row in rows:
        doc, page = row["document_id"], int(row["pdf_page"])
        category, kind = row["commitment_category"], row["commitment_type"]
        key = (doc, page, category, kind)
        rule = RULES.get(key) or RULES.get(key[:3])
        issues = []
        text = page_text(readers[doc], page)
        if not rule:
            issues.append("No source rule")
            progress_page = None
        else:
            anchor, progress_page = rule
            if not re.search(anchor, text, re.I):
                issues.append("Target anchor absent")
        for field in ("target_year", "baseline_year", "target_value"):
            if row[field] and not contains_number(text, row[field]):
                issues.append(f"{field} absent from target page")
        if row["progress_value"]:
            if not progress_page:
                issues.append("Progress page not specified")
            elif not contains_number(page_text(readers[doc], progress_page), row["progress_value"]):
                issues.append("Progress value absent from progress page")
        results.append(dict(commitment_id=row["commitment_id"], document_id=doc,
                            target_page=page, progress_page=progress_page or "",
                            status="REVIEW" if issues else "CONTEXT_CHECK",
                            notes="; ".join(issues) or "Target anchor and stated numeric fields found"))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replace", action="store_true")
    args = parser.parse_args()
    target = OUT / "commitment_audit.csv"
    if target.exists() and not args.replace:
        parser.error("Audit exists. Use --replace to back it up and regenerate.")
    rows = audit()
    if target.exists():
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup = ROOT / "data/backups" / f"cloud_commitment_audit_{stamp}.csv"
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, backup)
    with target.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    failures = [r for r in rows if r["status"] == "REVIEW"]
    print(f"{len(rows)-len(failures)} context checks passed, {len(failures)} need review")
    for row in failures:
        print(row)
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
