"""Streamlit view functions for the 20 Campus Placement AI work areas."""
from __future__ import annotations
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from src.analytics import filtered_records, summarize, grouped_placement, skill_summary, skill_gaps
from src.agent import PlacementAgent
from src.config import load_local_env
from src.database import Database, get_database
from src.dataset import EXPECTED_COLUMNS, apply_column_mapping, load_csv, quality_report, validate_dataset, clean_for_analysis
from src.hf_service import HuggingFaceService
from src.local_store import (archive_dataset, append_prediction_history, dataset_versions,
                             prediction_history, quality_score, register_existing_dataset,
                             delete_item, save_item, saved_items)
from src.ml import train_placement, train_salary, predict_placement, estimate_salary
from src.reports import csv_report, excel_report, pdf_report
from src.ui import (metric_grid, page_header, render_bar, render_donut, render_line,
                    render_multi_bar, render_pr_curves, section_title, show_table)

load_local_env()
ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "models"


@st.cache_data(ttl=60, max_entries=1, show_spinner=False)
def read_records() -> list[dict]:
    db=get_database()
    try:
        records=db.records()
        if not records:
            source=ROOT/"dataset"/"raw"/"initial.csv"
            rows,columns=load_csv(source)
            report=quality_report(rows,columns)
            if report["valid"]:
                count=db.import_rows(rows)
                register_existing_dataset(source,report,imported=True,import_count=count)
                records=db.records()
        return records
    finally:
        db.close()


def _audit_event(action: str, details: dict):
    db=get_database()
    try:db.record_audit_event(action,details=details)
    except Exception as exc:st.warning(f"Operation completed, but its audit event could not be saved: {exc}")
    finally:db.close()


def _filters(records, prefix):
    branches=["All"]+sorted({str(r["branch"]) for r in records})
    tiers=["All"]+sorted({str(r["college_tier"]) for r in records})
    with st.container(horizontal=True, vertical_alignment="bottom", gap="small"):
        branch=st.selectbox("Branch",branches,key=f"{prefix}_branch",width="stretch")
        tier=st.selectbox("College tier",tiers,key=f"{prefix}_tier",width="stretch")
        status=st.selectbox("Placement status",["All","Placed","Not placed"],key=f"{prefix}_status",width="stretch")
    selected=filtered_records(records,branch,tier,{"All":"All","Placed":1,"Not placed":0}[status])
    st.caption(f"Showing {len(selected):,} of {len(records):,} database records · Filters: {branch}, tier {tier}, {status.lower()}.")
    return selected


def _summary_kpis(rows):
    summary=summarize(rows)
    metrics=[("Students",f"{summary['total_students']:,}","Records in the current database filter."),
        ("Placed",f"{summary['placed_students']:,}",None),
        ("Placement rate",f"{summary['placement_percentage']:.2f}%","Observed records; not a forecast."),
        ("Average CGPA",f"{summary['average_cgpa']:.2f}" if summary["average_cgpa"] is not None else "Unavailable",None),
        ("Average coding score",f"{summary['average_coding_score']:.2f}" if summary["average_coding_score"] is not None else "Unavailable",None)]
    metric_grid(metrics)
    return summary


def _download_summary(rows, prefix):
    summary=summarize(rows)
    with st.container(horizontal=True, gap="small"):
        st.download_button("Download summary CSV",csv_report([summary]),f"{prefix}_summary.csv","text/csv",
                           icon=":material/download:")
        st.download_button("Download summary PDF",pdf_report("Campus placement analytics",summary),
                           f"{prefix}_summary.pdf","application/pdf",icon=":material/picture_as_pdf:")
        st.download_button("Download summary Excel",excel_report([summary],"Summary"),
                           f"{prefix}_summary.xlsx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def _all_features_form(prefix: str) -> dict:
    left,middle,right=st.columns(3,vertical_alignment="top")
    with left:
        cgpa=st.number_input("CGPA",0.0,10.0,7.0,.1,key=prefix+"cgpa")
        coding=st.number_input("Coding score",0.0,100.0,50.0,1.0,key=prefix+"coding")
        communication=st.number_input("Communication score",0.0,10.0,7.0,.1,key=prefix+"communication")
        aptitude=st.number_input("Aptitude score",0.0,100.0,70.0,1.0,key=prefix+"aptitude")
        branch=st.selectbox("Branch",["CSE","IT","ECE","EEE","Civil","Mechanical"],key=prefix+"branch")
    with middle:
        tier=st.selectbox("College tier",["1","2","3"],key=prefix+"tier")
        python=st.selectbox("Python skill",[0,1],format_func=lambda value:"Yes" if value else "No",key=prefix+"python")
        dsa=st.selectbox("DSA skill",[0,1],format_func=lambda value:"Yes" if value else "No",key=prefix+"dsa")
        ml=st.selectbox("Machine learning skill",[0,1],format_func=lambda value:"Yes" if value else "No",key=prefix+"ml")
        web=st.selectbox("Web development skill",[0,1],format_func=lambda value:"Yes" if value else "No",key=prefix+"web")
    with right:
        internships=st.number_input("Internships",0,20,1,key=prefix+"internships")
        projects=st.number_input("Projects",0,30,3,key=prefix+"projects")
        backlogs=st.number_input("Backlogs",0,30,0,key=prefix+"backlogs")
        resume=st.number_input("Resume score (dataset scale)",0.0,200.0,65.0,.5,key=prefix+"resume")
    return {"cgpa":cgpa,"branch":branch,"college_tier":tier,"python_skill":python,
        "dsa_skill":dsa,"ml_skill":ml,"web_dev_skill":web,"coding_score":coding,
        "communication_score":communication,"aptitude_score":aptitude,"internships":internships,
        "projects":projects,"backlogs":backlogs,"resume_score":resume,
        "skill_score":int(python)+int(dsa)+int(ml)+int(web)}


def executive_overview():
    records=read_records()
    page_header("Executive overview","A live view of the records loaded into the placement database.",":material/space_dashboard:")
    st.warning("Dataset origin is unverified. `salary_lpa` units and the `resume_score` scale are unverified; predictions are estimates.",icon=":material/info:")
    selected=_filters(records,"overview")
    summary=_summary_kpis(selected)
    first,second=st.columns(2)
    with first:
        with st.container(border=True):
            section_title("Placement by branch","Rates use filtered database records.")
            render_bar(grouped_placement(selected,"branch"),"group","placement_rate",percent=True,
                       alt="Placement rates vary by branch in the selected records.",key="overview_branch_chart")
    with second:
        with st.container(border=True):
            section_title("Placement by college tier")
            render_bar(grouped_placement(selected,"college_tier"),"group","placement_rate",percent=True,
                       alt="Placement rates compared across college tiers.",key="overview_tier_chart")
    third,fourth=st.columns(2)
    placed=[r for r in selected if int(r["placed"])==1]
    with third:
        with st.container(border=True):
            section_title("Company mix","Placed records only.")
            if placed:
                company=pd.DataFrame(placed).groupby("company_type",dropna=False).size().reset_index(name="students")
                render_donut(company,"company_type","students",alt="Share of placed students by company type.",key="overview_company")
            else: st.info("No placed records in this filter.")
    with fourth:
        with st.container(border=True):
            section_title("Assessment averages")
            features=["coding_score","communication_score","aptitude_score","internships","projects","resume_score"]
            comparison=[]
            for label,outcome in (("Unplaced",0),("Placed",1)):
                cohort=[r for r in selected if int(r["placed"])==outcome]
                comparison.append({"cohort":label,**{f:sum(float(r[f]) for r in cohort)/len(cohort) if cohort else 0 for f in features}})
            avg_frame=pd.DataFrame(comparison)
            render_multi_bar(avg_frame,"cohort",features[:3],alt="Assessment averages compare the placed and unplaced cohorts.",key="overview_assessments")
    _download_summary(selected,"executive")


def dataset_management():
    page_header("Dataset management","Upload one or more CSV files, map schemas, validate and explicitly import each version.",":material/upload_file:")
    uploads=st.file_uploader("Upload CSV datasets",type=["csv"],accept_multiple_files=True,max_upload_size=50,key="dataset_uploads")
    for upload_index,upload in enumerate(uploads or []):
        source_bytes=upload.getvalue();version_key=__import__("hashlib").sha256(source_bytes).hexdigest()[:10]+f"_{upload_index}"
        st.divider();section_title(upload.name,"Uploaded source stays unchanged; imports are explicit and transactional.")
        try:
            rows,columns=load_csv(upload)
            mapping_state=f"dataset_mapping_{version_key}"
            mapping=st.session_state.get(mapping_state)
            if mapping is None and set(EXPECTED_COLUMNS).issubset(columns):mapping={c:c for c in EXPECTED_COLUMNS}
            if mapping is None:
                st.warning("This file uses a different schema. Map each required field before validation or import.")
                with st.expander("Map source columns to the canonical schema",expanded=True):
                    with st.form(f"schema_mapping_form_{version_key}"):
                        proposed={}
                        for canonical in EXPECTED_COLUMNS:
                            options=["-- Unmapped --"]+columns
                            default=canonical if canonical in columns else "-- Unmapped --"
                            selected=st.selectbox(f"{canonical.replace('_',' ').title()}",options,index=options.index(default),key=f"map_{version_key}_{canonical}")
                            if selected!="-- Unmapped --":proposed[canonical]=selected
                        apply=st.form_submit_button("Apply schema mapping",type="primary")
                    if apply:
                        if set(proposed)!=set(EXPECTED_COLUMNS):st.error("Map all required fields before applying.")
                        elif len(set(proposed.values()))!=len(proposed):st.error("A source column cannot map to multiple fields.")
                        else:st.session_state[mapping_state]=proposed;st.rerun()
                report=quality_report(rows,columns);rows_for_import=[]
            else:
                from src.dataset import apply_column_mapping
                rows_for_import=apply_column_mapping(rows,columns,mapping)
                report=quality_report(rows_for_import,EXPECTED_COLUMNS)
                extra_columns=sorted(set(columns)-set(EXPECTED_COLUMNS))
                if extra_columns:report["warnings"].append({"type":"unexpected_source_columns","columns":extra_columns,"note":"Original columns are preserved in the archived source; only the canonical schema is imported into analytics tables."})
            score,reasons=quality_score(report)
            metric_grid([("Rows",f"{report['rows']:,}",None),("Source columns",len(columns),None),
                         ("Rule-based quality score",f"{score}/100","Checklist score, not statistical confidence."),
                         ("Blocking issues",len(report["errors"]),None)])
            if report["valid"] and rows_for_import:st.success("This mapped dataset passed blocking checks.",icon=":material/check_circle:")
            else:st.error("Import is disabled until mapping and blocking validation are resolved.",icon=":material/error:")
            st.download_button("Download this validation report",json.dumps(report,indent=2),f"{Path(upload.name).stem}_quality_report.json","application/json",key=f"quality_report_{version_key}")
            st.write("Quality score checks:","; ".join(reasons))
            with st.expander("Validation report",expanded=not report["valid"]):st.json(report)
            section_title("Detected source schema and sample")
            schema=pd.DataFrame({"source column":columns,"sample type":[type(next((r.get(c) for r in rows if r.get(c) not in (None,"")),"")).__name__ for c in columns],
                                 "missing values":[report.get("missing_values",{}).get(c,0) for c in columns]})
            show_table(schema,alt=f"Detected source schema for {upload.name}.")
            show_table(pd.DataFrame(rows[:20]),alt=f"First 20 original source records from {upload.name}.")
            if report["valid"] and rows_for_import:
                save_col,import_col=st.columns(2,vertical_alignment="bottom")
                with save_col:
                    if st.button("Preserve source version",icon=":material/archive:",key=f"archive_{version_key}"):
                        version=archive_dataset(source_bytes,upload.name,report,column_mapping=mapping)
                        _audit_event("dataset_version_preserved",{"version":version["version"],"file_name":Path(upload.name).name,"rows":report["rows"],"sha256":version["sha256"]})
                        st.success(f"Preserved version {version['version']}.")
                with import_col:
                    if st.button("Preserve and import",type="primary",icon=":material/database_upload:",key=f"import_{version_key}"):
                        db=get_database()
                        try:count=db.import_rows(rows_for_import)
                        finally:db.close()
                        version=archive_dataset(source_bytes,upload.name,report,imported=True,import_count=count,column_mapping=mapping)
                        _audit_event("dataset_imported",{"version":version["version"],"file_name":Path(upload.name).name,"rows":count,"sha256":version["sha256"]})
                        read_records.clear();st.success(f"Preserved version {version['version']} and imported {count:,} rows.")
        except Exception as exc:st.error(f"CSV validation failed for {upload.name}: {exc}",icon=":material/error:")
    section_title("Dataset version and import history","Source files are preserved under dataset/raw/uploads; initial.csv remains unchanged.")
    versions=dataset_versions()
    if versions:
        show_table(pd.DataFrame([{k:v for k,v in item.items() if k not in ("quality_reasons","column_mapping")} for item in reversed(versions)]),alt="Preserved dataset versions, checksums, quality and import lineage.")
    else:st.info("No source versions have been registered yet.")
    source=ROOT/"dataset"/"raw"/"initial.csv";original,cols=load_csv(source);report=quality_report(original,cols);score,_=quality_score(report)
    st.caption(f"Original source: {report['rows']:,} rows x {report['columns']} columns; quality checklist {score}/100; file size {source.stat().st_size:,} bytes.")


def data_quality():
    page_header("Data quality","Review completeness, types, categories, duplicates, and outlier flags.",":material/fact_check:")
    source=ROOT/"dataset"/"raw"/"initial.csv"
    rows,columns=load_csv(source); report=quality_report(rows,columns); score,reasons=quality_score(report)
    metric_grid([("Checklist score",f"{score}/100","Transparent rule-based checks; not an authenticity score."),
        ("Records",f"{len(rows):,}",None),("Blocking issues",len(report["errors"]),None),
        ("Review warnings",len(report["warnings"]),None)])
    left,right=st.columns([1,1],vertical_alignment="top")
    with left:
        with st.container(border=True):
            section_title("Validation summary")
            if report["errors"]: st.error("Blocking issues need review.")
            else: st.success("No blocking issues found.")
            st.write("Score adjustments:"," · ".join(reasons))
            st.json({"missing_values":report["missing_values"],"duplicate_rows":report["duplicate_rows"],
                     "duplicate_student_ids":report["duplicate_student_ids"],"errors":report["errors"],"warnings":report["warnings"]})
    with right:
        with st.container(border=True):
            section_title("Outlier review","IQR fences flag values for review only. Nothing is removed or capped.")
            outlier_warning=next((w for w in report["warnings"] if w["type"]=="potential_outliers_iqr"),None)
            if outlier_warning:
                data=pd.DataFrame([{"feature":key,"flagged records":value["count"],
                                    "lower fence":value["lower_fence"],"upper fence":value["upper_fence"]}
                                   for key,value in outlier_warning["columns"].items()])
                render_bar(data,"feature","flagged records",horizontal=True,
                           alt="Potential outlier counts by numeric feature.",key="quality_outliers")
                show_table(data,alt="IQR outlier counts and fences by numeric feature.")
            else: st.success("No IQR outliers were flagged.")
    st.download_button("Download source quality report",json.dumps(report,indent=2),
        "initial_quality_report.json","application/json",icon=":material/download:")


def placement_analytics():
    records=read_records(); page_header("Placement analytics","Outcome, company, and role patterns from database records.",":material/query_stats:")
    selected=_filters(records,"placement")
    _summary_kpis(selected)
    first,second=st.columns(2)
    with first:
        with st.container(border=True):
            section_title("Company types")
            placed=[r for r in selected if int(r["placed"])==1]
            if placed:
                data=pd.DataFrame(placed).groupby("company_type").size().reset_index(name="students")
                render_donut(data,"company_type","students",alt="Placed students split by company type.",key="placement_company")
            else: st.info("No placed students in this filter.")
    with second:
        with st.container(border=True):
            section_title("Job roles")
            if placed:
                data=pd.DataFrame(placed).groupby("job_role").size().reset_index(name="students")
                render_donut(data,"job_role","students",alt="Placed students split by job role.",key="placement_roles")
            else: st.info("No placed students in this filter.")
    valid_salary=[r for r in placed if float(r["salary_lpa"])>0]
    if valid_salary:
        bins=pd.cut(pd.Series([float(r["salary_lpa"]) for r in valid_salary]),bins=12,duplicates="drop")
        hist=bins.value_counts(sort=False).rename_axis("salary_lpa dataset interval").reset_index(name="records")
        hist["salary_lpa dataset interval"]=hist["salary_lpa dataset interval"].astype(str)
        with st.container(border=True):
            section_title("Dataset salary_lpa distribution","The target's real-world units are unverified.")
            render_bar(hist,"salary_lpa dataset interval","records",alt="Distribution of observed salary_lpa values among placed records.",key="placement_salary_hist")
    _download_summary(selected,"placement_analytics")


def branch_analytics():
    records=read_records(); page_header("Branch analytics","Compare placement rates and student performance by engineering branch.",":material/account_tree:")
    selected=_filters(records,"branch")
    data=grouped_placement(selected,"branch")
    if not data:
        st.info("No records match the selected filters.", icon=":material/info:")
        return
    first,second=st.columns([1.2,1],vertical_alignment="top")
    with first:
        with st.container(border=True):
            section_title("Placement rate by branch")
            render_bar(data,"group","placement_rate",percent=True,horizontal=True,
                alt="Branch placement rates, with student counts available in the table.",key="branch_rates")
    with second:
        with st.container(border=True):
            section_title("Branch drill-down")
            branch=st.selectbox("Select a branch",[r["group"] for r in data],key="branch_drill")
            cohort=[r for r in selected if r["branch"]==branch]
            _summary_kpis(cohort)
    summaries=[]
    for item in data:
        cohort=[r for r in selected if r["branch"]==item["group"]]
        summaries.append({"branch":item["group"],"students":len(cohort),
                          "average_cgpa":sum(float(r["cgpa"]) for r in cohort)/len(cohort) if cohort else 0,
                          "average_coding_score":sum(float(r["coding_score"]) for r in cohort)/len(cohort) if cohort else 0,
                          "average_communication_score":sum(float(r["communication_score"]) for r in cohort)/len(cohort) if cohort else 0})
    with st.container(border=True):
        section_title("Academic and assessment comparison")
        render_multi_bar(pd.DataFrame(summaries),"branch",["average_cgpa","average_coding_score","average_communication_score"],
            labels={"average_cgpa":"Average CGPA","average_coding_score":"Average coding","average_communication_score":"Average communication"},
            alt="Average CGPA, coding, and communication scores by branch.",key="branch_scores")
    show_table(pd.DataFrame(data),alt="Placement counts and rates for every branch.")


def college_tier_analytics():
    records=read_records(); page_header("College-tier analytics","Compare outcomes across the dataset's three tier labels.",":material/school:")
    selected=_filters(records,"tier")
    tier_data=grouped_placement(selected,"college_tier")
    if not tier_data:
        st.info("No records match the selected filters.", icon=":material/info:")
        return
    left,right=st.columns(2)
    with left:
        with st.container(border=True):
            section_title("Placement rate by tier")
            render_bar(tier_data,"group","placement_rate",percent=True,
                alt="Observed placement rates for each college tier.",key="tier_rates")
    with right:
        with st.container(border=True):
            section_title("Student distribution")
            render_donut(pd.DataFrame(tier_data),"group","students",
                alt="Number of students in each college tier.",key="tier_students")
    means=[]
    for group in tier_data:
        cohort=[r for r in selected if str(r["college_tier"])==group["group"]]
        means.append({"tier":group["group"],"cgpa":sum(float(r["cgpa"]) for r in cohort)/len(cohort),
                      "coding":sum(float(r["coding_score"]) for r in cohort)/len(cohort),
                      "aptitude":sum(float(r["aptitude_score"]) for r in cohort)/len(cohort)})
    with st.container(border=True):
        section_title("Performance by tier")
        render_multi_bar(pd.DataFrame(means),"tier",["cgpa","coding","aptitude"],
            labels={"cgpa":"Average CGPA","coding":"Average coding score","aptitude":"Average aptitude"},
            alt="Average academic and assessment scores by college tier.",key="tier_performance")
    show_table(pd.DataFrame(tier_data),alt="Student count and placement rate by college tier.")


def student_performance_analytics():
    records=read_records(); page_header("Student performance analytics","Compare pre-placement assessments for placed and unplaced cohorts.",":material/monitoring:")
    selected=_filters(records,"performance")
    _summary_kpis(selected)
    score_columns=["cgpa","coding_score","communication_score","aptitude_score","internships","projects","resume_score"]
    comparison=[]
    for outcome,label in ((0,"Unplaced"),(1,"Placed")):
        cohort=[r for r in selected if int(r["placed"])==outcome]
        comparison.append({"cohort":label,**{col:sum(float(r[col]) for r in cohort)/len(cohort) if cohort else 0 for col in score_columns}})
    with st.container(border=True):
        section_title("Average pre-placement signals","Group averages are descriptive, not causal.")
        render_multi_bar(pd.DataFrame(comparison),"cohort",["cgpa","coding_score","communication_score","aptitude_score"],
            labels={"cgpa":"CGPA","coding_score":"Coding","communication_score":"Communication","aptitude_score":"Aptitude"},
            alt="Placed and unplaced students compared across four assessment averages.",key="student_performance_averages")
    feature=st.selectbox("Score distribution",score_columns,format_func=lambda value:value.replace("_"," ").title(),key="performance_distribution")
    rows=[]
    values=[float(r[feature]) for r in selected]
    edges=pd.cut(pd.Series(values),bins=min(12,max(2,len(set(values)))),duplicates="drop") if values else []
    if len(values):
        cuts=pd.DataFrame({"bin":edges.astype(str),"placed":[int(r["placed"]) for r in selected]})
        grouped=cuts.groupby(["bin","placed"],observed=False).size().reset_index(name="students")
        grouped["cohort"]=grouped["placed"].map({0:"Unplaced",1:"Placed"})
        wide=grouped.pivot(index="bin",columns="cohort",values="students").fillna(0).reset_index()
        wide.columns=[str(c) for c in wide.columns]
        measures=[c for c in wide.columns if c!="bin"]
        with st.container(border=True):
            section_title(f"{feature.replace('_',' ').title()} distribution")
            render_multi_bar(wide,"bin",measures,alt=f"Distribution of {feature.replace('_',' ')} across placement outcomes.",key="performance_histogram")
    show_table(pd.DataFrame(comparison),alt="Average student performance measures by placement outcome.")


def skill_analytics():
    records=read_records(); page_header("Skill analytics","Compare skill coverage and observed placement associations.",":material/psychology:")
    selected=_filters(records,"skills")
    skills=pd.DataFrame(skill_summary(selected))
    with st.container(border=True):
        section_title("Placement rate with and without each skill","Observed association does not show that a skill causes placement.")
        render_multi_bar(skills,"skill",["placement_rate_with_skill","placement_rate_without_skill"],
            labels={"placement_rate_with_skill":"Has skill","placement_rate_without_skill":"Does not have skill"},
            alt="Observed placement rates compared for students with and without each skill.",key="skill_association")
    skill_columns={"Python":"python_skill","DSA":"dsa_skill","Machine learning":"ml_skill","Web development":"web_dev_skill"}
    counts=[{"skill":label,"students with skill":sum(int(r[col]) for r in selected),
             "coverage":100*sum(int(r[col]) for r in selected)/len(selected) if selected else 0}
            for label,col in skill_columns.items()]
    first,second=st.columns([1,1])
    with first:
        render_bar(pd.DataFrame(counts),"skill","coverage",percent=True,
            alt="Share of selected students reporting each skill.",key="skill_coverage")
    with second: show_table(skills,alt="Skill coverage and cohort placement rates.")


def student_search():
    page_header("Student search","Search authorized IDs and placement attributes using parameterized SQL.",":material/search:")
    with st.form("student_search",border=False):
        first,second,third=st.columns([2,1,1],vertical_alignment="bottom")
        with first: query=st.text_input("Search term",type="search",placeholder="Student ID, branch, skill, company, or role")
        with second: category=st.selectbox("Category",["All","Students","Branches","Skills","Companies","Job roles"])
        with third: submitted=st.form_submit_button("Search",type="primary",icon=":material/search:",width="stretch")
    if submitted:
        db=get_database()
        try: results=db.search_records(query,category)
        except Exception as exc: st.error(f"Search failed: {exc}"); results=[]
        finally: db.close()
        if results:
            st.success(f"Found {len(results):,} matching result(s).")
            show_table(pd.DataFrame(results),alt="Search results. Names are not included.")
            st.download_button("Download search results",csv_report(results),"placement_search_results.csv","text/csv",icon=":material/download:")
        elif submitted and query:
            st.info("No matching records found.")
    st.caption("Student names are not searchable or returned. SQL values are parameterized.")


def placement_prediction_page():
    page_header("Placement prediction","Estimate a model score from pre-placement features only.",":material/online_prediction:")
    st.warning("The model score is uncalibrated and does not guarantee a placement outcome.",icon=":material/info:")
    with st.form("placement_prediction_form",border=True):
        student=_all_features_form("predict_")
        submitted=st.form_submit_button("Estimate placement",type="primary",icon=":material/analytics:")
    if submitted:
        try:
            result=predict_placement(student,MODEL_DIR)
            append_prediction_history("placement",result)
            _audit_event("placement_prediction",{"model":result["model"],"prediction":result["prediction"]})
            with st.container(border=True):
                metric_grid([("Predicted class","Placed" if result["prediction"] else "Not placed",None),
                    ("Uncalibrated predict_proba",f"{result['probability']:.1%}",result["disclaimer"]),
                    ("Model",result["model"],None)])
                section_title("Top global model signals","Global model importance, not a causal or individual explanation.")
                show_table(pd.DataFrame(result["top_feature_signals"]),alt="Top global signals used by the selected placement model.")
        except Exception as exc: st.error(f"Prediction unavailable: {exc}")
    st.subheader("Batch prediction")
    st.caption("Required pre-placement columns: cgpa, branch, college_tier, python_skill, dsa_skill, ml_skill, web_dev_skill, coding_score, communication_score, aptitude_score, internships, projects, backlogs, resume_score, skill_score.")
    batch=st.file_uploader("Upload a CSV with all pre-placement model features",type=["csv"],key="batch_predict",max_upload_size=50)
    if batch:
        try:
            batch_rows,_=load_csv(batch)
            predictions=[]
            for index,row in enumerate(batch_rows,1):
                try:
                    student=PlacementAgent._validate_student(row)
                    prediction=predict_placement(student,MODEL_DIR)
                    predictions.append({"row":index,"prediction":prediction["prediction"],"probability":prediction["probability"],"model":prediction["model"],"error":""})
                except Exception as exc:predictions.append({"row":index,"prediction":None,"probability":None,"model":"","error":str(exc)[:300]})
            ok_count = sum(1 for item in predictions if not item["error"])
            st.caption(f"Processed {len(predictions):,} row(s): {ok_count:,} succeeded, {len(predictions) - ok_count:,} failed validation.")
            show_table(pd.DataFrame(predictions[:100]),alt="First 100 batch prediction outcomes and per-row validation errors.")
            st.download_button("Download batch results",csv_report(predictions),"placement_predictions.csv","text/csv",icon=":material/download:")
        except Exception as exc: st.error(f"Batch prediction failed: {exc}")
    history=[entry for entry in prediction_history() if entry["kind"]=="placement"]
    if history:
        section_title("Recent placement predictions","History stores model, time, and result; it does not store student profile features.")
        show_table(pd.DataFrame(history[:20]),alt="Recent placement predictions without student profile details.")


def salary_estimation_page():
    page_header("Salary estimation","Estimate the original salary_lpa field for a placed-student profile.",":material/payments:")
    st.warning("Only placed students are used to train the regressor. Real-world salary units are unverified.",icon=":material/info:")
    with st.form("salary_estimation_form",border=True):
        student=_all_features_form("salary_est_")
        submitted=st.form_submit_button("Estimate dataset salary value",type="primary",icon=":material/calculate:")
    if submitted:
        try:
            result=estimate_salary(student,MODEL_DIR); append_prediction_history("salary",result)
            _audit_event("salary_estimation",{"model":result["model"]})
            metric_grid([("Estimated salary_lpa field",f"{result['estimate_salary_lpa_field']:.2f}",result["disclaimer"]),
                         ("Regression model",result["model"],None)])
        except Exception as exc: st.error(f"Salary estimate unavailable: {exc}")
    history=[entry for entry in prediction_history() if entry["kind"]=="salary"]
    if history:
        section_title("Recent salary estimates","History stores model, time, and result; it does not store student profile features.")
        show_table(pd.DataFrame(history[:20]),alt="Recent salary estimates without student profile details.")


def skill_gap_analysis():
    records=read_records(); page_header("Skill-gap analysis","Compare a skill profile with the observed placed cohort.",":material/target:")
    st.caption("Recommendations are based on association patterns in this dataset; they are not causal claims.")
    with st.form("skill_gap_profile",border=True):
        st.subheader("Student skill profile")
        profile={"python_skill":int(st.checkbox("Python",value=True)),
                 "dsa_skill":int(st.checkbox("Data structures and algorithms")),
                 "ml_skill":int(st.checkbox("Machine learning")),
                 "web_dev_skill":int(st.checkbox("Web development"))}
        submitted=st.form_submit_button("Analyze skill gaps",type="primary",icon=":material/compare_arrows:")
    if submitted:
        result=skill_gaps(records,profile)
        metric_grid([("Placed records used",result["based_on_placed_records"],None),
                     ("Suggested gaps",len(result["gaps"]),None)])
        if result["gaps"]:
            show_table(pd.DataFrame(result["gaps"]),alt="Missing skills and their prevalence among placed students.")
            st.info("Consider practicing the listed skills and building projects to demonstrate them. Dataset correlations do not guarantee placement.")
        else: st.success("All four listed skills are present in the supplied profile.")


def ml_model_centre():
    page_header("ML model centre", "Inspect model quality, versions and retraining controls.", ":material/model_training:")
    reports = {}
    for kind in ("placement", "salary"):
        path = MODEL_DIR / f"{kind}_evaluation.json"
        if path.exists():
            reports[kind] = json.loads(path.read_text(encoding="utf-8"))
    if reports:
        for kind, report in reports.items():
            with st.expander(f"{kind.title()} model · {report.get('chosen_model', 'Unknown')}", expanded=True):
                if kind == "placement":
                    models = report.get("models", {})
                    show_table(pd.DataFrame([{"model": name, **{k:v for k,v in result.items() if k not in ("confusion_matrix", "precision_recall_curve")}} for name,result in models.items()]),
                               alt="Held-out and cross-validation classification metrics by model.")
                    selected = models.get(report.get("chosen_model"), {})
                    matrix = selected.get("confusion_matrix")
                    if matrix:
                        section_title("Selected model confusion matrix", "Rows are actual outcomes; columns are predicted outcomes.")
                        show_table(pd.DataFrame(matrix, index=["Actual not placed", "Actual placed"],
                                                columns=["Predicted not placed", "Predicted placed"]),
                                   alt="Confusion matrix for the selected placement classifier.", hide_index=False)
                    render_pr_curves(models)
                    signals = report.get("feature_importance", [])
                    if signals:
                        show_table(pd.DataFrame(signals), alt="Global feature importance signals for the selected classifier.")
                else:
                    show_table(pd.DataFrame([{"model":name, **metrics} for name,metrics in report.get("models", {}).items()]),
                               alt="Held-out salary regression metrics by model.")
                with st.expander("Full evaluation details"):
                    st.json(report, expanded=False)
    else:
        st.info("No evaluation reports found. Train the models below.")
    versions_path = MODEL_DIR / "model_versions.json"
    if versions_path.exists():
        version_rows=json.loads(versions_path.read_text(encoding="utf-8"))
        section_title("Model versions", "Saved artifact version and checksum records.")
        show_table(pd.DataFrame([{k:v for k,v in item.items() if k!="evaluation"} for item in version_rows]),alt="Registered model artifact versions and hashes.")
        if version_rows:
            version_key=st.selectbox("Inspect evaluation history",[f"{x['kind']} · {x['version']}" for x in reversed(version_rows)])
            selected_version=next(x for x in version_rows if f"{x['kind']} · {x['version']}"==version_key)
            with st.expander("Version evaluation details"):st.json(selected_version.get("evaluation",{}),expanded=False)
    with st.form("train_models"):
        confirm = st.checkbox("I understand retraining replaces the active model artifacts.")
        tune = st.checkbox("Tune Random Forest hyperparameters with a small cross-validation grid (slower).")
        submitted = st.form_submit_button("Train both models", type="primary", disabled=not confirm,
                                          icon=":material/play_arrow:")
    if submitted:
        rows = read_records()
        with st.spinner("Training and evaluating models..."):
            try:
                results = {"placement": train_placement(rows, MODEL_DIR, tune=tune), "salary": train_salary(rows, MODEL_DIR, tune=tune)}
                _audit_event("models_retrained",{kind:value["model_version"]["version"] for kind,value in results.items()})
                st.success("Both models trained and versioned.")
                st.json({k: {"chosen_model": v["chosen_model"], "model_version": v.get("model_version")} for k,v in results.items()})
                st.rerun()
            except Exception as exc:
                st.error(f"Training failed: {exc}")


def _normalize_dashboard_definition(name: str, definition: dict) -> dict:
    """Upgrade legacy saved-view definitions to the current dashboard contract."""
    group=definition.get("group_by",definition.get("category","branch"))
    if not isinstance(group,str) or group not in {"branch","college_tier","company_type","job_role"}:group="branch"
    old_metric=definition.get("measure","")
    metric_map={"placed":"Placement rate","placement_rate":"Placement rate","cgpa":"Average CGPA",
                "coding_score":"Average coding score","salary_lpa":"Average salary value"}
    metrics=definition.get("metrics") or [metric_map.get(old_metric,old_metric if old_metric in {"Student count","Placement rate","Average CGPA","Average coding score","Average salary value"} else "Placement rate")]
    metrics=[item for item in metrics if item in {"Student count","Placement rate","Average CGPA","Average coding score","Average salary value"}] or ["Placement rate"]
    chart=definition.get("chart_type",definition.get("chart","Bar"));chart=chart.title() if str(chart).lower() in {"bar","line","donut"} else "Bar"
    height=definition.get("height",420);height=height if isinstance(height,int) and height in {320,420,520} else 420
    kpi_choices={"Students","Placed","Placement rate","Average CGPA","Average coding score"}
    kpis=[item for item in definition.get("kpis",["Students","Placement rate","Average CGPA"]) if item in kpi_choices] or ["Students","Placement rate"]
    branch=str(definition.get("branch","All"));branch=branch if branch in {"All","CSE","Civil","ECE","EEE","IT","Mechanical"} else "All"
    tier=definition.get("tier","All");tier=str(tier) if tier!="All" else "All";tier=tier if tier in {"All","1","2","3"} else "All"
    status=str(definition.get("status","All"));status=status if status in {"All","Placed","Not placed"} else "All"
    return {"title":str(definition.get("title",definition.get("name",name)))[:120],
            "description":str(definition.get("description","Migrated saved dashboard definition.")),
            "group_by":group,"metrics":metrics,"chart_type":chart,
            "branch":branch,"tier":tier,"status":status,"kpis":kpis,"height":height}


def dashboard_builder():
    rows=read_records();page_header("Dashboard builder","Configure reusable charts, KPI widgets, filters, drill-down and exports.",":material/dashboard:")
    db=get_database()
    try:
        definitions=db.dashboard_definitions()
        # One-time migration from the previous local JSON view store.
        if not definitions:
            for old in saved_items("views"):
                db.save_dashboard(old["name"],_normalize_dashboard_definition(old["name"],old))
            definitions=db.dashboard_definitions()
        for old in definitions:
            normalized=_normalize_dashboard_definition(old["name"],old["definition"])
            if normalized!=old["definition"]:db.save_dashboard(old["name"],normalized,old["dashboard_id"])
        definitions=db.dashboard_definitions()
        default_dash={"title":"Placement rate by branch","description":"Observed placement outcome by branch.","group_by":"branch","metrics":["Placement rate"],"chart_type":"Bar","branch":"All","tier":"All","status":"All","kpis":["Students","Placement rate","Average CGPA"],"height":420}
        if "dashboard_config" not in st.session_state:
            st.session_state.dashboard_config=dict(default_dash)
        fv=st.session_state.get("dashboard_form_version",0)
        names=[x["name"] for x in definitions]
        if definitions:
            selected_name=st.selectbox("Saved dashboard",names,key="dashboard_selected")
            selected=next(x for x in definitions if x["name"]==selected_name)
            a,b,c,d=st.columns(4,vertical_alignment="bottom")
            if a.button("Load dashboard",icon=":material/folder_open:",width="stretch"):
                st.session_state.dashboard_config=dict(selected["definition"])
                st.session_state.dashboard_edit_id=selected["dashboard_id"]
                st.session_state.dashboard_form_version=fv+1
                st.rerun()
            if b.button("Duplicate dashboard",icon=":material/content_copy:",width="stretch"):
                existing_names={x["name"].casefold() for x in definitions}
                copy_name=f"{selected_name} copy"
                suffix=2
                while copy_name.casefold() in existing_names:
                    copy_name=f"{selected_name} copy {suffix}"
                    suffix+=1
                dup_def={**selected["definition"],"title":copy_name[:120]}
                identifier=db.save_dashboard(copy_name,dup_def)
                db.record_audit_event("dashboard_duplicated",details={"dashboard_id":identifier,"name":copy_name})
                st.session_state.dashboard_config=dup_def
                st.session_state.dashboard_edit_id=identifier
                st.session_state.dashboard_form_version=fv+1
                st.rerun()
            if d.button("New dashboard",icon=":material/add:",width="stretch"):
                st.session_state.dashboard_config=dict(default_dash)
                st.session_state.dashboard_edit_id=None
                st.session_state.dashboard_form_version=fv+1
                st.rerun()
            delete_confirm=c.checkbox("Confirm delete",key="dashboard_delete_confirm")
            if c.button("Delete selected",disabled=not delete_confirm,icon=":material/delete:",width="stretch"):
                deleted=db.delete_dashboard(selected["dashboard_id"])
                if deleted:db.record_audit_event("dashboard_deleted",details={"dashboard_id":selected["dashboard_id"],"name":selected_name})
                if st.session_state.get("dashboard_edit_id")==selected["dashboard_id"]:
                    st.session_state.dashboard_edit_id=None
                st.session_state.pop("dashboard_delete_confirm",None);st.success("Dashboard deleted.");st.rerun()
        config=st.session_state.dashboard_config
        record_cols=pd.DataFrame(rows).columns.tolist() if rows else []
        group_fields=[x for x in ("branch","college_tier","company_type","job_role") if x in record_cols]
        branch_options=["All"]+sorted({str(r["branch"]) for r in rows})
        tier_options=["All"]+sorted({str(r["college_tier"]) for r in rows})
        metrics=["Student count","Placement rate","Average CGPA","Average coding score","Average salary value"]
        with st.form("dashboard_definition_form",border=True):
            title=st.text_input("Dashboard title",value=config.get("title","Placement dashboard"),key=f"dash_title_{fv}")
            description=st.text_input("Description",value=config.get("description",""),key=f"dash_desc_{fv}")
            one,two,three=st.columns(3)
            group_by=one.selectbox("Group dimension",group_fields,index=group_fields.index(config.get("group_by")) if config.get("group_by") in group_fields else 0,key=f"dash_group_{fv}")
            chart_type=two.selectbox("Chart type",["Bar","Line","Donut"],index=["Bar","Line","Donut"].index(config.get("chart_type","Bar")),key=f"dash_chart_{fv}")
            height=three.selectbox("Chart height",[320,420,520],index=[320,420,520].index(config.get("height",420)),key=f"dash_height_{fv}")
            measure=st.multiselect("Chart metrics",metrics,default=[m for m in config.get("metrics",[]) if m in metrics],key=f"dash_metrics_{fv}")
            f1,f2,f3=st.columns(3)
            branch=f1.selectbox("Branch filter",branch_options,index=branch_options.index(config.get("branch","All")) if config.get("branch") in branch_options else 0,key=f"dash_branch_{fv}")
            tier=f2.selectbox("College-tier filter",tier_options,index=tier_options.index(config.get("tier","All")) if config.get("tier") in tier_options else 0,key=f"dash_tier_{fv}")
            status=f3.selectbox("Placement status",["All","Placed","Not placed"],index=["All","Placed","Not placed"].index(config.get("status","All")),key=f"dash_status_{fv}")
            kpis=st.multiselect("KPI widgets",["Students","Placed","Placement rate","Average CGPA","Average coding score"],default=[x for x in config.get("kpis",[]) if x in ["Students","Placed","Placement rate","Average CGPA","Average coding score"]],key=f"dash_kpis_{fv}")
            build=st.form_submit_button("Apply dashboard configuration",type="primary")
        if build:
            if not title.strip() or not measure:st.error("Enter a title and select at least one chart metric.")
            else:
                config={"title":title.strip(),"description":description,"group_by":group_by,"metrics":measure,"chart_type":chart_type,"branch":branch,"tier":tier,"status":status,"kpis":kpis,"height":height}
                st.session_state.dashboard_config=config
        config=st.session_state.dashboard_config
        # Cross-filtering: every filter controls the same database-backed cohort and drill-down chart.
        cohort=[r for r in rows if (config.get("branch","All")=="All" or str(r["branch"])==config["branch"])
                and (config.get("tier","All")=="All" or str(r["college_tier"])==config["tier"])
                and (config.get("status","All")=="All" or int(r["placed"])==(1 if config["status"]=="Placed" else 0))]
        drill_values=["All"]+sorted({str(r[config["group_by"]]) for r in cohort})
        drill=st.selectbox(f"Cross-filter and drill down by {config['group_by']}",drill_values,key="dashboard_drill_filter")
        if drill!="All":cohort=[r for r in cohort if str(r[config["group_by"]])==drill]
        summary=summarize(cohort);kpi_values={"Students":("Students",f"{summary['total_students']:,}"),"Placed":("Placed",f"{summary['placed_students']:,}"),"Placement rate":("Placement rate",f"{summary['placement_percentage']:.2f}%"),"Average CGPA":("Average CGPA",f"{summary['average_cgpa']:.2f}" if summary["average_cgpa"] is not None else "—"),"Average coding score":("Average coding score",f"{summary['average_coding_score']:.2f}" if summary["average_coding_score"] is not None else "—")}
        if config.get("kpis"):metric_grid([(kpi_values[k][0],kpi_values[k][1],f"Filtered and drilled cohort: {len(cohort):,} database records.") for k in config["kpis"]])
        if not cohort:st.info("No records match the selected dashboard filters.")
        else:
            df=pd.DataFrame(cohort);aggregations={"Student count":("student_id","count"),"Placement rate":("placed","mean"),"Average CGPA":("cgpa","mean"),"Average coding score":("coding_score","mean"),"Average salary value":("salary_lpa","mean")}
            grouped=df.groupby(config["group_by"],dropna=False);visual=grouped.size().rename("Student count").to_frame()
            for label,(column,operation) in aggregations.items():
                if label=="Student count":continue
                values=pd.to_numeric(df[column],errors="coerce")
                visual[label]=values.groupby(df[config["group_by"]],dropna=False).agg(operation)
            if "Placement rate" in config["metrics"]:visual["Placement rate"]*=100
            visual=visual.reset_index();section_title(config["title"],config.get("description","")+f" Filtered records: {len(cohort):,}. Group: {config['group_by']}; metric(s): {', '.join(config['metrics'])}.")
            chart_metrics=config["metrics"]
            cols=st.columns(min(2,len(chart_metrics)))
            for index,metric_name in enumerate(chart_metrics):
                with cols[index%len(cols)]:
                    group_label=config['group_by'].replace('_',' ').title()
                    chart_title=(f"Distribution of {metric_name} values by {group_label}" if config["chart_type"]=="Donut" else f"{metric_name} by {group_label}")
                    st.subheader(chart_title)
                    if config["chart_type"]=="Donut":render_donut(visual,config["group_by"],metric_name,alt=chart_title,height=config["height"])
                    elif config["chart_type"]=="Line":render_line(visual,config["group_by"],metric_name,alt=chart_title,key=f"dashboard_line_{index}",height=config["height"])
                    else:render_bar(visual,config["group_by"],metric_name,alt=chart_title,key=f"dashboard_bar_{index}",height=config["height"])
            export_rows=visual.to_dict("records")
            st.download_button("Export dashboard data as CSV",csv_report(export_rows),"dashboard.csv","text/csv")
            st.download_button("Export dashboard data as Excel",excel_report(export_rows,"Dashboard"),"dashboard.xlsx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            st.download_button("Export dashboard summary as PDF",pdf_report(config["title"],{k:v for k,v in summary.items() if isinstance(v,(int,float))}),"dashboard_summary.pdf","application/pdf")
        if st.button("Save / update dashboard",type="primary",icon=":material/save:"):
            try:
                identifier=db.save_dashboard(config["title"],config,st.session_state.get("dashboard_edit_id"))
                db.record_audit_event("dashboard_saved",details={"dashboard_id":identifier,"name":config["title"]})
                st.session_state.dashboard_edit_id=identifier;st.success("Dashboard saved to the local database.");st.rerun()
            except Exception as exc:st.error(f"Could not save dashboard: {exc}")
    finally:db.close()


def sql_lab():
    page_header("SQL lab","Browse schema, run parameterized bounded SELECT queries, save queries and export results.",":material/data_object:")
    db=get_database()
    try:
        schema=db.schema()
        with st.expander("Database schema",expanded=False):show_table(pd.DataFrame(schema),alt="Known database tables and column types.")
        examples=["SELECT branch, COUNT(*) AS students FROM students WHERE branch = ? GROUP BY branch ORDER BY students DESC",
                  "SELECT college_tier, AVG(placed) * 100 AS placement_rate FROM placement_records GROUP BY college_tier",
                  "SELECT branch, AVG(cgpa) AS avg_cgpa FROM assessments JOIN students USING(student_id) GROUP BY branch"]
        saved=saved_items("queries")
        selected_saved=st.selectbox("Load a saved query",["Choose a saved query"]+[q["name"] for q in saved])
        selected_example=st.selectbox("Or choose an example",["Choose an example"]+examples)
        saved_query=next((q["query"] for q in saved if q["name"]==selected_saved),"")
        default_query=saved_query or ("" if selected_example=="Choose an example" else selected_example)
        query=st.text_area("SQL query",value=default_query,height=140,help="Only one SELECT over approved analytics tables is permitted. Use ? placeholders and JSON array parameters.")
        parameters_text=st.text_input("Parameters (JSON array)",value="[]",help='Example: ["CSE"]')
        save_name=st.text_input("Save query as",value=selected_saved if selected_saved!="Choose a saved query" else "")
        a,b,c=st.columns([1,1,2])
        run=a.button("Run query",type="primary",icon=":material/play_arrow:")
        if b.button("Save query",icon=":material/save:"):
            try:
                if not query.strip():raise ValueError("Enter a SELECT query first.")
                save_item("queries",save_name,{"query":query});st.success("Query saved locally.");st.rerun()
            except Exception as exc:st.error(f"Could not save query: {exc}")
        if c.button("Delete selected saved query",disabled=selected_saved=="Choose a saved query",icon=":material/delete:"):
            record=next((q for q in saved if q["name"]==selected_saved),None)
            if record and delete_item("queries",record["id"]):st.success("Saved query deleted.");st.rerun()
        if run:
            parameters=[]
            try:
                parameters=json.loads(parameters_text)
                if not isinstance(parameters,list):raise ValueError("Parameters must be a JSON array.")
                result=db.read_only_query(query,parameters=parameters)
                db.save_sql_history(query,parameters,len(result),"success")
                st.session_state["sql_result"]={"rows":result,"query":query,"parameters":parameters}
            except Exception as exc:
                try:db.save_sql_history(query,parameters,None,"error",str(exc)[:500])
                except Exception:pass
                st.session_state.pop("sql_result",None)
                st.error(f"Query rejected or failed: {exc}")
        saved_result=st.session_state.get("sql_result")
        if saved_result:
            result=saved_result["rows"];section_title("Query result",f"{len(result):,} rows returned; results are capped at 200.")
            if result:
                show_table(pd.DataFrame(result),alt=f"SQL Lab result: {len(result)} returned rows.")
                with st.container(horizontal=True, gap="small"):
                    st.download_button("Download CSV",csv_report(result),"sql_results.csv","text/csv",icon=":material/download:")
                    st.download_button("Download Excel",excel_report(result,"SQL Results"),"sql_results.xlsx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",icon=":material/table_view:")
            else:
                st.info("Query executed successfully and returned 0 rows.", icon=":material/info:")
        history=db.sql_history(100)
        if history:
            section_title("Persistent query history","Queries, parameters, timestamp, outcome and errors are stored locally.")
            statuses=["All"]+sorted({item["status"] for item in history})
            status=st.selectbox("History status",statuses,key="sql_history_status")
            selected=[item for item in history if status=="All" or item["status"]==status]
            show_table(pd.DataFrame(selected),alt="Persistent SQL query execution history.")
            if selected:
                detail=st.selectbox("Inspect query",[item["query_id"] for item in selected],key="sql_history_detail")
                with st.expander("Selected query detail"):
                    st.json(next(item for item in selected if item["query_id"]==detail))
    finally:db.close()


def hugging_face_assistant():
    page_header("Hugging Face AI assistant","Hosted responses use the configured Inference Providers endpoint and verified local tool results.",":material/smart_toy:")
    service=HuggingFaceService();st.caption(f"Model: {service.model}; hosted token configured: {'Yes' if service.configured else 'No'}")
    if not service.configured:st.warning("No hosted response will be fabricated. Configure HF_TOKEN in the project .env to enable Hugging Face.")
    if "hf_messages" not in st.session_state:st.session_state.hf_messages=[]
    for item in st.session_state.hf_messages:
        with st.chat_message(item["role"]):
            st.write(item["content"])
            if item.get("meta"):
                st.caption(item["meta"])
    prompt=st.chat_input("Ask a question about the placement data",max_chars=4000)
    if prompt:
        st.session_state.hf_messages.append({"role":"user","content":prompt})
        with st.chat_message("user"):
            st.write(prompt)
        try:
            result=PlacementAgent().ask(prompt)
            content=result["answer"]
            tools_label=", ".join(result.get("tools",[])) or result.get("tool","none")
            meta=f"Tools executed: {tools_label}; execution mode: {result['activity'].get('mode','local')}."
            st.session_state.hf_messages.append({"role":"assistant","content":content,"meta":meta})
            with st.chat_message("assistant"):
                if result.get("trace"):
                    with st.status(f"Executed {len(result['trace'])} tool step(s)", type="compact", state="complete"):
                        for step in result["trace"]:
                            st.write(f"Step {step.get('step')}: `{step.get('tool')}` — {step.get('status')}")
                st.write(content)
                st.caption(meta)
            if result.get("llm_status"):st.warning(f"Hosted model unavailable: {result['llm_status']}. The displayed answer comes from the executed local tool result.")
        except Exception as exc:st.error(f"Assistant task failed: {exc}")


def agentic_workspace():
    page_header("Agentic AI workspace","Describe a task in natural language. The agent can select, execute and inspect multiple approved tools.",":material/robot_2:")
    service=HuggingFaceService()
    if service.configured:st.success(f"Hugging Face configured; model: {service.model}. A genuine tool-call loop will be used.")
    else:st.warning(f"Hugging Face is not configured. Tasks run through the transparent deterministic local intent router; no LLM response is simulated. Add HF_TOKEN to enable dynamic LLM tool selection. Model: {service.model}.")
    request=st.text_area("Task for the agent",placeholder="Compare placement by branch, inspect the model metrics, then prepare a report.",height=100,max_chars=4000)
    if st.button("Plan and execute task",type="primary",icon=":material/robot_2:",disabled=not request.strip()):
        try:
            result=PlacementAgent().ask(request)
            st.session_state["last_agent_result"]=result
            st.success(result["activity"]["status"].replace("_"," ").title())
            st.markdown(result["answer"])
            if result.get("llm_status"):st.warning(f"LLM step failed: {result['llm_status']}. Results below are based on executed local tools.")
            with st.expander("Execution trace",expanded=True):st.json(result["trace"],expanded=False)
        except Exception as exc:st.error(f"Agent task failed safely: {exc}")
    with st.expander("Single approved tool execution (offline diagnostics)"):
        from src.agent import TOOL_NAMES
        tool=st.selectbox("Approved tool",sorted(TOOL_NAMES))
        args_text=st.text_area("Tool arguments (JSON object)",value="{}",key="direct_tool_args")
        if st.button("Execute one tool",icon=":material/terminal:"):
            try:
                result=PlacementAgent().execute_direct(tool,json.loads(args_text))
                st.session_state["last_agent_result"]={"activity":result["activity"],"trace":result["activity"]["steps"]}
                if result["activity"]["status"]=="success":st.json(result["result"],expanded=False)
                else:st.error(result["activity"].get("error","Tool failed."))
                st.caption("This direct tool call was recorded in persistent execution history.")
            except Exception as exc:st.error(f"Tool arguments rejected: {exc}")


def agent_execution_history():
    page_header("Agent execution history","Persistent local audit records of requests, tools, steps, outcomes and errors.",":material/history:")
    db=get_database()
    try:
        history=db.agent_executions(500)
        if not history:st.info("No agent executions have been recorded yet.");return
        status_options=["All"]+sorted({item["status"] for item in history})
        status=st.selectbox("Filter by outcome",status_options)
        filtered=[item for item in history if status=="All" or item["status"]==status]
        summary=[{"timestamp":item["created_at"],"status":item["status"],"tools":", ".join(item["selected_tools"]),"request":item["request"],"error":item["error"]} for item in filtered]
        show_table(pd.DataFrame(summary),alt="Persistent agent execution records with timestamps, tools, statuses and errors.")
        if filtered:
            selected=st.selectbox("Inspect execution",[item["execution_id"] for item in filtered])
            detail=next(item for item in filtered if item["execution_id"]==selected)
            with st.expander("Execution details",expanded=True):st.json(detail,expanded=False)
            st.download_button("Download filtered execution history",csv_report(summary),"agent_execution_history.csv","text/csv")
    finally:db.close()


def reports_exports():
    rows=read_records();page_header("Reports and exports","Filter aggregate analytics and download PDF, Excel and CSV reports.",":material/file_download:")
    selected=_filters(rows,"reports");_summary_kpis(selected);_download_summary(selected,"placement")
    source=ROOT/"dataset"/"raw"/"initial.csv";source_rows,source_columns=load_csv(source);quality=quality_report(source_rows,source_columns)
    q_score,_=quality_score(quality)
    quality_rows=[{"section":"missing_values","field":k,"details":v} for k,v in quality["missing_values"].items()]
    quality_rows += [{"section":"warning","field":item["type"],"details":json.dumps(item,default=str)} for item in quality["warnings"]]
    quality_summary={"rows":quality["rows"],"columns":quality["columns"],"quality_score":f"{q_score}/100",
                     "blocking_errors":len(quality["errors"]),"warnings":len(quality["warnings"]),
                     "duplicate_rows":quality["duplicate_rows"],"duplicate_student_ids":quality["duplicate_student_ids"]}
    with st.container(horizontal=True, gap="small"):
        st.download_button("Download dataset quality report (Excel)",excel_report(quality_rows,"Quality"),"dataset_quality.xlsx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        st.download_button("Download dataset quality report (PDF)",pdf_report("Dataset Quality Report",quality_summary),"dataset_quality.pdf","application/pdf")
        st.download_button("Download dataset quality report (JSON)",json.dumps(quality,indent=2),"dataset_quality.json","application/json")
    for kind in ("placement", "salary"):
        path = MODEL_DIR / f"{kind}_evaluation.json"
        if path.exists():
            evaluation=json.loads(path.read_text(encoding="utf-8"))
            clean_rows=[{"model":name,**{k:(json.dumps(v) if isinstance(v,list) else v) for k,v in metrics.items() if k!="precision_recall_curve"}}
                        for name,metrics in evaluation.get("models",{}).items()]
            chosen=evaluation.get("chosen_model","Unknown")
            chosen_metrics=evaluation.get("models",{}).get(chosen,{})
            pdf_summary={"chosen_model":chosen,**{k:v for k,v in chosen_metrics.items() if isinstance(v,(int,float))}}
            with st.container(horizontal=True, gap="small"):
                st.download_button(f"Download {kind} evaluation JSON", path.read_bytes(), path.name, "application/json")
                st.download_button(f"Download {kind} model metrics (Excel)",excel_report(clean_rows,kind.title()),f"{kind}_evaluation.xlsx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                st.download_button(f"Download {kind} model summary (PDF)",pdf_report(f"{kind.title()} Model Evaluation",pdf_summary),f"{kind}_evaluation.pdf","application/pdf")
    history = prediction_history()
    if history:
        redacted = [{k:v for k,v in record.items() if k not in ("student_name", "student_id")} for record in history]
        st.download_button("Download privacy-minimized prediction history", csv_report(redacted), "prediction_history.csv", "text/csv")
        st.download_button("Download prediction history (Excel)",excel_report(redacted,"Predictions"),"prediction_history.xlsx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def system_health():
    page_header("System health and settings", "Inspect local configuration and run real connection checks.", ":material/health_and_safety:")
    os_mod = __import__("os")
    service = HuggingFaceService()
    db_backend = "MySQL" if os_mod.getenv("DB_HOST") else "SQLite local fallback"
    db_connected = False
    dataset_rows = 0
    audit = []
    db_error = None
    db = None
    try:
        db = get_database()
        db_connected = db.test_connection()
        dataset_rows = len(db.records())
        audit = db.recent_audit_events(100)
    except Exception as exc:
        db_error = str(exc)
    finally:
        if db is not None:
            try:
                db.close()
            except Exception:
                pass
    if db_error:
        st.error(f"Database connection issue ({db_backend}): {db_error}", icon=":material/error:")
    checks = [
        {"component": "Database", "status": "Connected" if db_connected else "Error", "details": f"{db_backend} ({dataset_rows:,} student rows)"},
        {"component": "Source dataset", "status": "Present" if (ROOT / "dataset" / "raw" / "initial.csv").exists() else "Missing", "details": "dataset/raw/initial.csv"},
        {"component": "Placement model", "status": "Loaded" if (MODEL_DIR / "placement_model.pkl").exists() else "Not trained", "details": "models/placement_model.pkl"},
        {"component": "Salary model", "status": "Loaded" if (MODEL_DIR / "salary_model.pkl").exists() else "Not trained", "details": "models/salary_model.pkl"},
        {"component": "Hugging Face LLM", "status": "Token configured" if service.configured else "Not configured", "details": service.model},
        {"component": "MySQL adapter", "status": "Configured" if bool(os_mod.getenv("DB_HOST")) else "SQLite default active", "details": os_mod.getenv("DB_HOST") or "Set DB_HOST in .env to enable"},
    ]
    show_table(pd.DataFrame(checks), alt="Application and integration health status.")
    if audit:
        section_title("Recent audit events","Local actions are recorded without storing secrets or prediction profile features.")
        show_table(pd.DataFrame(audit),alt="Recent local dataset, model, dashboard and prediction audit events.")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Test database connection", icon=":material/sync:", width="stretch"):
            test_db = None
            try:
                test_db = get_database()
                st.success(f"Connected ({'MySQL' if test_db.mysql else 'SQLite'}): {test_db.test_connection()}")
            except Exception as exc:
                st.error(f"Database connection test failed: {exc}")
            finally:
                if test_db is not None:
                    try:
                        test_db.close()
                    except Exception:
                        pass
    with col2:
        if st.button("Test Hugging Face connection", icon=":material/cloud:", width="stretch"):
            if not service.configured:
                st.error("HF_TOKEN is not configured; no request was sent.")
            else:
                try:
                    st.success(str(service.complete([{"role":"user","content":"Reply with OK."}]).get("content", "Connection succeeded.")))
                except Exception as exc:
                    st.error(f"Hugging Face connection test failed: {exc}")
    st.caption("Secrets are read from environment variables or the project .env file and are never displayed.")


PAGE_ITEMS = [
    ("Executive Overview", "executive_overview", ":material/space_dashboard:"),
    ("Dataset Management", "dataset_management", ":material/table_view:"),
    ("Data Quality", "data_quality", ":material/verified:"),
    ("Placement Analytics", "placement_analytics", ":material/insights:"),
    ("Branch Analytics", "branch_analytics", ":material/account_tree:"),
    ("College-Tier Analytics", "college_tier_analytics", ":material/school:"),
    ("Student Performance Analytics", "student_performance_analytics", ":material/assessment:"),
    ("Skill Analytics", "skill_analytics", ":material/psychology:"),
    ("Student Search", "student_search", ":material/search:"),
    ("Placement Prediction", "placement_prediction_page", ":material/trending_up:"),
    ("Salary Estimation", "salary_estimation_page", ":material/payments:"),
    ("Skill Gap Analysis", "skill_gap_analysis", ":material/target:"),
    ("ML Model Centre", "ml_model_centre", ":material/model_training:"),
    ("Dashboard Builder", "dashboard_builder", ":material/dashboard:"),
    ("SQL Lab", "sql_lab", ":material/data_object:"),
    ("Hugging Face AI Assistant", "hugging_face_assistant", ":material/smart_toy:"),
    ("Agentic AI Workspace", "agentic_workspace", ":material/robot_2:"),
    ("Agent Execution History", "agent_execution_history", ":material/history:"),
    ("Reports and Exports", "reports_exports", ":material/file_download:"),
    ("System Health and Settings", "system_health", ":material/health_and_safety:"),
]

PAGE_FUNCTIONS = {
    "executive_overview": executive_overview, "dataset_management": dataset_management,
    "data_quality": data_quality, "placement_analytics": placement_analytics,
    "branch_analytics": branch_analytics, "college_tier_analytics": college_tier_analytics,
    "student_performance_analytics": student_performance_analytics, "skill_analytics": skill_analytics,
    "student_search": student_search, "placement_prediction_page": placement_prediction_page,
    "salary_estimation_page": salary_estimation_page, "skill_gap_analysis": skill_gap_analysis,
    "ml_model_centre": ml_model_centre, "dashboard_builder": dashboard_builder, "sql_lab": sql_lab,
    "hugging_face_assistant": hugging_face_assistant, "agentic_workspace": agentic_workspace,
    "agent_execution_history": agent_execution_history, "reports_exports": reports_exports, "system_health": system_health,
}




