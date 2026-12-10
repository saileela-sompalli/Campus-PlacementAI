"""Validate and stage the source CSV, import it, and fit both model families."""
from __future__ import annotations
import csv, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.dataset import load_csv, quality_report, validate_dataset, clean_for_analysis
from src.database import get_database
from src.ml import train_placement, train_salary
from src.local_store import register_existing_dataset

def write_rows(path, rows, columns):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",newline="",encoding="utf-8-sig") as f:
        writer=csv.DictWriter(f,fieldnames=columns,extrasaction="ignore"); writer.writeheader(); writer.writerows(rows)

def main():
    source=ROOT/"dataset"/"raw"/"initial.csv"
    rows,columns=load_csv(source)
    report=quality_report(rows,columns)
    (ROOT/"dataset"/"processed").mkdir(parents=True,exist_ok=True)
    (ROOT/"dataset"/"processed"/"initial_quality_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    if not report["valid"]:
        raise SystemExit("Validation errors found; no import or training performed.")
    register_existing_dataset(source,report,imported=False)
    write_rows(ROOT/"dataset"/"processed"/"initial_validated.csv",rows,columns)
    normalized=clean_for_analysis(rows)
    write_rows(ROOT/"dataset"/"cleaned"/"initial_analysis.csv",normalized,columns)
    db=get_database()
    try:
        imported=db.import_rows(rows)
        register_existing_dataset(source,report,imported=True,import_count=imported)
        print("Database:",db.health())
    finally: db.close()
    print(f"Imported/upserted records: {imported}")
    placement=train_placement(normalized,ROOT/"models",cross_validate=True)
    salary=train_salary(normalized,ROOT/"models")
    print("Placement evaluation summary:")
    for name,metrics in placement["models"].items():
        print(name, {k:round(metrics[k],4) for k in ("accuracy","precision","recall","f1","roc_auc","average_precision","cv_f1_mean")})
    print("Selected placement model:",placement["chosen_model"])
    print("Salary evaluation summary:")
    for name,metrics in salary["models"].items(): print(name,{k:round(v,4) for k,v in metrics.items()})
    print("Selected salary model:",salary["chosen_model"])
    print("Quality:",f"{report['rows']} rows, {report['columns']} columns, {len(report['errors'])} blocking errors, {len(report['warnings'])} warnings")

if __name__=="__main__": main()
