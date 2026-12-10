"""Small local manifests for source versions, saved views/queries, and histories."""
from __future__ import annotations
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def atomic_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)


def quality_score(report: dict) -> tuple[int, list[str]]:
    """Rule-based 0-100 checklist score; this is not a statistical quality claim."""
    score = 100
    reasons = []
    rows = max(1, int(report.get("rows", 0)))
    missing = sum(report.get("missing_values", {}).values())
    if missing:
        penalty = min(25, round(25 * missing / max(1, rows * max(1, report.get("columns", 1)))))
        score -= max(1, penalty); reasons.append(f"Missing values: −{max(1, penalty)} points")
    for key, penalty in (("duplicate_rows", 10), ("duplicate_student_ids", 15)):
        if report.get(key, 0):
            score -= penalty; reasons.append(f"{key.replace('_', ' ').title()}: −{penalty} points")
    errors = report.get("errors", [])
    for error in errors:
        kind = error.get("type")
        if kind in {"missing_columns", "invalid_numeric_values", "invalid_binary_values", "values_outside_known_ranges"}:
            score -= 10; reasons.append(f"{kind.replace('_', ' ').title()}: −10 points")
    for warning in report.get("warnings", []):
        kind = warning.get("type")
        if kind == "potential_outliers_iqr":
            score -= 5; reasons.append("Potential outliers need review: −5 points")
        elif kind == "unexpected_categories":
            score -= 5; reasons.append("Unexpected categories: −5 points")
        elif kind == "unexpected_columns":
            score -= 3; reasons.append("Extra columns: −3 points")
        elif kind == "unplaced_nonzero_salary":
            score -= 5; reasons.append("Unplaced salary values need review: −5 points")
    if not reasons:
        reasons.append("All configured validation checks passed.")
    return max(0, min(100, score)), reasons


def _safe_filename(filename: str) -> str:
    name = Path(filename).name
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(name).stem).strip("._-") or "dataset"
    return stem[:80] + ".csv"


def dataset_versions() -> list[dict]:
    path = ROOT / "dataset" / "processed" / "versions.json"
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def register_existing_dataset(source_path: Path, report: dict, *, imported: bool,
                              import_count: int | None = None) -> dict:
    """Record an existing project source without copying or modifying it."""
    payload=source_path.read_bytes()
    digest=hashlib.sha256(payload).hexdigest()
    versions=dataset_versions()
    existing=next((v for v in versions if v["sha256"]==digest),None)
    if existing:
        if imported:
            existing.update({"imported":True,"imported_at":datetime.now(timezone.utc).isoformat(),
                             "imported_rows":import_count})
            atomic_json(ROOT/"dataset"/"processed"/"versions.json",versions)
        return existing
    score,reasons=quality_score(report)
    record={"version":"source_"+digest[:12],"original_filename":source_path.name,
        "source_path":str(source_path.relative_to(ROOT)),"sha256":digest,
        "created_at":datetime.now(timezone.utc).isoformat(),"rows":report.get("rows",0),
        "columns":report.get("columns",0),"quality_score":score,"quality_reasons":reasons,
        "valid":report.get("valid",False),"imported":imported,
        "imported_at":datetime.now(timezone.utc).isoformat() if imported else None,
        "imported_rows":import_count}
    versions.append(record)
    atomic_json(ROOT/"dataset"/"processed"/"versions.json",versions)
    return record


def archive_dataset(upload_bytes: bytes, filename: str, report: dict, *, imported: bool = False,
                    import_count: int | None = None, column_mapping: dict | None = None) -> dict:
    digest = hashlib.sha256(upload_bytes).hexdigest()
    path = ROOT / "dataset" / "processed" / "versions.json"
    versions = dataset_versions()
    existing = next((v for v in versions if v["sha256"] == digest), None)
    if existing:
        if imported:
            existing.update({"imported": True, "imported_at": datetime.now(timezone.utc).isoformat(),
                             "imported_rows": import_count,"column_mapping":column_mapping or {}})
            atomic_json(path, versions)
        return existing
    version_id = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + digest[:8]
    target = ROOT / "dataset" / "raw" / "uploads" / version_id / _safe_filename(filename)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(upload_bytes)
    score, reasons = quality_score(report)
    record = {"version": version_id, "original_filename": Path(filename).name,
        "source_path": str(target.relative_to(ROOT)), "sha256": digest,
        "created_at": datetime.now(timezone.utc).isoformat(), "rows": report.get("rows", 0),
        "columns": report.get("columns", 0), "quality_score": score, "quality_reasons": reasons,
        "valid": report.get("valid", False), "imported": imported,
        "imported_at": datetime.now(timezone.utc).isoformat() if imported else None,
        "imported_rows": import_count,"column_mapping":column_mapping or {}}
    versions.append(record)
    atomic_json(path, versions)
    return record


def saved_items(kind: str) -> list[dict]:
    if kind not in {"queries", "views"}:
        raise ValueError("Unsupported saved item collection.")
    path = ROOT / "database" / f"saved_{kind}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def save_item(kind: str, name: str, payload: dict) -> dict:
    if kind not in {"queries", "views"}:
        raise ValueError("Unsupported saved item collection.")
    safe_name = re.sub(r"[^A-Za-z0-9 _-]+", "", name).strip()[:60]
    if not safe_name:
        raise ValueError("Enter a name using letters or numbers.")
    items = saved_items(kind)
    existing = next((item for item in items if item["name"].casefold() == safe_name.casefold()), None)
    record = {"id": existing["id"] if existing else str(uuid4()), "name": safe_name,
              "updated_at": datetime.now(timezone.utc).isoformat(), **payload}
    if existing:
        items[items.index(existing)] = record
    else:
        items.append(record)
    atomic_json(ROOT / "database" / f"saved_{kind}.json", items)
    return record


def delete_item(kind: str, item_id: str) -> bool:
    if kind not in {"queries","views"}:raise ValueError("Unsupported saved item collection.")
    items=saved_items(kind);remaining=[item for item in items if item.get("id")!=item_id]
    if len(remaining)==len(items):return False
    atomic_json(ROOT/"database"/f"saved_{kind}.json",remaining);return True


def append_prediction_history(kind: str, result: dict) -> dict:
    if kind not in {"placement", "salary"}:
        raise ValueError("Prediction type must be placement or salary.")
    path = ROOT / "models" / "prediction_history.jsonl"
    entry = {"created_at": datetime.now(timezone.utc).isoformat(), "kind": kind,
             "model": result.get("model"),
             "prediction": result.get("prediction"),
             "score": result.get("probability") if kind == "placement" else result.get("estimate_salary_lpa_field"),
             "disclaimer": result.get("disclaimer")}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def prediction_history(limit: int = 100) -> list[dict]:
    path = ROOT / "models" / "prediction_history.jsonl"
    if not path.exists():
        return []
    entries = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return entries[-max(1, min(limit, 500)):][::-1]
