# Environmental Transparency of Major Cloud Providers

## Team

Two-person university Data Engineering project.

## App

The planned Streamlit application will compare the three providers and show evidence, boundaries and AWS call logs. The application and AWS integration have not been built or run in this phase.

## Problem

How consistently and comprehensively do major cloud providers disclose the environmental impacts of their infrastructure?

The sample is Amazon, Microsoft and Alphabet (Google). Corporate figures may cover businesses beyond cloud services.

## Data

The source registry is data/documents.csv. Original PDFs remain in data/raw/. The new outputs are in data/processed/cloud_comparison/.

- environmental_observations.csv contains 148 source-linked numerical observations.
- environmental_commitments.csv contains 11 commitments and targets.
- disclosure_assessments.csv contains 39 provisional metric assessments.
- source_page_index.csv covers all 262 pages of the four selected PDFs.
- evidence_audit.csv records source-row and location checks for observations.
- commitment_audit.csv checks target anchors and reported numbers in the cited pages.
- validation_report.md records the latest structural and PDF text checks.

The Microsoft location transcription used by the builder is in data/transcriptions/.

## Method

Read [the methodology](docs/cloud_provider_scope.md). The scripts run offline from the repository root. Python 3.13 or a compatible Python 3 is sufficient for the builder. PDF checks and indexing also require pypdf.

```sh
python3 -m scripts.validate_cloud_comparison
python3 -m scripts.validate_cloud_comparison --pdf-text
python3 -m unittest discover -s tests -v
```

The generated datasets already exist. To rebuild them, use the commands below. Replacement backs up existing outputs under data/backups/ first. Preserve any manual edits and incorporate them into the builder before rebuilding.

```sh
python3 -m scripts.build_cloud_comparison --replace
python3 -m scripts.index_cloud_sources --replace
python3 -m scripts.audit_cloud_evidence --replace
python3 -m scripts.audit_cloud_commitments --replace
python3 -m scripts.validate_cloud_comparison --pdf-text --report data/processed/cloud_comparison/validation_report.md --replace
```

The source index uses keyword discovery. Disclosure scores are provisional and incomplete entries remain unscored. The observation audit checks source values, and independent review of interpretations remains pending.

## Results

See [preliminary findings](docs/cloud_comparison_findings.md) for source-linked examples and limitations.

The current tables provide observations, commitments and disclosure assessments. They support comparison of reporting coverage, boundaries and targets. Historical periods and methods differ across providers, and corporate totals cannot be attributed to their cloud businesses.

## Conclusion

The sample permits a focused comparison of disclosure practices. Final conclusions require reviewing the provisional assessments and resolving the limitations in the methodology.

## Costs

No AWS calls have been made for this comparison. Actual service costs and successful call counts will be recorded from authorized execution logs when that phase begins.
