# MySQL setup on Windows

The checked-in application can start without MySQL using the bundled SQLite fallback. To activate MySQL locally:

1. Install and start MySQL Server 8.x, then open a MySQL client using your administrator account.
   On Windows, the current Winget package can be installed from the integrated terminal with `winget install --id Oracle.MySQL --exact --source winget`. Follow its setup prompts and set a local administrator password; never put that password into source code.
2. Run `database/schema_mysql.sql` to create the database and application tables.
3. Create a separate least-privilege reader account. Replace the password placeholder before running:

```sql
CREATE USER 'campus_ai_reader'@'localhost' IDENTIFIED BY 'REPLACE_WITH_A_LONG_RANDOM_PASSWORD';
GRANT SELECT ON campus_placement.students TO 'campus_ai_reader'@'localhost';
GRANT SELECT ON campus_placement.assessments TO 'campus_ai_reader'@'localhost';
GRANT SELECT ON campus_placement.student_skills TO 'campus_ai_reader'@'localhost';
GRANT SELECT ON campus_placement.placement_records TO 'campus_ai_reader'@'localhost';
```

4. Configure `.env` with a write-capable import account as `DB_USER` / `DB_PASSWORD` and the read-only account as `AI_DB_USER` / `AI_DB_PASSWORD`. Keep `.env` local and untracked.
5. Run `python scripts/setup_local.py`. It validates and transactionally upserts the dataset, trains the model artifacts, and prints the selected DB backend.
6. Restart Streamlit and confirm Settings reports `MySQL` and 9,000 records.

The SQL assistant tool intentionally refuses MySQL queries until the separate reader account has been configured. Dataset uploads/imports require write access, so they use the DB account configured for application ingestion.
