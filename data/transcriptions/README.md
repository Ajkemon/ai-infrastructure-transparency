# Microsoft location transcription

microsoft_datacenter_locations.csv contains the 57 numeric electricity and water-withdrawal entries transcribed from Table 15 of MSFT_DATA_2026, PDF page 25. The builder reads these entries and assigns comparison IDs. The source-value audit checks each entry against the PDF by location and column.

The table covers selected owned datacenters. An unreported or less-than-one withdrawal value is not encoded as zero. Section 2 is outside the fact sheet's Section 1 assurance review.
