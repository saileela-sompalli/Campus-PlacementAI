HEAD
# CampusPlacementAI

**Campus Placement Analytics, Prediction and Agentic AI System**

Transforming Student Data into Smarter Career Decisions.

A local Streamlit application for dataset management, placement analytics, leakage-aware machine learning, SQL exploration, Hugging Face tool calling, and agentic execution. It preserves `dataset/raw/initial.csv` as the original source.

> Dataset provenance is unverified. The `salary_lpa` units and `resume_score` scale are unverified. Model scores describe this dataset and do not guarantee real placement outcomes.

## Run from VS Code PowerShell

Open this existing project folder in VS Code and use the integrated PowerShell terminal:

```powershell
Set-Location 'C:\Users\HP\Desktop\CampusPlacementAI'
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.\setup.ps1
.\test.ps1
.\run.ps1
```

Open `http://localhost:8501`. Setup reuses `.venv`; it does not recreate the environment or change Windows security settings. It installs pinned dependencies, verifies them, validates and imports the CSV, and trains and versions both model families. The test script checks dependencies, compiles code and runs pytest. To start the app without setup, run `.\run.ps1`.

For the existing workspace, prefer ` .\run.ps1` to launch and ` .\test.ps1` to verify. ` .\setup.ps1` is state-changing: it upserts the source data and retrains the active models, so run it only when that is intentional.

## Seven project components

1. **Dataset management:** upload, validation, schema/type inspection, missing/duplicate/category checks, IQR outlier review, transparent checklist score, preview, source versioning, import history, and explicit database import. Imported rows are never silently dropped or capped; the original CSV is preserved.
2. **Database and SQL:** SQLite fallback for local operation; MySQL adapter/schema; connection checks; schema browser; bounded read-only SQL Lab with bound parameters; saved query create/update/delete, persistent query history, CSV and Excel exports; parameterized application search; restricted AI SQL account support.
3. **Machine learning:** placement classification comparison, held-out metrics, stratified cross-validation, confusion matrix, feature signals, small-grid hyperparameter tuning, placed-only salary regression, evaluation and artifact version history, UI retraining, and privacy-minimized prediction history.
4. **Hugging Face LLM:** configurable Inference Providers model, `.env` token loading, actual connection test, tool-capable completion and explicit missing-token/provider errors.
5. **Agentic AI:** allowlisted dataset analysis, SQL, search, prediction, salary, skill-gap, evaluation and report tools. The bounded orchestration loop feeds tool outputs into subsequent model calls, records persistent request/step/outcome traces, and safely falls back to real local tool results when the hosted LLM is unavailable. Direct tool execution is explicitly labeled as an offline diagnostic.
6. **Streamlit application:** a branded welcome page plus all 20 operational sections, shared theme/components, filters, branch drill-down and a database-persisted dashboard builder with multiple chart/KPI widgets, load/edit/duplicate/delete and CSV/Excel/PDF exports.
7. **Testing and deployment:** unit/integration tests, all-page rendering checks, PowerShell setup/test/run scripts, MySQL schema, and setup/configuration documentation.

## Pages

Executive Overview; Dataset Management; Data Quality; Placement Analytics; Branch Analytics; College-Tier Analytics; Student Performance Analytics; Skill Analytics; Student Search; Placement Prediction; Salary Estimation; Skill Gap Analysis; ML Model Centre; Dashboard Builder; SQL Lab; Hugging Face AI Assistant; Agentic AI Workspace; Agent Execution History; Reports and Exports; System Health and Settings.

## MySQL configuration

The included working local default is SQLite at `database/campus_placement.db`. To use MySQL, install and start MySQL Server, create `campus_placement`, apply `database/schema_mysql.sql`, then set `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD` in `.env`. For the agent SQL tool, create a separate MySQL account with SELECT-only grants on the four analytics tables and set `AI_DB_USER` and `AI_DB_PASSWORD`. The application will identify the active backend and only report a successful connection after a real query. MySQL credentials and a running server are required to verify this path.

## Hugging Face configuration

Add a Hugging Face token with Inference Providers access to `.env` as `HF_TOKEN=...`. `HF_MODEL` defaults to `Qwen/Qwen3.5-9B:deepinfra` and can be changed there. Hosted calls are not made when the token is absent. The service reports authentication, timeout, quota and provider errors. Provider availability and pricing can change. Never commit `.env`.

## Data and model artifacts

- `dataset/raw/initial.csv` is the preserved original.
- `dataset/processed/initial_validated.csv`, `initial_quality_report.json`, and `dataset/cleaned/initial_analysis.csv` are derived copies.
- `models/*_evaluation.json` contains held-out evaluation, and `models/model_versions.json` records artifact versions and hashes.
- Salary estimates refer to the original `salary_lpa` target field only; real-world units remain unverified.

## Project layout

```text
app.py                       Streamlit navigation entry point
src/views.py                 Twenty application views
src/ui.py                    Shared theme-aware UI and ECharts
src/dataset.py               CSV loading, validation, quality report
src/database.py              SQLite/MySQL data access and safe SQL
src/analytics.py             Metrics, filters, search and skill gaps
src/ml.py                    Training, evaluation and inference
src/hf_service.py            Hugging Face Inference Providers client
src/agent.py                 Tool registry and agent orchestration
src/local_store.py           Version, saved-view and privacy-minimized history storage
scripts/setup_local.py       Dataset import and model training
setup.ps1 / test.ps1 / run.ps1 Local PowerShell workflows
database/schema_mysql.sql   MySQL schema
tests/                       Automated unit and Streamlit tests
docs/                        Architecture, methodology, checklist and viva notes
```

## Tests

```powershell
.\test.ps1
```

The test suite covers dataset validation and multiple file upload, SQL safety and bound execution, persistent database analytics/search/dashboard/query/agent history, tuned models, agent tool execution and multi-step orchestration, CSV/Excel/PDF reports, missing LLM credentials, Streamlit navigation, all 20 page renderings, and key dashboard, SQL and agent UI actions. A live MySQL or Hugging Face check requires their respective service and credentials; local SQLite and deterministic tool execution are testable offline.

## Submission and demonstration documents

- [User guide](docs/USER_GUIDE.md) — instructions for all 20 work areas.
- [Project architecture](docs/PROJECT_ARCHITECTURE.md) — components, data flow, persistence and security boundaries.
- [Completion checklist](docs/COMPLETION_CHECKLIST.md) — feature-by-feature acceptance and remaining dependencies.
- [Testing report](docs/TESTING_REPORT.md) — executed test and browser evidence, with unverified integrations called out.
- [Viva guide](docs/VIVA_GUIDE.md) — system and ML explanations, demo sequence and likely questions.
- Supporting references: [detailed architecture](docs/ARCHITECTURE.md), [ML methodology](docs/ML_METHODOLOGY.md), [MySQL setup](docs/MYSQL_SETUP.md) and [demo script](docs/DEMO_SCRIPT.md).

# Campus-PlacementAI
Campus Placement Analytics, Prediction and Agentic AI System
8b3e4ca1fbc985e54e2b6ccd9b488587ab865e1e
