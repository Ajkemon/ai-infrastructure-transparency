# Project Context: Environmental Transparency of Major Cloud Providers

## Current research question

How consistently and comprehensively do major cloud providers disclose the environmental impacts of their infrastructure?

The comparison covers **Amazon, Microsoft and Alphabet (Google)**. Their cloud businesses are AWS, Azure and Google Cloud. Corporate disclosures may include other businesses. Keep corporate, data-centre and explicitly cloud-specific values separate.

## Supporting questions

1. Which electricity, energy, greenhouse gas and water indicators are reported, and for which periods and boundaries?
2. How consistent are the definitions, methods and historical series?
3. How do the companies communicate their environmental commitments, how measurable are they, and what evidence do they provide about progress?

The project studies disclosure completeness. It does not estimate an AI-only footprint or rank environmental performance.

## Sources and analytical scope

Use the local Amazon 2025 Sustainability Report, Microsoft 2026 Environmental Data Fact Sheet and complementary Environmental Sustainability Report, and Google 2026 Environmental Report. Document IDs and source hashes are in data/documents.csv. Use the reporting periods stated by each source, with 2023–2025 as the intended historical window where available.

See [the cloud comparison methodology](docs/cloud_provider_scope.md) for boundaries, source coverage, scoring and limitations. The repository contains the four source PDFs used for this comparison.

## Current deliverables

The offline comparison is in data/processed/cloud_comparison/. It contains source-linked observations, commitments, provisional disclosure assessments, a page discovery index, a source-value audit and a validation report. Reproduce and test with the commands in [README.md](README.md). Independent review remains pending.

## Assignment requirements for the later application

- Use Streamlit on Community Cloud and boto3 for AWS interactions.
- Use at least three AWS services if no third-party API is used. The planned services are Textract, Comprehend and Bedrock.
- Use eu-west-1. Permitted Bedrock model IDs are eu.amazon.nova-micro-v1:0, eu.amazon.nova-lite-v1:0, mistral.ministral-3-3b-instruct and mistral.ministral-3-8b-instruct.
- Keep total AWS spending below USD 5, including tests and retries. Verify prices before calls. The assignment requires at least 30 successful calls in total and at least five per service. Track actual calls and estimated costs.
- The application must authenticate using environment variables or secrets and stop until authenticated. Never commit credentials.
- Include an Under the hood panel with service, operation, request ID, latency and estimated cost for each AWS call. Handle boto3 ClientError without exposing secrets.
- Use uv and Python 3.13 or later for the eventual app. The root app file is streamlit_app.py. README must include Team, App, Problem, Data, Method, Results, Conclusion and Costs headings. Results require at least three charts or tables and Costs must use actual logs.

AWS and application work remain outside the current offline phase until explicitly authorized.
