# Verification report

Executed locally on Windows / Python 3.12.10 on 2026-12-10 using the existing `.venv`.

| Check | Actual result |
|---|---|
| `setup.ps1` | Passed: pinned dependencies satisfied; `pip check` clean; 9,000 rows imported to SQLite; models trained and versioned. |
| `test.ps1` | **24 passed**. |
| `python -m compileall -q app.py src scripts tests` | Passed through `test.ps1`. |
| AppTest navigation | All 20 pages registered and all 20 render without exceptions. |
| Dataset upload UI | Multiple CSV upload tested; binary UTF-8 upload parser, mapping validation and invalid encoding paths tested. |
| SQL Lab UI | Parameter-bound SELECT execution and Excel result download control tested. Query safety and persistent success/error history tested against SQLite. |
| Dashboard UI | Save action tested through AppTest; database CRUD tests cover update/rename, duplicate and delete. |
| Agent UI | Natural-language local task submitted and persistent history inspected in a separate AppTest run. Backend multi-step model-selected tool loop tested with a deterministic test double. |
| CSV/XLSX/PDF reports | Formula-safe CSV; XLSX ZIP structure and formula-safety; PDF signature; report files tested. |
| Local HTTP app | `run.ps1` serves `http://127.0.0.1:8501`; `/` returned HTTP 200 and `/_stcore/health` returned HTTP 200 with `ok`. |
| SQLite | Real local connection ping succeeded; schema is available; database contains 9,000 student rows. |
| MySQL | Live connection not tested: MySQL Server/service and credentials are not configured. Adapter/schema and connection UI exist. |
| Hugging Face | Live hosted request not tested: `HF_TOKEN` is absent. Missing-token and simulated HTTP 429 error paths are tested; no hosted success is claimed. |

## Full-data model results

Placement training uses a seeded stratified 80/20 split (7,200 train / 1,800 test) plus 3-fold cross-validation. Feature preprocessing is fit within pipelines. Random Forest was selected using held-out F1, then ROC-AUC. Metrics describe this dataset only.

| Classifier | Accuracy | Precision | Recall | F1 | ROC-AUC | CV F1 mean |
|---|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.9028 | 0.9844 | 0.9006 | 0.9407 | 0.9717 | 0.9305 |
| Decision Tree | 0.8406 | 0.9651 | 0.8442 | 0.9006 | 0.9059 | 0.8946 |
| Random Forest | 0.9161 | 0.9478 | 0.9545 | 0.9511 | 0.9564 | 0.9452 |

When optional tuning is selected in the UI, a small GridSearchCV runs on the training partition; the final test partition remains held out. The model/version manifest stores per-version evaluation metrics.

Salary regression used placed records only (7,702 trainable rows; 1,541 test rows). Random Forest Regressor was selected by lowest MAE. The `salary_lpa` unit is unverified.

| Regressor | MAE | RMSE | R2 |
|---|---:|---:|---:|
| Linear Regression | 10.0859 | 12.4906 | 0.4377 |
| Random Forest Regressor | 7.9930 | 10.3021 | 0.6175 |

The raw dataset origin is unverified; `resume_score` scale is unverified. Neither model score guarantees a real placement or salary.
