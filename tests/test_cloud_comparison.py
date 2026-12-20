"""Regression tests for the active three-provider comparison."""
import importlib.util
import shutil
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from scripts import build_cloud_comparison as build
from scripts import validate_cloud_comparison as validation


class CloudComparisonTests(unittest.TestCase):
    def test_dataset_scope_and_validation(self):
        errors, warnings, stats = validation.validate()
        self.assertEqual(errors, [])
        self.assertEqual([stats[n]["rows"] for n in validation.NAMES], [148, 11, 39])
        self.assertEqual(len(warnings), 13)
        for stat in stats.values():
            self.assertEqual(set(stat["companies"]), {"Amazon", "Microsoft", "Alphabet (Google)"})

    def test_reproducible_builder(self):
        build.OBS.clear()
        build.COM.clear()
        build.DISC.clear()
        build.amazon()
        build.microsoft()
        build.google()
        build.commitments()
        build.assessments()
        for name, generated in zip(validation.NAMES, (build.OBS, build.COM, build.DISC)):
            path = build.OUT / f"{name}.csv"
            fields = build.read_header(path)
            expected = [{field: row.get(field, "") for field in fields} for row in generated]
            self.assertEqual(build.read(path), expected)

    def test_boundaries_and_incomplete_scores(self):
        rows = build.read(build.OUT / "environmental_observations.csv")
        self.assertTrue(any(r["metric_code"] == "ghg_scope2_basis_unspecified" and r["company"] == "Amazon" for r in rows))
        self.assertTrue(all(not r["normalized_value"] for r in rows if r["reported_unit"] == "Million gallons"))
        self.assertTrue(all(r["assurance_status"] == "not_assured" for r in rows
                            if r["document_id"] == build.MS and r["pdf_page"] == "25"))
        scores = build.read(build.OUT / "disclosure_assessments.csv")
        self.assertEqual(Counter(r["disclosure_score"] for r in scores)["0"], 0)
        self.assertTrue(all(not r["disclosure_score"] for r in scores if r["assessment_status"] == "incomplete"))

    def test_rejects_bad_conversion_and_foreign_document(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            for name in validation.NAMES:
                shutil.copy(build.OUT / f"{name}.csv", target)
            path = target / "environmental_observations.csv"
            rows = build.read(path)
            fields = build.read_header(path)
            rows[0]["normalized_value"] = "999"
            rows[1]["document_id"] = "EQIX_SUST_2025"
            import csv
            with path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
            with patch.object(validation, "OUT", target):
                errors, _, _ = validation.validate()
            self.assertTrue(any("conversion mismatch" in e for e in errors))
            self.assertTrue(any("out-of-scope document" in e for e in errors))

    @unittest.skipUnless(importlib.util.find_spec("pypdf"), "pypdf is optional")
    def test_source_value_audit(self):
        from scripts.audit_cloud_evidence import audit
        result = audit()
        self.assertEqual(len(result), 148)
        self.assertTrue(all(row["status"] == "MATCH" for row in result))

    @unittest.skipUnless(importlib.util.find_spec("pypdf"), "pypdf is optional")
    def test_google_electricity_footnote_spacing(self):
        from decimal import Decimal
        from scripts.audit_cloud_evidence import expected
        row = dict(document_id=build.GOOG, pdf_page="93",
                   metric_code="electricity_consumption_total", reporting_period_label="FY2025")
        for label in ("Total electricity consumption214 MWh", "Total electricity consumption 214 MWh"):
            text = label + " 18,058,300 21,586,400 24,994,000 31,713,900 43,586,600"
            self.assertEqual(expected(row, {build.GOOG: {93: text}}, {}), Decimal("43586600"))

    @unittest.skipUnless(importlib.util.find_spec("pypdf"), "pypdf is optional")
    def test_commitment_context_audit(self):
        from scripts.audit_cloud_commitments import audit
        result = audit()
        self.assertEqual(len(result), 11)
        self.assertTrue(all(row["status"] == "CONTEXT_CHECK" for row in result))

    def test_index_covers_all_source_pages(self):
        rows = build.read(build.OUT / "source_page_index.csv")
        inventory = {r["document_id"]: int(r["pdf_page_count"])
                     for r in build.read(build.ROOT / "data/processed/document_inventory.csv")
                     if r.get("pdf_page_count")}
        for doc in build.DOCS:
            pages = [int(r["pdf_page"]) for r in rows if r["document_id"] == doc]
            self.assertEqual(pages, list(range(1, inventory[doc] + 1)))


if __name__ == "__main__":
    unittest.main()
