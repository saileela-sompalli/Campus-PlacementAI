import json
from unittest.mock import patch, Mock
from src import database
from src.database import Database
from src.dataset import load_csv
from src.agent import PlacementAgent
from src.hf_service import HuggingFaceService
from src.reports import csv_report,excel_report,pdf_report

class NoLLM:
    configured=False

def test_agent_runs_grounded_tool_and_activity_log(tmp_path,monkeypatch):
    monkeypatch.setattr(database,"SQLITE_PATH",tmp_path/"agent.db")
    db=Database().connect(); db.setup()
    rows,_=load_csv("dataset/raw/initial.csv"); db.import_rows(rows[:250])
    try:
        agent=PlacementAgent(db=db,report_dir=tmp_path/"reports",llm=NoLLM())
        result=agent.ask("What is the overall placement percentage?")
        assert result["tool"]=="dataset_analysis"
        assert result["activity"]["status"]=="success"
        assert "250 students" in result["answer"]
        report=agent.run_tool("report_generation",{"format":"all"})
        assert set(report)=={"csv","excel","pdf"}
        assert all(__import__("pathlib").Path(p).exists() for p in report.values())
    finally: db.close()

def test_report_outputs_and_llm_missing_token():
    assert csv_report([{"students":2}]).startswith("students")
    assert "'=1+1" in csv_report([{"unsafe":"=1+1"}])
    assert pdf_report("Test",{"students":2}).startswith(b"%PDF")
    from zipfile import ZipFile,is_zipfile
    xlsx=excel_report([{"unsafe":"=1+1"}],"Test")
    assert is_zipfile(__import__("io").BytesIO(xlsx))
    with ZipFile(__import__("io").BytesIO(xlsx)) as archive:
        sheet=archive.read("xl/worksheets/sheet1.xml").decode()
        strings=archive.read("xl/sharedStrings.xml").decode()
        assert "<f>" not in sheet and "'=1+1" in strings
    try: HuggingFaceService(token="").complete([])
    except RuntimeError as exc: assert "HF_TOKEN" in str(exc)
    else: raise AssertionError("Missing credentials must fail clearly")

def test_agent_executes_llm_selected_tools_more_than_once(tmp_path,monkeypatch):
    monkeypatch.setattr(database,"SQLITE_PATH",tmp_path/"multi.db")
    db=Database().connect(); db.setup()
    rows,_=load_csv("dataset/raw/initial.csv"); db.import_rows(rows[:200])
    class ToolLLM:
        configured=True
        def __init__(self): self.calls=0
        def complete(self,messages,tools=None):
            self.calls+=1
            if self.calls==1:
                return {"tool_calls":[{"id":"1","function":{"name":"dataset_analysis","arguments":"{\"group_by\":\"branch\"}"}}]}
            if self.calls==2:
                return {"tool_calls":[{"id":"2","function":{"name":"report_generation","arguments":"{\"format\":\"both\"}"}}]}
            return {"content":"The branch analysis and downloadable reports are ready."}
    try:
        llm=ToolLLM(); agent=PlacementAgent(db=db,report_dir=tmp_path/"reports",llm=llm)
        answer=agent.ask("Compare branch placement and make a report")
        assert answer["tools"]==["dataset_analysis","report_generation"]
        assert answer["activity"]["status"]=="success"
        assert llm.calls==3
        stored=db.agent_executions()
        assert stored and stored[0]["selected_tools"]==["dataset_analysis","report_generation"]
        assert len(stored[0]["trace"])==2
    finally: db.close()

def test_huggingface_rate_limit_error_is_clear():
    response=Mock(status_code=429)
    with patch("src.hf_service.requests.post",return_value=response):
        try: HuggingFaceService(token="hf_test").complete([])
        except RuntimeError as exc: assert "rate limit" in str(exc)
        else: raise AssertionError("429 should become a clear rate-limit message")

def test_agent_discards_unverified_llm_answer_when_no_tool_was_executed(tmp_path,monkeypatch):
    monkeypatch.setattr(database,"SQLITE_PATH",tmp_path/"grounded.db")
    db=Database().connect();db.setup();rows,_=load_csv("dataset/raw/initial.csv");db.import_rows(rows[:120])
    class NoToolLLM:
        configured=True
        def complete(self,messages,tools=None):return {"content":"The placement rate is 100%; I did not inspect the data."}
    try:
        result=PlacementAgent(db=db,llm=NoToolLLM()).ask("What is the placement rate?")
        assert "100%" not in result["answer"]
        assert result["tools"]==["dataset_analysis"]
        assert result["activity"]["status"]=="success"
    finally:db.close()

def test_prediction_tool_validates_profile_ranges_and_forbids_post_outcome_fields():
    from src.agent import PlacementAgent
    profile={"cgpa":8.2,"branch":"CSE","college_tier":"1","python_skill":1,"dsa_skill":1,
             "ml_skill":0,"web_dev_skill":1,"coding_score":70,"communication_score":8,
             "aptitude_score":75,"internships":2,"projects":4,"backlogs":0,"resume_score":65,"skill_score":3}
    assert PlacementAgent._validate_student(profile)==profile
    for change,expected in [({"cgpa":12},"cgpa must be between"),("student_id","Identifiers and post-placement")]:
        candidate=dict(profile)
        if isinstance(change,dict):candidate.update(change)
        else:candidate[change]="S1"
        try:PlacementAgent._validate_student(candidate)
        except ValueError as exc:assert expected in str(exc)
        else:raise AssertionError("Invalid/leaky profile must be rejected")


def test_validate_student_accepts_csv_string_skills_and_rejects_invalid_strings():
    csv_row = {"cgpa":"8.2","branch":"CSE","college_tier":"1","python_skill":"1","dsa_skill":"0",
               "ml_skill":"1.0","web_dev_skill":"0.0","coding_score":"70","communication_score":"8",
               "aptitude_score":"75","internships":"2","projects":"4","backlogs":"0","resume_score":"65","skill_score":"2"}
    validated = PlacementAgent._validate_student(csv_row)
    assert validated["python_skill"] == 1 and validated["dsa_skill"] == 0
    assert validated["ml_skill"] == 1 and validated["web_dev_skill"] == 0
    bad = dict(csv_row, python_skill="2")
    try:
        PlacementAgent._validate_student(bad)
    except ValueError as exc:
        assert "0 or 1" in str(exc)
    else:
        raise AssertionError("Invalid binary string must be rejected")


def test_agent_local_multi_step_plan_and_top_salary_sql(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "SQLITE_PATH", tmp_path / "plan.db")
    db = Database().connect(); db.setup()
    rows, _ = load_csv("dataset/raw/initial.csv"); db.import_rows(rows[:250])
    try:
        agent = PlacementAgent(db=db, report_dir=tmp_path / "reports", llm=NoLLM())
        multi = agent.ask("Compare placement by branch, inspect the model metrics, then prepare a report.")
        assert "dataset_analysis" in multi["tools"]
        assert "report_generation" in multi["tools"]
        assert multi["activity"]["status"] in {"success", "partial_success"}
        top = agent.ask("Who got highest placement")
        assert top["tools"] == ["sql_analytics"]
        assert "salary_lpa" in top["answer"]
        assert "student_name" not in top["answer"]
    finally:
        db.close()


def test_reports_empty_excel_and_long_pdf_pagination():
    from io import BytesIO
    from zipfile import is_zipfile
    empty_xlsx = excel_report([], "Empty")
    assert is_zipfile(BytesIO(empty_xlsx))
    long_summary = {f"metric_{i}": float(i) * 1.25 for i in range(55)}
    long_notes = [" ".join(["limitation"] * 25) for _ in range(8)]
    pdf_bytes = pdf_report("Long Report", long_summary, notes=long_notes)
    assert pdf_bytes.startswith(b"%PDF") and len(pdf_bytes) > 1000
