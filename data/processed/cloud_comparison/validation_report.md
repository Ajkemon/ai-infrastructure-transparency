# Cloud comparison validation

Result **PASS**

| Dataset | Rows | Companies | Blank cells |
|---|---:|---|---:|
| environmental_observations | 148 | Alphabet (Google) 42, Amazon 15, Microsoft 91 | 1417 |
| environmental_commitments | 11 | Alphabet (Google) 4, Amazon 2, Microsoft 5 | 117 |
| disclosure_assessments | 39 | Alphabet (Google) 13, Amazon 13, Microsoft 13 | 137 |

## Checks

- Source signatures, sizes and SHA-256 against the registry.
- Template headers, IDs, analytical keys, source links, page ranges and codebook units.
- Exact supported unit conversions and assessment statuses.
- PDF page text numeric presence checked with pypdf. Numeric presence alone cannot establish table meaning.

## Limitations

- Source transcriptions and disclosure scores remain subject to independent review.
- Incomplete assessments have no score. Missing observations do not prove non-disclosure.
- Unnormalized values are listed below. No gallon convention is assumed.
- Unnormalized observations 13.

## Exceptions

- OBS_CLOUD_000011: unnormalized unit not stated
- OBS_CLOUD_000137: unnormalized Million gallons
- OBS_CLOUD_000138: unnormalized Million gallons
- OBS_CLOUD_000139: unnormalized Million gallons
- OBS_CLOUD_000140: unnormalized Million gallons
- OBS_CLOUD_000141: unnormalized Million gallons
- OBS_CLOUD_000142: unnormalized Million gallons
- OBS_CLOUD_000143: unnormalized Million gallons
- OBS_CLOUD_000144: unnormalized Million gallons
- OBS_CLOUD_000145: unnormalized Million gallons
- OBS_CLOUD_000146: unnormalized Million gallons
- OBS_CLOUD_000147: unnormalized Million gallons
- OBS_CLOUD_000148: unnormalized Million gallons

## Errors

None.
