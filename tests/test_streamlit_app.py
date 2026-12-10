from pathlib import Path
from streamlit.testing.v1 import AppTest
from src.views import PAGE_ITEMS
from src import database
from src.database import Database
from src.dataset import load_csv


def test_streamlit_welcome_is_the_entry_and_dashboard_cta_opens_live_overview():
    root = Path(__file__).resolve().parents[1]
    app = AppTest.from_file(str(root / "app.py"), default_timeout=60).run()
    assert not app.exception
    assert len(app._registered_pages) == 21
    assert any(page["page_name"] == "Welcome" for page in app._registered_pages.values())
    assert any("Welcome to" in str(item.value) for item in app.get("html"))
    assert len(app.image) == 1
    assert "Students stand before a campus building" in app.image[0].proto.imgs[0].alt
    assert any(button.label == "Explore Dashboard" for button in app.button)
    next(button for button in app.button if button.label == "Explore Dashboard").click().run()
    assert not app.exception
    assert len(app.metric) >= 4
    assert any("Executive overview" in str(item.value) for item in app.title)


def test_every_streamlit_view_renders_without_exceptions():
    root = Path(__file__).resolve().parents[1]
    harness = str(root / "tests" / "view_harness.py")
    for title, key, _ in PAGE_ITEMS:
        app = AppTest.from_file(harness, default_timeout=60)
        app.session_state["view_to_test"] = key
        app.run()
        assert not app.exception, f"Streamlit view failed: {title}: {[e.message for e in app.exception]}"


def test_dashboard_builder_save_and_reload_is_database_persistent(tmp_path, monkeypatch):
    monkeypatch.setattr(database,"SQLITE_PATH",tmp_path/"dashboard_ui.db")
    db=Database().connect();db.setup()
    rows,_=load_csv(Path(__file__).resolve().parents[1]/"dataset"/"raw"/"initial.csv")
    db.import_rows(rows[:250]);db.close()
    from src.views import read_records
    read_records.clear()
    harness=Path(__file__).resolve().parent/"view_harness.py"
    app=AppTest.from_file(str(harness),default_timeout=60)
    app.session_state["view_to_test"]="dashboard_builder";app.run()
    save=next(button for button in app.button if button.label=="Save / update dashboard")
    save.click().run()
    assert not app.exception
    db=Database().connect();db.setup()
    try:
        dashboards=db.dashboard_definitions()
        assert any(item["definition"].get("group_by")=="branch" for item in dashboards)
    finally:db.close()


def test_sql_lab_executes_bound_query_and_exports_result(tmp_path,monkeypatch):
    monkeypatch.setattr(database,"SQLITE_PATH",tmp_path/"sql_ui.db")
    db=Database().connect();db.setup()
    rows,_=load_csv(Path(__file__).resolve().parents[1]/"dataset"/"raw"/"initial.csv")
    db.import_rows(rows[:250]);db.close()
    harness=Path(__file__).resolve().parent/"view_harness.py"
    app=AppTest.from_file(str(harness),default_timeout=60)
    app.session_state["view_to_test"]="sql_lab";app.run()
    app.text_area[0].set_value("SELECT branch FROM students WHERE branch = ? LIMIT 5")
    next(widget for widget in app.text_input if widget.label=="Parameters (JSON array)").set_value('["CSE"]')
    app.button[0].click().run()
    assert not app.exception
    assert any(button.label=="Download Excel" for button in app.get("download_button"))


def test_agent_workspace_executes_and_history_persists(tmp_path,monkeypatch):
    monkeypatch.setattr(database,"SQLITE_PATH",tmp_path/"agent_ui.db")
    monkeypatch.setenv("HF_TOKEN","")
    db=Database().connect();db.setup()
    rows,_=load_csv(Path(__file__).resolve().parents[1]/"dataset"/"raw"/"initial.csv")
    db.import_rows(rows[:250]);db.close()
    harness=Path(__file__).resolve().parent/"view_harness.py"
    workspace=AppTest.from_file(str(harness),default_timeout=60)
    workspace.session_state["view_to_test"]="agentic_workspace";workspace.run()
    workspace.text_area[0].set_value("What is the overall placement percentage?")
    workspace.run()
    next(button for button in workspace.button if button.label=="Plan and execute task").click().run()
    assert not workspace.exception
    assert any("250 students" in element.value for element in workspace.markdown)
    history=AppTest.from_file(str(harness),default_timeout=60)
    history.session_state["view_to_test"]="agent_execution_history";history.run()
    assert not history.exception
    assert any("What is the overall placement percentage?" in frame.value.to_string() for frame in history.dataframe)


def test_dataset_page_accepts_multiple_csv_uploads(tmp_path,monkeypatch):
    from csv import DictWriter
    from io import StringIO
    from src.dataset import EXPECTED_COLUMNS
    first,_=load_csv(Path(__file__).resolve().parents[1]/"dataset"/"raw"/"initial.csv")
    def content(row):
        stream=StringIO();writer=DictWriter(stream,fieldnames=EXPECTED_COLUMNS);writer.writeheader();writer.writerow(row);return stream.getvalue().encode()
    harness=Path(__file__).resolve().parent/"view_harness.py"
    app=AppTest.from_file(str(harness),default_timeout=60);app.session_state["view_to_test"]="dataset_management";app.run()
    uploader=app.file_uploader[0]
    assert uploader.accept_multiple_files
    uploader.set_value([("batch_a.csv",content(first[0]),"text/csv"),("batch_b.csv",content(first[1]),"text/csv")])
    app.run()
    assert not app.exception
    assert sum("passed blocking checks" in item.value for item in app.success)==2


def test_batch_prediction_csv_upload_accepts_string_skills():
    from csv import DictWriter
    from io import StringIO
    features = ["cgpa","branch","college_tier","python_skill","dsa_skill","ml_skill","web_dev_skill",
                "coding_score","communication_score","aptitude_score","internships","projects","backlogs","resume_score","skill_score"]
    stream = StringIO()
    writer = DictWriter(stream, fieldnames=features)
    writer.writeheader()
    writer.writerow({"cgpa":"8.5","branch":"CSE","college_tier":"1","python_skill":"1","dsa_skill":"1",
                     "ml_skill":"0","web_dev_skill":"1","coding_score":"82","communication_score":"8.0",
                     "aptitude_score":"85","internships":"2","projects":"4","backlogs":"0","resume_score":"75","skill_score":"3"})
    harness = Path(__file__).resolve().parent / "view_harness.py"
    app = AppTest.from_file(str(harness), default_timeout=60)
    app.session_state["view_to_test"] = "placement_prediction_page"
    app.run()
    app.file_uploader[0].set_value([("batch_predict.csv", stream.getvalue().encode(), "text/csv")])
    app.run()
    assert not app.exception
    assert any("1 succeeded, 0 failed" in item.value for item in app.caption)


def test_empty_filter_cohort_renders_cleanly_on_branch_and_tier_pages(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "SQLITE_PATH", tmp_path / "empty_filter.db")
    db = Database().connect(); db.setup()
    rows, _ = load_csv(Path(__file__).resolve().parents[1] / "dataset" / "raw" / "initial.csv")
    cse_placed = [r for r in rows if r["branch"] == "CSE" and r["placed"] == "1"][:20]
    db.import_rows(cse_placed); db.close()
    from src.views import read_records
    read_records.clear()
    harness = Path(__file__).resolve().parent / "view_harness.py"
    for page, prefix in (("branch_analytics", "branch"), ("college_tier_analytics", "tier")):
        app = AppTest.from_file(str(harness), default_timeout=60)
        app.session_state["view_to_test"] = page
        app.run()
        app.selectbox(key=f"{prefix}_status").select("Not placed").run()
        assert not app.exception
        assert any("No records match" in item.value for item in app.info)


def test_dashboard_duplicate_creates_unique_copy(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "SQLITE_PATH", tmp_path / "dup_ui.db")
    db = Database().connect(); db.setup()
    rows, _ = load_csv(Path(__file__).resolve().parents[1] / "dataset" / "raw" / "initial.csv")
    db.import_rows(rows[:100]); db.close()
    from src.views import read_records
    read_records.clear()
    harness = Path(__file__).resolve().parent / "view_harness.py"
    app = AppTest.from_file(str(harness), default_timeout=60)
    app.session_state["view_to_test"] = "dashboard_builder"; app.run()
    next(b for b in app.button if b.label == "Save / update dashboard").click().run()
    next(b for b in app.button if b.label == "Duplicate dashboard").click().run()
    next(b for b in app.button if b.label == "Duplicate dashboard").click().run()
    assert not app.exception
    db = Database().connect(); db.setup()
    try:
        names = {item["name"] for item in db.dashboard_definitions()}
        assert len(names) >= 2
    finally:
        db.close()
