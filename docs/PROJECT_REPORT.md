# Final-year project report material

## Abstract

Campus Placement Analytics, Prediction and Agentic AI is a local application for validating a student placement dataset, querying relational records, visualizing placement patterns, comparing supervised models, searching approved attributes, and generating grounded reports. A tool-using assistant can invoke the application's own data, SQL, search, prediction, skill-gap, salary-estimation, and report tools. A hosted Hugging Face model is an optional language and tool-selection layer.

## Problem statement and objectives

Placement information is often stored as tables and is difficult to summarize consistently. This project provides a repeatable flow to assess input quality, generate database-backed summaries, compare pre-placement student features, and expose analysis through an interactive interface. The implementation emphasizes reproducibility, prevention of target leakage, private handling of student identifiers, and clear communication of dataset limitations.

## Proposed method

1. Read source CSV without altering it; validate expected fields, data types, categories, duplicates, known bounds, and potential outliers.
2. Preserve validated and analysis-ready copies in distinct folders.
3. Import validated records transactionally into related student, assessment, skill, and placement tables.
4. Aggregate live database rows for dashboards, search, and reports.
5. Fit classification and regression preprocessing/model pipelines; compare test and cross-validation metrics and serialize local artifacts.
6. Permit a fixed tool registry to access only specific application services; summarize tool output through Hugging Face when credentials are available.

## Results

The actual full-data model scores are recorded in `models/placement_evaluation.json` and `models/salary_evaluation.json` after running `python scripts/setup_local.py`. Include those generated tables in the submitted report. The validation report is `dataset/processed/initial_quality_report.json`. Do not quote metrics from a different split or from the synthetic test fixtures.

## Limitations and future work

Data provenance and representativeness are unknown; salary units and resume-score scale are unverified; no time/date field supports trend analysis; and dataset associations do not demonstrate causality. Future work could collect consented, verified multi-year data, audit calibration and subgroup performance, add versioned model monitoring, and evaluate explainability and privacy controls with the institution.
