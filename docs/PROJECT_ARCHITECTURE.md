# Project architecture

CampusPlacementAI is a local Python application built on the existing Streamlit project. `app.py` configures Streamlit navigation and makes the branded Welcome page the root page. The 20 operational page functions live in `src/views.py`; shared visual elements live in `src/ui.py`.

## Components and data flow

```mermaid
flowchart LR
  User[Analyst] --> UI[Streamlit app: welcome + 20 work areas]
  CSV[Preserved source CSV] --> Validator[Schema mapping and validation]
  Validator --> Archive[Versioned source copies and quality manifests]
  Validator --> DB[(SQLite local default / optional MySQL)]
  DB --> Analytics[Filters, search, dashboards, reports]
  DB --> SQL[Read-only SQL Lab]
  DB --> Agent[Allowlisted local tools]
  Features[Pre-placement features] --> Models[scikit-learn pipelines]
  Models --> Artifacts[Versioned local model files + evaluations]
  Artifacts --> UI
  Agent <--> HF[Optional Hugging Face Inference Providers]
  Agent --> Trace[Persistent database execution history]
```

### Main modules

| Module | Responsibility |
|---|---|
| `app.py` | Page configuration, shared logo, welcome/dashboard page objects, grouped sidebar navigation and cache refresh. |
| `src/landing.py` | Welcome page, local SVG illustration, feature and workflow overview, reduced-motion-aware styling and dashboard CTA. |
| `src/views.py` | All operational Streamlit pages, forms, filters, results and downloads. |
| `src/ui.py` | Reusable page headers, KPI grids, tables and ECharts options with accessible descriptions. |
| `src/config.py` | Load local `.env` values into the process environment without printing them. |
| `src/dataset.py` | CSV decoding, expected schema, validation, mapping, quality report and analysis normalization. |
| `src/local_store.py` | Versioned upload bytes/manifests and privacy-minimized local prediction/query history helpers. |
| `src/database.py` | SQLite/MySQL adapters, schema setup, dataset upsert, analytics reads, parameterized search, restricted SQL and persistent dashboards/history/audit events. |
| `src/analytics.py` | Aggregate summaries, filters, grouped metrics, search and skill-gap calculations. |
| `src/ml.py` | Preprocessing, model comparisons, evaluation, optional tuning, version registration and inference. |
| `src/hf_service.py` | Optional authenticated Hugging Face chat-completion client and provider error handling. |
| `src/agent.py` | Fixed tool registry, validation, bounded orchestration, result inspection and persisted execution trace. |
| `src/reports.py` | CSV/Excel/PDF serialization and spreadsheet formula-injection neutralization. |
| `scripts/setup_local.py` | Explicit import/upsert and model training workflow invoked by `setup.ps1`. |

## Storage and persistence

- `dataset/raw/initial.csv` remains the original source file. Derived validated and analysis copies are stored separately.
- The default relational database is `database/campus_placement.db`. It stores normalized student, assessment, skill and placement records, plus dashboard definitions, SQL history, agent traces and audit events. Set MySQL variables in `.env` to switch adapters; the local fallback remains available when MySQL is not configured.
- Uploaded source files and manifests are stored under dataset version storage; models and evaluation reports are under `models/`. Prediction history is minimized and does not persist the submitted feature profile.
- Database writes happen on explicit import, save, delete, retrain or prediction/history operations. The app reads database records for analytics; the original CSV is not silently rewritten.

## ML design

Placement prediction uses scikit-learn pipelines with numeric imputation, category imputation/one-hot encoding, and logistic regression, decision tree and random forest classifiers. The held-out split is stratified and seeded. The report includes precision, recall, F1, ROC-AUC, average precision, confusion matrix and cross-validation F1. Optional grid search is limited to the training partition. Identifier, name and post-outcome fields are excluded. The reported probability is not calibrated.

Salary estimation uses placed rows with a positive target value and compares linear regression with random forest regression. The target is the dataset's original `salary_lpa` field; its real-world units are unknown. The raw data origin and `resume_score` scale are also unknown.

## AI and agent design

The optional Hugging Face service uses the Inference Providers chat-completions endpoint and sends the configured token only as an authorization header. Without a token, no network request is made; the agent uses a transparent deterministic intent router and real local tools. When available, the model can request only the declared tool set. The orchestrator bounds tool calls, validates arguments, feeds actual tool results back to the model and saves a trace. It never executes generated Python.

The SQL interface allows a single SELECT over approved analytics tables, binds value parameters, limits results and applies local time/resource controls. MySQL agent SQL requires a distinct read-only account. SQL validation is defense in depth; database credentials should still follow least privilege.

## Local launch and test entry points

- `run.ps1`: launches the existing Streamlit app at `127.0.0.1:8501` using the existing `.venv`.
- `setup.ps1`: installs pinned requirements, validates/imports the source dataset and trains both model families. It changes database/model state; run intentionally.
- `test.ps1`: checks dependency consistency, compiles app/modules/tests and runs pytest.
- `tests/`: isolated service tests and Streamlit `AppTest` coverage. Browser rendering is separately checked with the installed local Chromium when available.

## Security and known boundaries

The project is a local single-user app, without authentication or role-based access control. Secrets are environment/`.env` configuration and must stay private. No live MySQL or hosted model success is claimed without credentials and service access. Model artifacts use Python pickle and should be treated as trusted local files only. Dataset provenance, salary units and resume score semantics are unresolved; the models are not calibrated or causally interpretable.
