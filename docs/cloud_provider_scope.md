# Cloud provider comparison methodology

## Research question and sample

How consistently and comprehensively do major cloud providers disclose the environmental impacts of their infrastructure?

Compare Amazon, Microsoft and Alphabet (Google). The supporting commitment question asks how each communicates its commitments, how measurable they are and what evidence it reports about progress. The sample represents three major competitors in cloud infrastructure. It is a purposive sample and does not represent every provider.

## Source corpus

| Company | Document ID | Use |
| --- | --- | --- |
| Amazon | AMZ_SUST_2025 | Sustainability report |
| Microsoft | MSFT_DATA_2026 | Quantitative fact sheet |
| Microsoft | MSFT_ESR_2026 | Complementary narrative |
| Alphabet (Google) | GOOGL_ENV_2026 | Environmental report |

The two Microsoft PDFs describe one company. The registry links each ID to the immutable local PDF and its checksum. PDF page numbers are physical, one-indexed pages. The named source set defines the assessment scope. The repository contains the four PDFs used in the comparison.

## Observation rules

- The primary period is 2025, with 2023 and 2024 values included where the selected source reports them. Microsoft uses fiscal years ending June 30. Google calls its January–December period FY2025, while Amazon reports January–December 2025. Preserve source-specific periods and revisions.
- Separate company-wide, data-centre and explicitly cloud-specific values. Amazon's corporate footprint includes retail and logistics. Google's and Microsoft's corporate totals also cover activities outside their cloud businesses.
- Preserve electricity and total energy, water withdrawal and consumption, and location-based and market-based Scope 2 as separate metrics. Amazon's Scope 2 table does not identify a basis, so it uses the added code ghg_scope2_basis_unspecified.
- Preserve reported units. Normalize only exact conversions. Google's million-gallon water figures remain unnormalized because the table does not state the gallon convention. Amazon's PUE figure has no adjacent unit and remains unnormalized. Rounded values remain approximate after conversion.
- Microsoft Table 1A uses GHG Protocol accounting. Google's Scope 3 series is GHGP-aligned. Management or ambition-based values may differ. Amazon's table includes specified certificate adjustments. Do not combine these accounting approaches without explaining the differences.
- Microsoft Table 15 location data are selected facilities and outside the fact sheet's Section 1 assurance. Google's data-centre figures include workloads beyond Google Cloud. The assurance fields apply only to specified 2025 information.
- The source page index scans every page for candidate terms. It supports discovery and does not establish that a metric is absent. Page text, table labels, charts and notes must be checked in context.

## Commitments and assessments

Commitments record targets and reported progress separately. A deadline passing does not prove achievement. Preserve target boundaries and baselines. For a threshold such as more than half, keep the wording without inventing an exact target value. Google's 50% reduction statement does not state a deadline in the cited passage, so the target year is blank.

Assess the 13 core codes for 2025 using the existing 0–3 rubric. A score of 3 requires a quantitative value with period, boundary and methodology. A score of 2 indicates a contextual limitation. The scores are provisional and may cover a narrower boundary than the company. An incomplete assessment has no score and does not establish non-disclosure. No zero scores are assigned. The two specified Scope 2 codes and the unspecified code remain separate.

The assessment measures the completeness of disclosure within the named source, with positive evidence from the selected extraction. It is not a performance score. The current metric selection is not an exhaustive inventory of every report indicator. The page index identifies further candidates for review.

## Validation and limitations

The validator checks registry hashes, schema, IDs, analytical keys, page ranges, units and conversions. The PDF text check tests numeric presence. The evidence audit additionally checks each observation against its source row, year or location using PDF text and coordinates. The commitment audit checks target anchors and numbers on cited pages. These checks do not independently verify every narrative interpretation, commitment or assessment score. All observations and commitments retain needs_review.

Water replenishment is watershed-dependent and cannot be subtracted from consumption to infer net local impact. Renewable matching and hourly carbon-free energy have different definitions. Emissions across companies can overlap, so totals must not be added as independent physical impacts. Corporate figures cannot establish AI-only impacts.

Remaining work includes review of unassessed metrics and candidate pages, confirmation of gallon conventions and scope details where possible, and independent review of commitments and scores. The project can proceed with clearly labelled provisional results while preserving these limitations.
