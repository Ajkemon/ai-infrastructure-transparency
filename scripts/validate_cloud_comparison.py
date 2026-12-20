#!/usr/bin/env python3
"""Validate the cloud comparison locally. --pdf-text also checks page text."""
import argparse
import hashlib
import re
import shutil
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from scripts.build_cloud_comparison import ROOT, OUT, TEMPLATES, REG, DOCS, FACTORS, CORE, read, read_header

NAMES = ("environmental_observations","environmental_commitments","disclosure_assessments")
IDS = ("observation_id","commitment_id","assessment_id")


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate(pdf_text=False):
    errors, warnings, stats = [], [], {}
    codes = {r["metric_code"]:r["canonical_unit"] for r in read(TEMPLATES / "metric_codebook.csv")}
    readers, cache = {}, {}
    if pdf_text:
        from pypdf import PdfReader
    for doc in DOCS:
        record = REG[doc]
        path = ROOT / record["local_filename"]
        if not path.is_file():
            errors.append(f"{doc}: missing source")
            continue
        if path.read_bytes()[:5] != b"%PDF-" or sha256(path) != record["sha256"] or str(path.stat().st_size) != record["file_size_bytes"]:
            errors.append(f"{doc}: source signature, size or hash mismatch")
        if pdf_text:
            readers[doc] = PdfReader(str(path))
    pages = {r["document_id"]:int(r["pdf_page_count"]) for r in read(ROOT / "data/processed/document_inventory.csv") if r.get("pdf_page_count")}
    datasets = {}
    for name, id_field in zip(NAMES, IDS):
        path = OUT / f"{name}.csv"
        if read_header(path) != read_header(TEMPLATES / f"{name}.csv"):
            errors.append(f"{name}: header differs from template")
        rows = read(path)
        datasets[name] = rows
        ids = Counter(r[id_field] for r in rows)
        if "" in ids or any(v != 1 for v in ids.values()):
            errors.append(f"{name}: duplicate or empty IDs")
        stats[name] = dict(rows=len(rows), companies=dict(Counter(r["company"] for r in rows)),
                           blank_cells=sum(not v for r in rows for v in r.values()))
        for r in rows:
            key = r[id_field]
            if None in r or any(v is None for v in r.values()):
                errors.append(f"{key}: malformed CSV")
                continue
            docs = r["reviewed_document_ids"].split(";") if name == NAMES[2] else [r["document_id"]]
            for doc in docs:
                if doc not in DOCS or doc not in REG:
                    errors.append(f"{key}: out-of-scope document {doc}")
                    continue
                source = REG[doc]
                if r["company"] != source["company"] or r["company_group"] != source["company_group"]:
                    errors.append(f"{key}: company mismatch")
                if name != NAMES[2]:
                    if any(r[f] != source[f] for f in ("document_title","source_url","local_filename")):
                        errors.append(f"{key}: registry metadata mismatch")
                    try:
                        page = int(r["pdf_page"])
                        if not 1 <= page <= pages.get(doc, 0):
                            raise ValueError
                    except ValueError:
                        errors.append(f"{key}: invalid PDF page")
                    if not r["source_location"] or not r["evidence_excerpt"]:
                        errors.append(f"{key}: missing evidence")
            code = r.get("metric_code") or r.get("target_metric_code")
            if code and code not in codes:
                errors.append(f"{key}: unknown metric {code}")
            if name == NAMES[0]:
                if not all(r[f] for f in ("metric_code","reporting_period_label","geographic_scope","organisational_boundary","asset_boundary","methodology_definition")):
                    errors.append(f"{key}: missing observation context")
                try:
                    value = Decimal(r["reported_value"])
                    if not value.is_finite() or value < 0:
                        raise ValueError
                    unit, norm, canonical = r["reported_unit"], r["normalized_value"], r["normalized_unit"]
                    if norm or canonical:
                        if not norm or canonical != codes.get(code) or (unit,canonical) not in FACTORS:
                            errors.append(f"{key}: invalid normalization units")
                        elif value * Decimal(FACTORS[(unit,canonical)]) != Decimal(norm):
                            errors.append(f"{key}: conversion mismatch")
                    else:
                        warnings.append(f"{key}: unnormalized {unit or 'unit not stated'}")
                except (InvalidOperation, ValueError):
                    errors.append(f"{key}: invalid number")
                if pdf_text and doc in readers:
                    try:
                        page = int(r["pdf_page"])
                        if not 1 <= page <= len(readers[doc].pages):
                            raise ValueError
                        if (doc,page) not in cache:
                            text = readers[doc].pages[page-1].extract_text().replace(",", "")
                            cache[doc,page] = {Decimal(n) for n in re.findall(r"(?<![\d.])\d+(?:\.\d+)?(?![\d.])", text)}
                        if value not in cache[doc,page]:
                            # A table cell can be split across lines in plain text.
                            layout = readers[doc].pages[page-1].extract_text(extraction_mode="layout").replace(",", "")
                            numbers = {Decimal(n) for n in re.findall(r"(?<![\d.])\d+(?:\.\d+)?(?![\d.])", layout)}
                            if value not in numbers:
                                errors.append(f"{key}: number absent from PDF page text")
                    except (ValueError, IndexError, InvalidOperation, UnboundLocalError):
                        errors.append(f"{key}: unable to check PDF text")
            if name != NAMES[2] and r["manual_verification_status"] not in ("needs_review","verified","not_verified","not_applicable"):
                errors.append(f"{key}: invalid verification status")
            if name == NAMES[2]:
                status, score = r["assessment_status"], r["disclosure_score"]
                if (status == "complete" and score not in ("0","1","2","3")) or (status != "complete" and (status != "incomplete" or score)):
                    errors.append(f"{key}: invalid assessment status or score")
                if score == "0":
                    errors.append(f"{key}: absence requires a documented full-scope review")
    obs = datasets[NAMES[0]]
    keys = [(r["document_id"],r["metric_code"],r["reporting_period_label"],r["geographic_scope"],r["asset_boundary"],r["scope_or_category"]) for r in obs]
    if len(set(keys)) != len(keys):
        errors.append("Duplicate observation keys")
    assessments = datasets[NAMES[2]]
    keys = [(r["company"],r["reporting_period_label"],r["metric_code"],r["reviewed_document_ids"]) for r in assessments]
    if len(set(keys)) != len(keys) or len(assessments) != len(CORE)*3:
        errors.append("Duplicate or missing assessment keys")
    return errors, warnings, stats


def report(errors, warnings, stats, pdf_text):
    lines = ["# Cloud comparison validation", "", f"Result **{'FAIL' if errors else 'PASS'}**", "",
             "| Dataset | Rows | Companies | Blank cells |", "|---|---:|---|---:|"]
    for name, s in stats.items():
        companies = ", ".join(f"{c} {n}" for c,n in sorted(s["companies"].items()))
        lines.append(f"| {name} | {s['rows']} | {companies} | {s['blank_cells']} |")
    lines += ["", "## Checks", "", "- Source signatures, sizes and SHA-256 against the registry.",
              "- Template headers, IDs, analytical keys, source links, page ranges and codebook units.",
              "- Exact supported unit conversions and assessment statuses.",
              f"- PDF page text numeric presence {'checked with pypdf' if pdf_text else 'not checked in this run'}. Numeric presence alone cannot establish table meaning.",
              "", "## Limitations", "",
              "- Source transcriptions and disclosure scores remain subject to independent review.",
              "- Incomplete assessments have no score. Missing observations do not prove non-disclosure.",
              "- Unnormalized values are listed below. No gallon convention is assumed.",
              f"- Unnormalized observations {len(warnings)}.", "", "## Exceptions", ""]
    lines += [f"- {w}" for w in warnings] or ["None."]
    lines += ["", "## Errors", ""] + ([f"- {e}" for e in errors] or ["None."])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf-text",action="store_true")
    parser.add_argument("--report",type=Path)
    parser.add_argument("--replace",action="store_true",help="Back up an existing report before replacing it")
    args = parser.parse_args()
    if args.report and args.report.exists() and not args.replace:
        parser.error("Report exists. Use --replace to back it up first.")
    errors, warnings, stats = validate(args.pdf_text)
    result = report(errors,warnings,stats,args.pdf_text)
    if args.report:
        if args.report.exists():
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            backup = ROOT / "data/backups" / f"cloud_validation_{stamp}.md"
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(args.report, backup)
        args.report.write_text(result,encoding="utf-8")
    print(result)
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())
