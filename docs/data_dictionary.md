# Data dictionary

The CSV headers in data/templates/ define the shared schema. The active metric definitions and canonical units are in data/templates/metric_codebook.csv.

## Observations

One row represents a reported metric, period, boundary and geography.

| Fields | Meaning |
| --- | --- |
| observation_id | Unique observation identifier |
| company, company_group, document_id | Registry identity and source link |
| metric_code, metric_name_as_reported | Controlled metric and source label |
| reported_value, reported_unit | Source value and unit |
| normalized_value, normalized_unit | Exact conversion where justified |
| reporting_period_label, period_start, period_end | Source period and established dates |
| geographic_scope, organisational_boundary, operational_boundary, asset_boundary | Coverage of the value |
| scope_or_category, emissions_basis | Emissions scope or accounting basis where stated |
| methodology_definition, assurance_status | Source method and assurance coverage |
| document_title, source_url, local_filename, source_location, pdf_page, printed_page, table_or_figure, evidence_excerpt | Traceable source evidence |
| extraction_method, extraction_confidence, manual_verification_status, verifier_initials, verification_date, comparability_notes | Extraction and review context |

Blank values indicate unavailable or inapplicable information. They do not represent zero. Keep Scope 2 location-based, market-based and unspecified values separate. Keep water withdrawal and consumption, and electricity and total energy, separate.

## Commitments

One row represents a target or commitment. The source fields have the same meaning as in observations. Target fields describe the metric, value, unit, direction, baseline, deadline and boundary. Progress fields contain the company's reported progress and period when available. A target year alone does not establish achievement.

## Disclosure assessments

One row represents a company, reporting period, metric and named source set. A score of 3 requires a number with period, boundary and methodology. A score of 2 indicates a contextual limitation. The full rubric also permits 1 for qualitative disclosure and 0 for confirmed non-disclosure after a sufficient review. The current comparison assigns no zeros. An incomplete assessment has a blank score.

Scores measure disclosure completeness. They do not measure environmental performance. The source page index supports discovery and cannot establish absence by itself.
