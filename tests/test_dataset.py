import csv
from io import StringIO
from io import BytesIO
from pathlib import Path
from src.dataset import load_csv, validate_dataset, quality_report, clean_for_analysis, apply_column_mapping

ROOT=Path(__file__).resolve().parents[1]

def test_initial_dataset_validation_and_quality():
    rows, columns=load_csv(ROOT/"dataset"/"raw"/"initial.csv")
    report=quality_report(rows,columns)
    assert (report["rows"],report["columns"])==(9000,21)
    assert report["valid"] is True
    assert report["duplicate_student_ids"]==0
    assert report["placement_counts"]=={"1":7702,"0":1298}
    assert any(w["type"]=="literal_none_categories" for w in report["warnings"])

def test_validation_flags_missing_duplicate_and_bad_binary():
    rows, cols=load_csv(ROOT/"dataset"/"raw"/"initial.csv")
    altered=[dict(rows[0]),dict(rows[0]),dict(rows[0])]
    altered[2]["placed"]="9"
    result=validate_dataset(altered,cols)
    types={x["type"] for x in result["errors"]}
    assert {"duplicate_rows","duplicate_student_ids","invalid_binary_values"} <= types

def test_csv_loader_does_not_mutate_input():
    source=ROOT/"dataset"/"raw"/"initial.csv"
    before=source.stat().st_size
    rows, cols=load_csv(source)
    clean_for_analysis(rows)
    assert source.stat().st_size==before

def test_csv_upload_size_limit():
    upload=StringIO("a\n1\n")
    upload.size=60*1024*1024
    try: load_csv(upload)
    except ValueError as exc: assert "50 MB" in str(exc)
    else: raise AssertionError("Oversized CSV should be rejected")

def test_binary_streamlit_upload_decodes_csv_and_rejects_unknown_encoding():
    rows,columns=load_csv(BytesIO(b"\xef\xbb\xbfstudent_id,cgpa\r\nS1,8.4\r\n"))
    assert columns==["student_id","cgpa"] and rows==[{"student_id":"S1","cgpa":"8.4"}]
    try:load_csv(BytesIO(b"student_id\n\xff"))
    except ValueError as exc:assert "UTF-8" in str(exc)
    else:raise AssertionError("Invalid uploaded encodings must produce a clear validation error")

def test_schema_mapping_requires_all_fields_and_unique_sources():
    rows=[{"sid":"S1","name":"Ada","gpa":"8"}]
    mapping={"student_id":"sid","student_name":"name","cgpa":"gpa"}
    all_columns=["sid","name","gpa",*mapping.values()]
    try:apply_column_mapping(rows,all_columns,mapping)
    except ValueError as exc:assert "Map every required field" in str(exc)
    else:raise AssertionError("Incomplete schema mapping must fail")
    mapping.update({column:column for column in __import__("src.dataset",fromlist=["EXPECTED_COLUMNS"]).EXPECTED_COLUMNS[3:]})
    mapped=apply_column_mapping(rows,["sid","name","gpa",*mapping.values()],mapping)
    assert mapped[0]["student_id"]=="S1" and mapped[0]["cgpa"]=="8"
    mapping["branch"]="sid"
    try:apply_column_mapping(rows,["sid","name","gpa"],mapping)
    except ValueError as exc:assert "only one required field" in str(exc)
    else:raise AssertionError("Duplicate source mapping must fail")
