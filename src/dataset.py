"""CSV loading, validation and reporting without mutating source files."""
from __future__ import annotations

import csv
import json
import io
import math
from collections import Counter
from pathlib import Path
from typing import Iterable

EXPECTED_COLUMNS = [
    "student_id", "student_name", "cgpa", "branch", "college_tier",
    "python_skill", "dsa_skill", "ml_skill", "web_dev_skill", "coding_score",
    "communication_score", "aptitude_score", "internships", "projects", "backlogs",
    "resume_score", "skill_score", "placed", "company_type", "job_role", "salary_lpa",
]
NUMERIC_COLUMNS = set(EXPECTED_COLUMNS) - {"student_id", "student_name", "branch", "college_tier", "company_type", "job_role"}
BINARY_COLUMNS = {"python_skill", "dsa_skill", "ml_skill", "web_dev_skill", "placed"}
ALLOWED = {
    "branch": {"CSE", "Civil", "ECE", "EEE", "IT", "Mechanical"},
    "company_type": {"MNC", "Mid-size", "Startup", "Top Tech", "None"},
    "job_role": {"Analyst", "Data Scientist", "Software Engineer", "Web Developer", "None"},
    "college_tier": {"1", "2", "3"},
}
RANGES = {"cgpa": (0, 10), "coding_score": (0, 100), "communication_score": (0, 10),
          "aptitude_score": (0, 100), "internships": (0, 100), "projects": (0, 100),
          "backlogs": (0, 100), "placed": (0, 1)}
MAX_CSV_BYTES = 50 * 1024 * 1024
MAX_CSV_ROWS = 250_000


def load_csv(path_or_file) -> tuple[list[dict], list[str]]:
    if hasattr(path_or_file, "read"):
        size=getattr(path_or_file,"size",None)
        if size is not None and size>MAX_CSV_BYTES:
            raise ValueError(f"CSV uploads are limited to {MAX_CSV_BYTES//(1024*1024)} MB.")
        try:
            path_or_file.seek(0)
        except (AttributeError, OSError):
            pass
        payload=path_or_file.read()
        if isinstance(payload,bytes):
            try:payload=payload.decode("utf-8-sig")
            except UnicodeDecodeError as exc:raise ValueError("CSV upload must use UTF-8 or UTF-8 with BOM encoding.") from exc
        reader = csv.DictReader(io.StringIO(payload))
        rows = list(reader)
        if len(rows)>MAX_CSV_ROWS: raise ValueError(f"CSV files are limited to {MAX_CSV_ROWS:,} records.")
        return rows, list(reader.fieldnames or [])
    if Path(path_or_file).stat().st_size>MAX_CSV_BYTES:
        raise ValueError(f"CSV files are limited to {MAX_CSV_BYTES//(1024*1024)} MB.")
    with open(path_or_file, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows=list(reader)
        if len(rows)>MAX_CSV_ROWS: raise ValueError(f"CSV files are limited to {MAX_CSV_ROWS:,} records.")
        return rows, list(reader.fieldnames or [])


def _numeric(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (ValueError, TypeError):
        return None


def validate_dataset(rows: list[dict], columns: list[str]) -> dict:
    errors, warnings = [], []
    missing_columns = sorted(set(EXPECTED_COLUMNS) - set(columns))
    extra_columns = sorted(set(columns) - set(EXPECTED_COLUMNS))
    if missing_columns:
        errors.append({"type": "missing_columns", "columns": missing_columns})
    if extra_columns:
        warnings.append({"type": "unexpected_columns", "columns": extra_columns})
    missing = {c: sum(not str(r.get(c, "")).strip() for r in rows) for c in columns}
    missing = {c: n for c, n in missing.items() if n}
    if missing:
        errors.append({"type": "missing_values", "counts": missing})
    duplicate_rows = len(rows) - len({tuple(str(r.get(c, "")) for c in columns) for r in rows})
    duplicate_ids = 0
    if "student_id" in columns:
        ids = [r.get("student_id", "") for r in rows]
        duplicate_ids = len(ids) - len(set(ids))
    if duplicate_rows:
        errors.append({"type": "duplicate_rows", "count": duplicate_rows})
    if duplicate_ids:
        errors.append({"type": "duplicate_student_ids", "count": duplicate_ids})
    invalid_binary = {c: sorted({str(r.get(c)) for r in rows if str(r.get(c)) not in {"0", "1", "0.0", "1.0"}})[:10]
                      for c in BINARY_COLUMNS if c in columns}
    invalid_binary = {c: vals for c, vals in invalid_binary.items() if vals}
    if invalid_binary:
        errors.append({"type": "invalid_binary_values", "values": invalid_binary})
    invalid_numeric = {}
    for c in NUMERIC_COLUMNS & set(columns):
        bad = sum(_numeric(r.get(c)) is None for r in rows)
        if bad:
            invalid_numeric[c] = bad
    if invalid_numeric:
        errors.append({"type": "invalid_numeric_values", "counts": invalid_numeric})
    invalid_ranges = {}
    for c, (low, high) in RANGES.items():
        if c in columns:
            bad = sum(1 for r in rows if _numeric(r.get(c)) is not None and
                      not low <= _numeric(r.get(c)) <= high)
            if bad:
                invalid_ranges[c] = {"count": bad, "allowed_range": [low, high]}
    if invalid_ranges:
        errors.append({"type": "values_outside_known_ranges", "columns": invalid_ranges})
    unexpected = {}
    for c, allowed in ALLOWED.items():
        if c in columns:
            vals = sorted({str(r.get(c, "")) for r in rows} - allowed)
            if vals:
                unexpected[c] = vals[:20]
    if unexpected:
        warnings.append({"type": "unexpected_categories", "values": unexpected})
    outliers = {}
    for c in (NUMERIC_COLUMNS - BINARY_COLUMNS) & set(columns):
        values = sorted(v for v in (_numeric(r.get(c)) for r in rows) if v is not None)
        if len(values) < 4:
            continue
        q1, q3 = values[len(values)//4], values[(3*len(values))//4]
        spread = q3 - q1
        low, high = q1 - 1.5*spread, q3 + 1.5*spread
        count = sum(v < low or v > high for v in values)
        if count:
            outliers[c] = {"count": count, "lower_fence": round(low, 3), "upper_fence": round(high, 3)}
    if outliers:
        warnings.append({"type": "potential_outliers_iqr", "columns": outliers,
                         "note": "Flagged for review only; no values were changed."})
    if {"placed", "salary_lpa"} <= set(columns):
        if any(_numeric(r["salary_lpa"]) not in (0, None) for r in rows if str(r["placed"]) in {"0", "0.0"}):
            warnings.append({"type": "unplaced_nonzero_salary"})
    if {"placed", "company_type", "job_role"} <= set(columns):
        convention = sum(1 for r in rows if str(r["placed"]) in {"0", "0.0"} and
                         str(r["company_type"]).strip() == "None" and str(r["job_role"]).strip() == "None")
        if convention:
            warnings.append({"type": "literal_none_categories", "count": convention,
                             "note": "Text 'None' is preserved; it may represent unavailable outcomes."})
    return {"rows": len(rows), "columns": len(columns), "column_names": columns,
            "missing_values": missing, "duplicate_rows": duplicate_rows,
            "duplicate_student_ids": duplicate_ids, "errors": errors, "warnings": warnings,
            "valid": not errors}


def quality_report(rows: list[dict], columns: list[str]) -> dict:
    report = validate_dataset(rows, columns)
    report["numeric_summary"] = {}
    for c in NUMERIC_COLUMNS & set(columns):
        vals = sorted(v for v in (_numeric(r.get(c)) for r in rows) if v is not None)
        if vals:
            report["numeric_summary"][c] = {"min": vals[0], "max": vals[-1],
                "mean": round(sum(vals)/len(vals), 4), "count": len(vals)}
    if "placed" in columns:
        report["placement_counts"] = dict(Counter(r.get("placed") for r in rows))
    return report


def apply_column_mapping(rows: list[dict], columns: list[str], mapping: dict[str, str]) -> list[dict]:
    """Map uploaded source headers into the canonical schema without changing source bytes."""
    missing=set(EXPECTED_COLUMNS)-set(mapping)
    if missing:raise ValueError("Map every required field before import: "+", ".join(sorted(missing)))
    selected=[mapping[column] for column in EXPECTED_COLUMNS]
    if len(selected)!=len(set(selected)):raise ValueError("Each source column can map to only one required field.")
    if any(source not in columns for source in selected):raise ValueError("A mapped source column is not present in this CSV.")
    return [{canonical:row.get(mapping[canonical],"") for canonical in EXPECTED_COLUMNS} for row in rows]


def write_report(report: dict, destination: str | Path) -> Path:
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return path


def clean_for_analysis(rows: Iterable[dict]) -> list[dict]:
    """Parse numeric fields for analysis; retain all records and do not alter source."""
    result = []
    for row in rows:
        converted = dict(row)
        for col in NUMERIC_COLUMNS:
            if col in converted:
                value = _numeric(converted[col])
                if value is None:
                    raise ValueError(f"Invalid numeric value in {col}")
                converted[col] = int(value) if value.is_integer() else value
        result.append(converted)
    return result
