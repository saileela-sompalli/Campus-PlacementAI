# Architecture and data flow

```mermaid
flowchart LR
  CSV[Raw CSV, read-only] --> V[Validation and quality report]
  V --> P[Processed and analysis copies]
  V --> DB[(MySQL configured / SQLite local fallback)]
  DB --> A[Analytics, filters, search, SQL Lab, reports]
  DB --> BI[Saved dashboards, query history, agent traces]
  P --> M[Preprocessing pipelines and model training]
  M --> ART[Local trained model artifacts and evaluation JSON]
  ART --> UI[Streamlit prediction pages]
  A --> TOOLS[Allowlisted agent tools]
  UI --> TOOLS
  TOOLS <--> HF[Hugging Face Inference Providers, optional]
  TOOLS --> LOG[(Persistent execution trace)]
```

The CSV validator checks the expected 21-column schema, missing/invalid types, binary fields, categories, duplicates, and IQR outliers. Outliers are reported only. Database tables separate student descriptors, assessment values, binary skills, and placement outcomes. Analytics reads from the database; the local SQLite backend makes the application runnable when a MySQL server is absent, while the same service supports MySQL through environment variables.

The model pipeline never receives IDs, names, company type, job role, salary target, or placement outcome as placement predictors. Salary models fit placed rows only. Agent tools are a fixed Python registry. SQL calls must be a single SELECT using approved tables and a bounded row count. SQLite queries open a read-only connection; MySQL AI queries require a separately configured account with SELECT privileges. Tool code does not execute generated Python or mutations. Report and dataset import operations are initiated in their pages, not by arbitrary AI SQL.

Dashboard definitions, SQL outcomes and agent execution traces are stored in the active relational database. Uploaded source versions and their schema mapping/checksums are stored as local source files plus a manifest. The SQL Lab binds user values as driver parameters; query text passes a SELECT/table allowlist and row/time bounds. Agent orchestration has a maximum of six tool calls per task and stores a trace summary without prediction profile fields.

## ER model

```mermaid
erDiagram
 STUDENTS ||--|| ASSESSMENTS : has
 STUDENTS ||--|| STUDENT_SKILLS : demonstrates
 STUDENTS ||--o| PLACEMENT_RECORDS : receives
 STUDENTS { string student_id PK string student_name string branch string college_tier float cgpa }
 ASSESSMENTS { string student_id PK float coding_score float communication_score float aptitude_score int internships int projects int backlogs float resume_score int skill_score }
 STUDENT_SKILLS { string student_id PK int python_skill int dsa_skill int ml_skill int web_dev_skill }
 PLACEMENT_RECORDS { string student_id PK int placed string company_type string job_role float salary_lpa }
```

No date column exists, so time trend charts are intentionally absent. Student IDs/names are not shown in assistant search results or used for training.

## Use-case sketch

```mermaid
flowchart LR
  Student[Student / analyst] --> Browse[View filtered analytics]
  Student --> Validate[Validate a CSV]
  Student --> Search[Search permitted fields]
  Student --> Predict[Request placement or salary estimate]
  Student --> Chat[Ask analytics assistant]
  Chat --> Tools[Run allowlisted data tools]
  Tools --> Report[Create and download report]
  Admin[Project administrator] --> Configure[Configure MySQL / HF token]
  Admin --> Import[Import validated dataset]
```
