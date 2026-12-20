#!/usr/bin/env python3
"""Check observation values against source rows and years. Requires pypdf."""
import argparse
import csv
import re
import shutil
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from pypdf import PdfReader
from scripts.build_cloud_comparison import ROOT, OUT, REG, DOCS, AMZ, MS, MSN, GOOG, read
from scripts.validate_cloud_comparison import sha256
from scripts.pdf_source_helpers import microsoft_annual_value, microsoft_location_values

NUMBER = r"\d[\d,]*(?:\.\d+)?"


def numbers_after(text, anchor, count):
    match = re.search(anchor, text, re.I | re.S)
    if not match:
        raise ValueError(f"Source anchor missing: {anchor}")
    tail = text[match.end():]
    match = re.match(r"\s*(" + NUMBER + r"(?:\s+" + NUMBER + r"){" + str(count-1) + r"})", tail)
    if not match:
        raise ValueError(f"Source values missing: {anchor}")
    return [Decimal(n.replace(",", "")) for n in re.findall(NUMBER, match.group(1))]


def expected(row, texts, locations):
    doc, page, code = row["document_id"], int(row["pdf_page"]), row["metric_code"]
    period = int(row["reporting_period_label"][-4:])
    text = texts[doc][page]
    if doc == MS:
        if page == 25:
            city = row["geographic_scope"].split(", ")[0]
            return locations.get(city, {}).get(code)
        return microsoft_annual_value(row, texts[doc])
    if doc == MSN and page == 24 and code == "wue":
        return Decimal(re.search(r"global average WUE of\s+(\d+\.\d+) L\s*/\s*kWh", text).group(1))
    if doc == AMZ:
        if page == 46:
            anchors = {
                "ghg_scope1": r"Emissions from Direct Operations \(Scope 1\)\*?",
                "ghg_scope2_basis_unspecified": r"Emissions from Purchased Electricity \(Scope 2\)",
                "ghg_scope3_total": r"Emissions from Indirect Sources \(Scope 3\)\*?",
            }
            return numbers_after(text, anchors[code], 7)[period-2019]
        if code == "wue":
            return numbers_after(text, r"Effectiveness\s+(?=0\.25)", 5)[period-2021]
        if code == "pue":
            return Decimal(re.search(r"global PUE of\s+(\d+\.\d+)", text).group(1))
        if code == "renewable_electricity_share":
            return Decimal(re.search(r"match\s+(\d+)% of the electricity consumed by Amazon", text).group(1))
        if code == "water_withdrawal":
            return Decimal(re.search(r"withdrew\s+(\d+\.\d+) billion liters of water", text).group(1))
    if doc == GOOG:
        if page == 90:
            anchors = {
                "ghg_scope1": r"Scope 1\s+tCO2e",
                "ghg_scope2_location_based": r"Scope 2 \(location-based\)\s+tCO2e",
                "ghg_scope2_market_based": r"Scope 2 \(market-based\)\s+tCO2e",
                "ghg_scope3_total": r"Total scope 3\s+GHGP-aligned\s+tCO2e",
            }
            return numbers_after(text, anchors[code], 7)[period-2019]
        if page == 93:
            anchors = {
                "total_energy_consumption": r"Total energy consumption\s+MWh",
                "electricity_consumption_total": r"Total electricity consumption(?:\s*214)?\s+MWh",
                "electricity_consumption_data_centres": r"Data centers\s+MWh",
                "renewable_electricity_consumption": r"Total electricity procured from renewable\s+sources\s+MWh",
                "renewable_electricity_share": r"Electricity procured from renewable sources\s+%",
            }
            return numbers_after(text, anchors[code], 5)[period-2021]
        if page == 95:
            return numbers_after(text, r"Average annual fleet-wide PUE.*?center campuses\s+PUE", 5)[period-2021]
        if page == 96:
            if row["asset_boundary"] == "Data centres":
                vals = numbers_after(text, r"Water use by data centers and offices.*?Data centers\s+Million gallons", 3)
                return vals[{"water_withdrawal":0,"water_discharge":1,"water_consumption":2}[code]]
            label = {"water_withdrawal":"Water withdrawal","water_discharge":"Water discharge",
                     "water_consumption":"Water consumption"}[code]
            return numbers_after(text, re.escape(label) + r"\s+Million gallons", 5)[period-2021]
    return None


def audit():
    readers = {doc: PdfReader(str(ROOT / REG[doc]["local_filename"])) for doc in DOCS}
    for doc in DOCS:
        if sha256(ROOT / REG[doc]["local_filename"]) != REG[doc]["sha256"]:
            raise ValueError(f"{doc}: source checksum mismatch")
    rows = read(OUT / "environmental_observations.csv")
    texts = {doc: {} for doc in DOCS}
    for row in rows:
        doc, page = row["document_id"], int(row["pdf_page"])
        if page not in texts[doc]:
            mode = "layout" if doc == AMZ and page == 15 else "plain"
            text = readers[doc].pages[page-1].extract_text(extraction_mode=mode)
            # PDF text occasionally inserts whitespace inside comma-grouped numbers.
            texts[doc][page] = text if doc == MS else re.sub(r"\s*,\s*", ",", " ".join(text.split()))
    locs = microsoft_location_values(readers[MS].pages[24])
    results = []
    for row in rows:
        try:
            value = expected(row, texts, locs)
            status = "MATCH" if value is not None and value == Decimal(row["reported_value"]) else "MISMATCH"
            detail = str(value) if value is not None else "No source cell found"
        except (ValueError, KeyError, AttributeError, IndexError) as exc:
            status, detail = "REVIEW", str(exc)
        results.append(dict(observation_id=row["observation_id"],document_id=row["document_id"],
                            pdf_page=row["pdf_page"],metric_code=row["metric_code"],
                            reporting_period_label=row["reporting_period_label"],
                            reported_value=row["reported_value"],source_value_or_note=detail,status=status))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replace", action="store_true", help="Back up and replace the audit CSV")
    args = parser.parse_args()
    target = OUT / "evidence_audit.csv"
    if target.exists() and not args.replace:
        parser.error("Audit exists. Use --replace to back it up and regenerate.")
    results = audit()
    if target.exists():
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup = ROOT / "data/backups" / f"cloud_evidence_audit_{stamp}.csv"
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, backup)
    with target.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    failures = [r for r in results if r["status"] != "MATCH"]
    print(f"{len(results)-len(failures)} matched, {len(failures)} need review")
    for row in failures:
        print(row)
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
