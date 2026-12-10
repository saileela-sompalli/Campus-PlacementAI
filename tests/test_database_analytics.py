from pathlib import Path
from src import database
from src.database import Database
from src.dataset import load_csv
from src.analytics import summarize, grouped_placement, search

ROOT=Path(__file__).resolve().parents[1]

def db_with_data(tmp_path, monkeypatch):
    monkeypatch.setattr(database,"SQLITE_PATH",tmp_path/"test.db")
    db=Database().connect(); db.setup()
    rows,_=load_csv(ROOT/"dataset"/"raw"/"initial.csv")
    db.import_rows(rows[:250])
    return db,rows[:250]

def test_database_import_records_and_analytics(tmp_path, monkeypatch):
    db,rows=db_with_data(tmp_path,monkeypatch)
    try:
        assert db.health()["students"]==250
        assert db.test_connection() is True
        assert {item["table_name"] for item in db.schema()} >= {"students", "assessments", "student_skills", "placement_records", "agent_executions", "dashboard_definitions", "sql_query_history", "audit_events"}
        assert db.read_only_query("SELECT branch FROM students WHERE branch = ? LIMIT 5",parameters=["CSE"])
        assert db.read_only_query("SELECT branch FROM students WHERE branch = ?",parameters=["CSE' OR '1'='1"])==[]
        actual=db.records()
        summary=summarize(actual)
        assert summary["total_students"]==250
        assert len(grouped_placement(actual,"branch"))>=1
        assert len(search(actual,"CSE","Branches"))>0
        assert search(actual,"Python")[0]["matched_skill"]=="Python"
        assert search(actual,rows[0]["student_name"],"Students")==[]
        assert search(actual,"placement percentage")[0]["result_type"]=="placement_statistics"
        assert db.search_records(rows[0]["student_id"],"Students")
        assert db.search_records("Python","Skills")
        assert db.search_records("S0' OR 1=1 --","Students")==[]
    finally: db.close()

def test_read_only_sql_rejects_mutation_and_unapproved_tables(tmp_path, monkeypatch):
    db,_=db_with_data(tmp_path,monkeypatch)
    try:
        assert db.read_only_query("SELECT branch FROM students LIMIT 2")
        for sql in ("DELETE FROM students","SELECT * FROM sqlite_master","SELECT * FROM students; DROP TABLE students",
                    "SELECT student_name FROM students","SELECT * FROM students"):
            try: db.read_only_query(sql)
            except ValueError: pass
            else: raise AssertionError(f"Unsafe query accepted: {sql}")
    finally: db.close()

def test_persistent_dashboard_agent_and_query_history(tmp_path,monkeypatch):
    monkeypatch.setattr(database,"SQLITE_PATH",tmp_path/"audit.db")
    db=Database().connect();db.setup()
    try:
        dashboard_id=db.save_dashboard("Placement dashboard",{"group_by":"branch","metrics":["Placement rate"]})
        assert db.dashboard_definitions()[0]["definition"]["group_by"]=="branch"
        db.save_dashboard("Placement dashboard",{"group_by":"college_tier"})
        assert len(db.dashboard_definitions())==1
        assert db.dashboard_definitions()[0]["dashboard_id"]==dashboard_id
        db.save_dashboard("Placement dashboard copy",{"group_by":"branch"})
        db.save_dashboard("Renamed dashboard",{"group_by":"branch"},dashboard_id)
        assert {x["name"] for x in db.dashboard_definitions()}=={"Renamed dashboard","Placement dashboard copy"}
        assert db.delete_dashboard(dashboard_id) and len(db.dashboard_definitions())==1
        db.save_agent_execution({"execution_id":"run-1","time":"2026-01-01T00:00:00Z","request":"summary",
            "tools":["dataset_analysis"],"status":"success","steps":[{"step":1,"status":"success"}],"final_response":"ok"})
        history=db.agent_executions()
        assert history[0]["request"]=="summary" and history[0]["trace"][0]["step"]==1
        db.save_sql_history("SELECT branch FROM students WHERE branch = ?",["CSE"],5)
        assert db.sql_history()[0]["parameters"]==["CSE"]
        db.save_sql_history("DELETE FROM students",[],None,"error","blocked")
        assert db.sql_history()[0]["status"]=="error"
        db.record_audit_event("dashboard_saved",details={"name":"Demo"})
        assert db.recent_audit_events()[0]["details"]["name"]=="Demo"
    finally:db.close()


def test_read_only_sql_blocks_alias_wildcard_and_comma_tables(tmp_path, monkeypatch):
    db, _ = db_with_data(tmp_path, monkeypatch)
    try:
        assert db.read_only_query("SELECT\nbranch FROM students LIMIT 1")
        assert db.read_only_query("SELECT COUNT(*) AS n FROM students")[0]["n"] == 250
        for bad in ("SELECT s.* FROM students s", "SELECT branch FROM students, sqlite_master"):
            try:
                db.read_only_query(bad)
            except ValueError:
                pass
            else:
                raise AssertionError(f"Unsafe query accepted: {bad}")
    finally:
        db.close()
