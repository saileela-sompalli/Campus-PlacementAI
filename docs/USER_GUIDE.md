# CampusPlacementAI user guide

CampusPlacementAI opens on the welcome page. Use **Explore Dashboard** to enter the live Executive Overview. The grouped sidebar remains available throughout the application; its **CampusPlacementAI** group contains the Welcome link, which returns to the landing page. The other groups contain all 20 work areas.

The app is a local, single-user project. It has no sign-in screen and should not be described as an authenticated service. Local results use the SQLite database at `database/campus_placement.db` by default. The dataset's origin and the units of `salary_lpa` and scale of `resume_score` are not verified.

## Start and stop the app

From the existing project folder in the VS Code PowerShell terminal:

```powershell
Set-Location 'C:\Users\HP\Desktop\CampusPlacementAI'
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

Or run `.un.ps1`. Open `http://127.0.0.1:8501/`. Press **Ctrl+C** in the terminal to stop it. `.	est.ps1` runs dependency, compilation and automated checks. `.setup.ps1` is a setup/retraining operation: it imports/upserts the source dataset and replaces active model artifacts. Do not rerun it casually when preserving current database or models matters.

## Welcome and Executive Overview

- **Welcome:** Read the platform overview and follow the hero button into analytics. “Discover features” jumps to the capability cards.
- **Executive Overview:** Filter by branch, college tier and placement status. KPI values and charts are computed from records currently in the database. The page labels the observed placement rate and displays dataset-scale cautions. Use the summary download controls for CSV, Excel or PDF.

## Data and analytics

1. **Dataset Management:** Upload one or more CSVs. Review detected headers and validation findings. If source headers differ, map each required field once and apply the mapping. Download the JSON validation report. Use **Preserve source version** to archive original bytes, or **Preserve and import** to explicitly upsert validated records into the active database. Review import counts and history before proceeding.
2. **Data Quality:** Inspect the source dataset's validation report and warnings. Outliers are highlighted for review rather than silently deleted. Download the JSON report.
3. **Placement Analytics:** Use the branch/tier/status filters and compare aggregate outcomes.
4. **Branch Analytics:** Select a branch to drill into its observed outcomes.
5. **College-Tier Analytics:** Compare outcomes across the recorded college tiers.
6. **Student Performance Analytics:** Choose a score field and inspect the observed score distribution and cohort comparisons.
7. **Skill Analytics:** Review skill prevalence and associations in the dataset; these are not causal effects.
8. **Student Search:** Enter a student ID, branch, skill, company or role, choose a category, then submit. Search results omit student names. Download the resulting table as CSV.

## Predictions and skills

9. **Placement Prediction:** Enter the pre-placement features and submit the form. The app uses the saved classifier and displays its uncalibrated probability and global feature signals. For batch inference, upload a CSV with all required pre-placement columns and download row-level results. Invalid rows carry an error in the export.
10. **Salary Estimation:** Enter a profile to estimate the original `salary_lpa` target value. The UI uses the saved regression artifact and discloses that target units are unknown. Salary history does not store profile feature values.
11. **Skill Gap Analysis:** Select the student's skill set and submit. Results compare the supplied profile with the observed placed cohort. Treat recommendations as associations, not guarantees.
12. **ML Model Centre:** Review held-out and cross-validation metrics, confusion matrix, precision-recall curves, feature signals and artifact versions. Retraining is explicit and replaces active model artifacts. The optional tuning check runs a bounded parameter grid and takes longer. Read the confirmation before using it.

## Dashboards, SQL and AI

13. **Dashboard Builder:** Select a saved dashboard or start a new one. Set its title, description, grouping, chart metrics, KPI widgets and filters, then apply the configuration. Use the drill-down control to filter the displayed database rows. Save/update, duplicate or delete via the available controls. Export the displayed data to CSV/Excel and the summary to PDF.
14. **SQL Lab:** Browse the schema, load a saved query or example, then write one bounded `SELECT` over approved analytics tables. Use `?` placeholders and provide parameter values as a JSON array such as `["CSE"]`. Execute to inspect rows; save/update the named query if desired. Query history keeps outcomes and errors. Mutating statements, wildcard projections, names and unapproved tables are blocked. Download query results as CSV or Excel.
15. **Hugging Face AI Assistant:** Ask a question about placement data. When a valid `HF_TOKEN` is configured, the app makes a real request to the selected Hugging Face Inference Providers model and grounds answers in executed local tools. With no token, the page states that no hosted response will be fabricated; use the Agentic AI workspace's deterministic local route instead.
16. **Agentic AI Workspace:** Submit a natural-language task. With Hugging Face configured, the bounded tool loop can select and execute approved tools, inspect outputs and continue. Without it, transparent local intent routing runs matching real tools. The page shows tool activity and trace. The separate **Single approved tool execution** expander is for offline diagnostics and validates the selected tool and JSON arguments.
17. **Agent Execution History:** Filter saved executions by outcome, inspect each trace and download the filtered history as CSV. This history persists in the active database.

## Reports and operations

18. **Reports and Exports:** Filter aggregate analytics and download summary CSV/PDF/Excel, data-quality JSON/Excel, model evaluation JSON/Excel and privacy-minimized prediction history where available.
19. **System Health and Settings:** Review the selected database backend, real row count, model name and whether integration credentials are configured (credential values are not shown). Use the database and Hugging Face connection buttons to perform actual checks. The Hugging Face button does not send a request when the token is absent. Recent local audit events appear when present.

The landing page is also the 20th navigation destination when counted alongside the 20 project sections; the existing feature pages remain 20. Use the sidebar Welcome item to return without restarting the app.

## Configuration and limits

- The local `.env` file is optional for SQLite. Keep secrets there and out of source control.
- MySQL requires a running server plus `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` and `DB_PASSWORD`. The agent's MySQL SQL tool additionally requires `AI_DB_USER` and `AI_DB_PASSWORD` for a separate read-only account.
- Hosted Hugging Face use needs `HF_TOKEN` with Inference Providers access; set optional `HF_MODEL` to choose a compatible model.
- The included local database and saved model files are already present in this project. Dataset provenance, salary units and resume score range are not independently established.
- Metrics describe the supplied dataset and split. They do not establish causation, fairness, calibration or future hiring outcomes.

See [README.md](../README.md), [PROJECT_ARCHITECTURE.md](PROJECT_ARCHITECTURE.md), [COMPLETION_CHECKLIST.md](COMPLETION_CHECKLIST.md) and [TESTING_REPORT.md](TESTING_REPORT.md) for setup, system design and verification status.
