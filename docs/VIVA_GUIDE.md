# CampusPlacementAI viva guide

## One-minute project explanation

CampusPlacementAI is a local campus placement analytics project. It imports and validates student placement data, stores it in SQLite (with an optional MySQL adapter), displays database-backed analytics, and trains models to estimate placement probability and the dataset's salary target. A Streamlit application connects dataset management, SQL analytics, predictions, dashboards, reports and AI tools. A Hugging Face model can select approved tools when configured; without credentials, the app clearly uses local deterministic routing and never invents a hosted response.

## Problem and goal

Placement data is often spread across files and difficult to summarize consistently. The project provides one workspace for checking input data, exploring observed outcomes and evaluating predictive models. It is an academic demonstration, not a hiring decision system.

## Technology choices

- **Python:** validation, analytics, database adapters, machine learning and reports.
- **Streamlit:** multipage UI that can be launched from the existing project folder.
- **SQLite:** zero-service local database for repeatable demonstrations; **PyMySQL/MySQL** is an optional configured backend.
- **pandas / NumPy:** table and feature preparation.
- **scikit-learn:** preprocessing pipelines, train/test splits, cross-validation, model comparison and inference.
- **Hugging Face Inference Providers:** optional remote language model and tool-call proposals. A valid `HF_TOKEN` is required.
- **ReportLab / XlsxWriter:** PDF and Excel report creation.
- **pytest / Streamlit AppTest:** service logic and UI regression checks.

## Explain the components

1. **Data ingestion:** CSV parsing decodes supported encodings, maps headers and validates required columns, values, categories, duplicates, missing data and unusual ranges. Outliers are reported rather than silently dropped. The original file is preserved.
2. **Database:** students, assessments, binary skills and placement outcomes are stored in relational tables. Views combine those rows for analytics. Dashboards, query records, agent traces and audit events persist in SQLite/MySQL.
3. **Analytics:** filters and grouping functions calculate observed placement rate, counts, score distributions and skill associations. An observed association is not evidence of causation.
4. **Placement ML:** pipelines compare logistic regression, a decision tree and random forest. Evaluation includes a held-out set, F1, precision, recall, ROC-AUC and confusion matrix. IDs, names and post-placement fields are excluded to reduce leakage.
5. **Salary ML:** linear regression and random forest regression are compared on placed records. MAE, RMSE and R² are reported. The original target field units are not verified, so the estimate must be described as a raw dataset-scale value.
6. **LLM and agent:** the model proposes calls to a fixed tool registry; the application validates and runs them, feeds the real results back, and records a trace. A bounded local intent route remains usable without the hosted model. The agent never executes model-generated source code.
7. **UI and reports:** the landing page routes into the real Executive Overview. Other sections cover data, SQL, ML, dashboards, AI and operations. CSV, Excel and PDF exports are generated from current results.

## ML terms in plain language

- **Train/test split:** train on one subset, then measure on records held aside to estimate performance on unseen rows.
- **Cross-validation:** repeat training/evaluation across several folds to see whether a score is stable across partitions.
- **Precision:** among records predicted as placed, the share actually marked placed in the test data.
- **Recall:** among records actually marked placed, the share the model identifies.
- **F1:** a combined score balancing precision and recall.
- **ROC-AUC:** how well model scores rank a positive record above a negative one across thresholds.
- **MAE:** average absolute salary-target error on the test partition, in the dataset target's own units.
- **Feature importance:** signals the fitted model used; this is not an individual causal explanation.
- **Calibration:** whether a predicted probability corresponds to the same real-world frequency. Current `predict_proba` values are not calibrated.

The current recorded full-dataset evaluation is in `models/placement_evaluation.json` and `models/salary_evaluation.json`; see `TESTING_REPORT.md` for the exact values. Do not claim these results generalize beyond the supplied data.

## Demo sequence

1. Start at the welcome page and explain the intended workflow.
2. Click **Explore Dashboard** and explain that its KPIs come from the active database.
3. Filter the overview, then inspect the data-quality warning and source provenance note.
4. Show Dataset Management validation. Explain the difference between archiving a source and explicitly importing it.
5. Search by a permitted field; point out that student names are omitted from results.
6. Submit a pre-placement profile to Placement Prediction and discuss why the score is not a guarantee.
7. Open ML Model Centre and explain F1, recall, held-out evaluation and model version history.
8. Build and save a dashboard; show that its definition persists in the database.
9. Run a parameterized read-only query in SQL Lab.
10. Ask the local agent to summarize placement by branch. Show the selected/executed tools and history. If Hugging Face is not configured, explicitly call this the local tool route.
11. Download a report and finish at System Health to show which integrations are actually configured.

## Likely questions

**Is this production hiring software?** No. It is a local academic prototype with unknown data provenance, uncalibrated estimates and no authentication layer.

**Why use SQLite?** It allows the demo to work without an installed database service. The MySQL adapter is available when a server and credentials are configured.

**Why not just ask the LLM for the answer?** The language model can propose a registered tool, but the local database or model performs the calculation. The answer can be grounded in tool output and traced. If the remote service is unavailable, the app does not fabricate a model response.

**How is SQL protected?** The interface accepts a single bounded SELECT on approved tables, uses bound parameters and excludes names/wildcards. For MySQL, agent SQL uses a separate read-only account.

**How do you prevent target leakage?** Placement features exclude identifiers, placement result, salary, company and role. Salary training excludes salary and outcome fields and uses placed records only.

**What are the limitations?** Dataset representativeness and origin are unknown; `salary_lpa` units and `resume_score` semantics are unverified; probabilities are uncalibrated; associations are not causal; there is no authentication; and MySQL/Hugging Face live use depends on services and credentials.

## Run and test commands

In VS Code PowerShell, from the existing project:

```powershell
Set-Location 'C:\Users\HP\Desktop\CampusPlacementAI'
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

For the automated suite, stop the app if port/session resources are constrained, then run `.\test.ps1`. Avoid `.\setup.ps1` during a demonstration unless you intend to upsert the dataset and replace trained models.
