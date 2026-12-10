# Viva questions and answers

**Why exclude student ID and name?** They identify records and do not represent generalizable pre-placement signals; IDs can create memorization and privacy risk.

**How is target leakage prevented?** Placement inputs exclude post-outcome company, role, salary and the target itself. Salary training uses placed records only and excludes salary from predictors.

**Why use F1 and ROC-AUC?** The outcome is imbalanced. Accuracy can hide poor recall for the minority class; precision, recall, F1, ROC-AUC and the confusion matrix reveal different error tradeoffs.

**Does a skill cause placement?** No. The app reports observed associations only. Dataset origin and confounders are unknown.

**Are salary values really LPA?** Unknown. The target is retained without reinterpretation; estimates use the raw `salary_lpa` scale and are labeled accordingly.

**What makes the assistant agentic?** It selects a registered tool, executes a real database/analytics/ML/search/report operation, observes that result, then creates a grounded response and logs the operation. Tool code is allowlisted and does not execute generated code.

**Does it require Hugging Face?** The hosted language layer needs a token with Inference Providers permission. Core tools and fallback response work locally without one. Provider availability/quotas are external dependencies.

**Why use SQLite if MySQL was requested?** SQLite permits a first local run without a database server. The app has a MySQL adapter and schema. A real MySQL connection still needs a MySQL Server service and account credentials configured in `.env`.
