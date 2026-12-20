#!/usr/bin/env python3
"""Index every PDF page for discovery. Requires pypdf. No network calls."""
import argparse
import csv
import shutil
from datetime import datetime, timezone
from pathlib import Path
import re

from scripts.build_cloud_comparison import ROOT, OUT, DOCS, REG
from scripts.validate_cloud_comparison import sha256

TERMS = {
    "emissions": r"\b(scope [123]|ghg|greenhouse gas|carbon footprint|emissions)\b",
    "energy": r"\b(electricity|energy|renewable|carbon.free|cfe)\b",
    "water": r"\b(water|withdrawal|replenish\w*|wue)\b",
    "efficiency": r"\b(pue|power (usage|use) effectiveness|wue)\b",
    "commitments": r"\b(targets?|ambitions?|commitments?|net.zero|carbon negative|water positive)\b",
    "methods_assurance": r"\b(methodology|methodologies|assurance|operational control|recalculation)\b",
}


def index():
    from pypdf import PdfReader
    rows = []
    for doc in DOCS:
        record = REG[doc]
        path = ROOT / record["local_filename"]
        if sha256(path) != record["sha256"]:
            raise ValueError(f"{doc}: source checksum mismatch")
        pdf = PdfReader(str(path))
        for number, page in enumerate(pdf.pages, 1):
            text = page.extract_text() or ""
            row = dict(document_id=doc, company=record["company"], pdf_page=number,
                       text_characters=len(text.strip()), text_status="text" if text.strip() else "no_text")
            row.update({name: "yes" if re.search(pattern, text, re.I) else "no"
                        for name, pattern in TERMS.items()})
            rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replace", action="store_true", help="Back up an existing index before replacing it")
    args = parser.parse_args()
    target = OUT / "source_page_index.csv"
    if target.exists() and not args.replace:
        parser.error("Index exists. Use --replace to back it up and regenerate.")
    rows = index()
    OUT.mkdir(parents=True, exist_ok=True)
    if target.exists():
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup = ROOT / "data/backups" / f"source_page_index_{stamp}.csv"
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, backup)
        print(f"Backed up to {backup}")
    with target.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Indexed {len(rows)} pages, {sum(r['text_status'] == 'no_text' for r in rows)} without text")


if __name__ == "__main__":
    main()
