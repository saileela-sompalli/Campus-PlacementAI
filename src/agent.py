"""Tool-using placement analytics agent with safe local intent routing."""
from __future__ import annotations
import json, re
import logging
import math
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from src.analytics import summarize, grouped_placement, skill_summary, search, skill_gaps
from src.dataset import quality_report
from src.database import get_database
from src.hf_service import HuggingFaceService
from src.ml import predict_placement, estimate_salary
from src.reports import csv_report, excel_report, pdf_report
logger=logging.getLogger(__name__)

TOOLS = [
 {"type":"function","function":{"name":"dataset_analysis","description":"Inspect dataset quality and compute overall or grouped placement statistics.","parameters":{"type":"object","properties":{"group_by":{"type":"string","enum":["branch","college_tier","company_type","job_role"]}},"additionalProperties":False}}},
 {"type":"function","function":{"name":"sql_analytics","description":"Run an approved read-only SELECT query against the analytics tables.","parameters":{"type":"object","properties":{"query":{"type":"string"}},"required":["query"],"additionalProperties":False}}},
 {"type":"function","function":{"name":"search_records","description":"Search authorized student IDs, branches, skills, company types and job roles. Does not return student names.","parameters":{"type":"object","properties":{"query":{"type":"string"},"category":{"type":"string","enum":["All","Students","Branches","Skills","Companies","Job roles"]}},"required":["query"],"additionalProperties":False}}},
 {"type":"function","function":{"name":"placement_prediction","description":"Predict placement from a complete pre-placement student feature object.","parameters":{"type":"object","properties":{"student":{"type":"object"}},"required":["student"],"additionalProperties":False}}},
 {"type":"function","function":{"name":"salary_estimation","description":"Estimate the dataset salary_lpa field for a pre-placement feature object.","parameters":{"type":"object","properties":{"student":{"type":"object"}},"required":["student"],"additionalProperties":False}}},
 {"type":"function","function":{"name":"model_evaluation","description":"Read saved classification and salary-regression evaluation reports.","parameters":{"type":"object","properties":{},"additionalProperties":False}}},
 {"type":"function","function":{"name":"skill_gap_analysis","description":"Compare a provided student skills with the placed cohort.","parameters":{"type":"object","properties":{"student":{"type":"object"}},"required":["student"],"additionalProperties":False}}},
 {"type":"function","function":{"name":"report_generation","description":"Generate downloadable CSV, Excel and PDF reports from current database analytics.","parameters":{"type":"object","properties":{"format":{"type":"string","enum":["csv","pdf","excel","both","all"]}},"additionalProperties":False}}},
]
TOOL_NAMES = {t["function"]["name"] for t in TOOLS}


class PlacementAgent:
    def __init__(self, db=None, model_dir=None, report_dir=None, llm=None):
        self.db = db
        self.model_dir = Path(model_dir or Path(__file__).resolve().parents[1] / "models")
        self.report_dir = Path(report_dir or Path(__file__).resolve().parents[1] / "reports" / "generated")
        self.llm = llm or HuggingFaceService()
        self.activity = []
        self.max_tool_calls = 6

    def _data(self):
        db = self.db or get_database()
        try:return db.records()
        finally:
            if not self.db:db.close()

    def run_tool(self, name, arguments):
        if name not in TOOL_NAMES: raise ValueError("Unknown or unauthorized tool.")
        args = arguments or {}; rows = self._data()
        if name == "dataset_analysis":
            grouped = args.get("group_by")
            comparisons = {}
            for feature in ("cgpa", "coding_score", "communication_score", "aptitude_score", "internships", "projects", "resume_score"):
                comparisons[feature] = {}
                for label in (0, 1):
                    cohort = [r for r in rows if int(r["placed"]) == label]
                    comparisons[feature]["placed" if label else "not_placed"] = round(
                        sum(float(r[feature]) for r in cohort)/len(cohort), 3) if cohort else None
            return {"summary": summarize(rows), "quality": quality_report(rows, list(rows[0]) if rows else []),
                    "grouped": grouped_placement(rows, grouped) if grouped else None,
                    "group_by": grouped, "group_comparisons": comparisons, "skills": skill_summary(rows)}
        if name == "sql_analytics":
            db=self.db or get_database()
            try:return db.read_only_query(args.get("query", ""), limit=200, ai_safe=True)
            finally:
                if not self.db:db.close()
        if name == "search_records":
            db=self.db or get_database()
            try:return db.search_records(args.get("query", ""),args.get("category", "All"))
            finally:
                if not self.db:db.close()
        if name == "placement_prediction":
            student = self._validate_student(args.get("student"))
            return predict_placement(student, self.model_dir)
        if name == "salary_estimation":
            student = self._validate_student(args.get("student"))
            return estimate_salary(student, self.model_dir)
        if name == "model_evaluation":
            reports={}
            for filename in ("placement_evaluation.json","salary_evaluation.json"):
                path=self.model_dir/filename
                if path.exists(): reports[filename.replace("_evaluation.json","")]=json.loads(path.read_text(encoding="utf-8"))
            if not reports: raise FileNotFoundError("Train models to generate evaluation reports.")
            return reports
        if name == "skill_gap_analysis":
            student = args.get("student")
            if not isinstance(student, dict): raise ValueError("Provide student skills to analyze.")
            return skill_gaps(rows, student)
        if name == "report_generation":
            summary = summarize(rows); self.report_dir.mkdir(parents=True, exist_ok=True)
            now = datetime.now().strftime("%Y%m%d_%H%M%S")
            results = {}
            fmt = args.get("format", "all")
            if fmt not in {"csv","pdf","excel","both","all"}:raise ValueError("Report format must be csv, excel, pdf, both, or all.")
            if fmt in ("csv", "both", "all"):
                path = self.report_dir / f"placement_summary_{now}.csv"
                path.write_text(csv_report([summary]), encoding="utf-8-sig"); results["csv"] = str(path)
            if fmt in ("excel","all"):
                path=self.report_dir/f"placement_summary_{now}.xlsx"
                path.write_bytes(excel_report([summary],"Placement Summary"));results["excel"]=str(path)
            if fmt in ("pdf", "both", "all"):
                path = self.report_dir / f"placement_summary_{now}.pdf"
                path.write_bytes(pdf_report("Campus Placement Analytics", summary)); results["pdf"] = str(path)
            return results
        raise ValueError("Tool was not implemented.")

    @staticmethod
    def _validate_student(student):
        features = {"cgpa", "branch", "college_tier", "python_skill", "dsa_skill", "ml_skill", "web_dev_skill",
                    "coding_score", "communication_score", "aptitude_score", "internships", "projects", "backlogs", "resume_score", "skill_score"}
        if not isinstance(student, dict) or features - set(student):
            raise ValueError("Student input must include all pre-placement features: " + ", ".join(sorted(features-set(student or {}))))
        forbidden = {"student_id", "student_name", "placed", "salary_lpa", "company_type", "job_role"}
        if forbidden & student.keys(): raise ValueError("Identifiers and post-placement fields are not prediction inputs.")
        allowed=features
        if set(student)-allowed:raise ValueError("Prediction input contains unsupported fields: "+", ".join(sorted(set(student)-allowed)))
        normalized = dict(student)
        normalized["branch"] = str(normalized["branch"]).strip()
        if normalized["branch"] not in {"CSE","Civil","ECE","EEE","IT","Mechanical"}:raise ValueError("Select a recognized branch.")
        tier = str(normalized["college_tier"]).strip()
        if tier.endswith(".0"):
            tier = tier[:-2]
        if tier not in {"1","2","3"}:raise ValueError("College tier must be 1, 2, or 3.")
        normalized["college_tier"] = tier
        ranges={"cgpa":(0,10),"coding_score":(0,100),"communication_score":(0,10),"aptitude_score":(0,100),"internships":(0,100),"projects":(0,100),"backlogs":(0,100),"resume_score":(0,500),"skill_score":(0,4)}
        for field,(low,high) in ranges.items():
            try:value=float(normalized[field])
            except (TypeError,ValueError):raise ValueError(f"{field} must be numeric.")
            if not math.isfinite(value) or not low<=value<=high:raise ValueError(f"{field} must be between {low} and {high}.")
            if isinstance(normalized[field], str):
                normalized[field] = int(value) if value.is_integer() and field in {"internships","projects","backlogs","skill_score"} else value
        for field in ("python_skill","dsa_skill","ml_skill","web_dev_skill"):
            raw = normalized[field]
            if isinstance(raw, bool):
                normalized[field] = int(raw)
            elif isinstance(raw, (int, float)) and not isinstance(raw, bool) and raw in (0, 1):
                normalized[field] = int(raw)
            elif isinstance(raw, str) and raw.strip() in {"0", "1", "0.0", "1.0"}:
                normalized[field] = int(float(raw.strip()))
            else:
                raise ValueError(f"{field} must be 0 or 1.")
        return normalized

    def _local_route(self, request):
        plan = self._local_route_plan(request)
        return plan[0]

    def _local_route_plan(self, request):
        q = request.casefold()
        steps = []
        if any(x in q for x in ("skill gap", "missing skill", "skills should", "improve skills")):
            steps.append(("skill_gap_analysis", {}))
        if any(x in q for x in ("predict", "probability")) and "placement" in q:
            steps.append(("placement_prediction", {}))
        if any(x in q for x in ("estimate salary", "predict salary", "salary estimation", "my salary", "earning")):
            steps.append(("salary_estimation", {}))
        if any(x in q for x in ("highest", "top ", "best ", "maximum", "max ")) and any(x in q for x in ("placement", "salary", "package", "lpa", "cgpa")):
            if "cgpa" in q:
                sql = "SELECT s.student_id, s.branch, s.college_tier, s.cgpa, p.placed, p.company_type, p.job_role, p.salary_lpa FROM students s JOIN placement_records p USING(student_id) ORDER BY s.cgpa DESC LIMIT 5"
            else:
                sql = "SELECT s.student_id, s.branch, s.college_tier, s.cgpa, p.company_type, p.job_role, p.salary_lpa FROM students s JOIN placement_records p USING(student_id) WHERE p.placed = 1 ORDER BY p.salary_lpa DESC LIMIT 5"
            steps.append(("sql_analytics", {"query": sql}))
        if any(x in q for x in ("search", "find student", "lookup", "which students", "who has")):
            term = re.sub(r"(?i)\b(search|find|student|students|which|who|know|has|lookup|for|about)\b", "", request).strip()
            steps.append(("search_records", {"query": term or request, "category": "All"}))
        if any(x in q for x in ("branch", "tier", "company", "role", "overall", "placement rate", "placement percentage", "summarize", "summary", "dataset", "quality", "skill")):
            group = ("branch" if "branch" in q else "college_tier" if "tier" in q
                     else "company_type" if "company" in q else "job_role" if "role" in q else None)
            if not any(t == "skill_gap_analysis" for t, _ in steps):
                steps.append(("dataset_analysis", {"group_by": group} if group else {}))
        if any(x in q for x in ("model performance", "model evaluation", "model metrics", "how accurate", "f1 score", "roc auc", "metrics")):
            steps.append(("model_evaluation", {}))
        if any(x in q for x in ("report", "download", "export")):
            steps.append(("report_generation", {"format": "all"}))
        if not steps:
            group = "branch" if "branch" in q else "college_tier" if "tier" in q else None
            steps.append(("dataset_analysis", {"group_by": group} if group else {}))
        # Deduplicate while preserving order
        seen = set()
        unique_steps = []
        for name, args in steps:
            key = (name, json.dumps(args, sort_keys=True))
            if key not in seen:
                seen.add(key)
                unique_steps.append((name, args))
        return unique_steps[:3]

    def ask(self, request, history=None):
        if not request.strip(): raise ValueError("Enter a question first.")
        if len(request)>4000:raise ValueError("Agent requests are limited to 4,000 characters.")
        entry = {"execution_id":str(uuid4()),"request":request.strip(), "time":datetime.now(timezone.utc).isoformat(),
                 "tools":[],"steps":[],"status":"started","error":None,
                 "mode":"hosted_pending" if self.llm.configured else "local_no_token"}
        self.activity.append(entry)
        tool_results = []
        llm_error = None
        answer = None
        failed_tools = False
        if self.llm.configured:
            system = ("You are a campus placement analytics agent. Choose available tools for data questions; "
                      "never answer analytics from memory. Ask for missing student prediction inputs. Use no tools for casual greetings. "
                      "Only state facts supported by tool output. Do not write SQL except a SELECT over approved tables. "
                      "Inspect each tool result before deciding whether a second tool is needed. Keep student data private.")
            messages = [{"role":"system","content":system}, {"role":"user","content":request}]
            used_calls=0
            while used_calls < self.max_tool_calls:
                try:
                    choice = self.llm.complete(messages, TOOLS)
                    calls = (choice.get("tool_calls") or [])[:min(2,self.max_tool_calls-used_calls)]
                    if not calls:
                        answer = choice.get("content")
                        break
                    entry["mode"]="hosted_tool_loop"
                    messages.append({"role":"assistant","content":choice.get("content"),"tool_calls":calls})
                    for call in calls:
                        used_calls+=1; started=datetime.now(timezone.utc).isoformat()
                        function=call.get("function",{});tool_name=function.get("name","")
                        if tool_name:entry["tools"].append(tool_name)
                        trace={"step":len(entry["steps"])+1,"started_at":started,"tool":tool_name,"status":"running"}
                        try:
                            if tool_name not in TOOL_NAMES: raise ValueError("LLM selected an unapproved tool.")
                            args=json.loads(function.get("arguments") or "{}")
                            if not isinstance(args,dict):raise ValueError("Tool arguments must be a JSON object.")
                            trace["arguments"]={k:v for k,v in args.items() if k!="student"}
                            if "student" in args:trace["arguments"]["student"]="[validated prediction profile omitted from audit trace]"
                            result=self.run_tool(tool_name,args)
                            trace.update({"status":"success","result_summary":_brief(result)[:2000]})
                            tool_results.append((tool_name,result))
                            tool_content=_brief(result)
                        except Exception as exc:
                            failed_tools=True;trace.update({"status":"error","error":str(exc)[:500]})
                            entry["error"]=str(exc)[:1000]
                            tool_content=json.dumps({"error":str(exc)[:500]})
                        finally:
                            trace["finished_at"]=datetime.now(timezone.utc).isoformat();entry["steps"].append(trace)
                        messages.append({"role":"tool","tool_call_id":call.get("id",""),"name":tool_name or "invalid_tool","content":tool_content})
                except Exception as exc:
                    llm_error=str(exc);entry["steps"].append({"step":len(entry["steps"])+1,"tool":"hugging_face_completion","status":"error","error":llm_error[:500],"finished_at":datetime.now(timezone.utc).isoformat()});break
            if self.llm.configured and used_calls>=self.max_tool_calls and tool_results and not answer:
                try:answer=self.llm.complete(messages).get("content")
                except Exception as exc:llm_error=str(exc)
        if not tool_results:
            # If the model returned without executing a tool, discard that text and
            # answer from the deterministic tool result instead of implying a data lookup.
            answer=None
            if self.llm.configured:entry["mode"]="local_fallback"
            for tool_name, args in self._local_route_plan(request):
                trace={"step":len(entry["steps"])+1,"tool":tool_name,"arguments":args,"status":"running","started_at":datetime.now(timezone.utc).isoformat()}
                try:
                    res = self.run_tool(tool_name, args)
                    tool_results.append((tool_name, res))
                    trace.update({"status":"success","result_summary":_brief(res)[:2000],"finished_at":datetime.now(timezone.utc).isoformat()})
                    entry["steps"].append(trace)
                    if tool_name not in entry["tools"]:
                        entry["tools"].append(tool_name)
                except Exception as exc:
                    failed_tools = True
                    needs_input=("must include all pre-placement features" in str(exc) or
                                 "Provide student skills to analyze" in str(exc))
                    trace.update({"status":"needs_input" if needs_input else "error","error":str(exc)[:500],"finished_at":datetime.now(timezone.utc).isoformat()});entry["steps"].append(trace)
                    if tool_name not in entry["tools"]:entry["tools"].append(tool_name)
                    if not tool_results:
                        entry.update({"status":"needs_input" if needs_input else "error","error":str(exc)[:1000]})
                        if "must include all pre-placement features" in str(exc):
                            answer="To make that estimate, provide the student's pre-placement features in the Placement Prediction or Salary Estimation form."
                        elif needs_input:
                            answer="Please provide the student's Python, DSA, machine learning, and web development skill flags so I can compare them with the placed cohort."
                        else:
                            answer=f"I tried the {tool_name.replace('_',' ')} tool, but it failed: {exc}"
                        entry["final_response"]=answer;self._persist_execution(entry)
                        return {"answer":answer,"tool":tool_name,"tool_result":None,"activity":entry,"llm_status":llm_error,"trace":entry["steps"]}
        tool_names=entry["tools"]
        tool_name=tool_names[0] if tool_names else "none"
        tool_result=tool_results[-1][1]
        entry["selected_tools"]=tool_names
        entry["status"]="partial_success" if failed_tools and tool_results else "success"
        for name in tool_names: logger.info("Agent tool status=success name=%s",name)
        if not answer:
            answer="\n\n".join(_brief(res) for _, res in tool_results)
        if llm_error: answer += "\n\n(LLM unavailable; this answer was assembled from the executed local tool.)"
        entry["final_response"] = answer
        self._persist_execution(entry)
        return {"answer":answer,"tool":tool_name,"tools":tool_names,"tool_result":tool_result,"activity":entry,"llm_status":llm_error,"trace":entry["steps"]}

    def _persist_execution(self, entry):
        db=self.db or get_database()
        try:db.save_agent_execution(entry)
        except Exception:
            logger.exception("Unable to persist agent execution history")
        finally:
            if not self.db:db.close()

    def execute_direct(self, tool_name, arguments, request=None):
        entry={"execution_id":str(uuid4()),"time":datetime.now(timezone.utc).isoformat(),
               "request":request or f"Direct execution: {tool_name}","tools":[tool_name],"status":"started","steps":[],"mode":"direct_tool"}
        started=datetime.now(timezone.utc).isoformat();trace={"step":1,"tool":tool_name,"status":"running","started_at":started,
            "arguments":{k:("[omitted]" if k=="student" else v) for k,v in (arguments or {}).items()}}
        try:
            result=self.run_tool(tool_name,arguments or {})
            trace.update({"status":"success","result_summary":_brief(result)[:2000]});entry["status"]="success"
            entry["final_response"]=_brief(result)
        except Exception as exc:
            result=None;trace.update({"status":"error","error":str(exc)[:500]});entry.update({"status":"error","error":str(exc)[:1000],"final_response":str(exc)[:1000]})
        trace["finished_at"]=datetime.now(timezone.utc).isoformat();entry["steps"].append(trace);self._persist_execution(entry)
        return {"result":result,"activity":entry}


def _brief(result):
    if isinstance(result,dict) and ("placement" in result or "salary" in result):
        parts=[]
        placement=result.get("placement",{})
        salary=result.get("salary",{})
        if placement:
            name=placement.get("chosen_model"); metrics=placement.get("models",{}).get(name,{})
            parts.append(f"Placement model: {name}; F1={metrics.get('f1')}; ROC-AUC={metrics.get('roc_auc')}; "
                         f"recall={metrics.get('recall')}; precision={metrics.get('precision')}.")
        if salary:
            name=salary.get("chosen_model"); metrics=salary.get("models",{}).get(name,{})
            parts.append(f"Salary model: {name}; MAE={metrics.get('mae')}; RMSE={metrics.get('rmse')}; R2={metrics.get('r2')}.")
        return " ".join(parts)
    if isinstance(result, dict) and "summary" in result:
        s = result["summary"]
        answer = (f"Dataset contains {s['total_students']:,} students. {s['placed_students']:,} are placed "
                  f"({s['placement_percentage']:.2f}%). Average CGPA is {s['average_cgpa']:.2f}. ")
        if result.get("grouped"):
            top = max(result["grouped"], key=lambda x: x["placement_rate"])
            answer += f"Highest {result['group_by']} placement rate: {top['group']} ({top['placement_rate']:.2f}%, n={top['students']}). "
        skill_rows = result.get("skills", [])
        if skill_rows:
            best = max(skill_rows, key=lambda x: x["placement_rate_with_skill"]-x["placement_rate_without_skill"])
            answer += (f"Largest observed skill association in this dataset: {best['skill']} "
                       f"({best['placement_rate_with_skill']:.2f}% placement with skill vs "
                       f"{best['placement_rate_without_skill']:.2f}% without). Associations do not show causation. ")
        if result.get("group_comparisons"):
            comparisons = result["group_comparisons"]
            parts = [f"{c.replace('_',' ')}: placed {v['placed']:.2f}, unplaced {v['not_placed']:.2f}"
                     for c,v in comparisons.items() if c in ("coding_score", "cgpa", "communication_score")]
            answer += "Group averages — " + "; ".join(parts) + ". "
        warnings = result.get("quality", {}).get("warnings", [])
        answer += f"Dataset quality report has {len(result.get('quality',{}).get('errors',[]))} blocking errors and {len(warnings)} warnings."
        return answer
    if isinstance(result, dict) and "placement_percentage" in result:
        return f"{result['placement_percentage']:.2f}% placement rate from {result['total_students']:,} students."
    if isinstance(result, dict) and "gaps" in result:
        return "Suggested skill gaps: " + (", ".join(g["skill"] for g in result["gaps"]) or "none identified") + ". " + result["note"]
    if isinstance(result, dict) and {"csv", "excel", "pdf"} & set(result.keys()):
        return "Generated downloadable report files: " + ", ".join(f"{k.upper()}: {Path(v).name}" for k, v in result.items()) + "."
    if isinstance(result, list):
        if result and isinstance(result[0], dict) and "salary_lpa" in result[0]:
            lines = [
                f"{r.get('student_id')} ({r.get('branch')}, tier {r.get('college_tier')}, "
                f"{r.get('company_type')}/{r.get('job_role')}, salary_lpa={r.get('salary_lpa')})"
                for r in result[:5]
            ]
            return "Top matching records (student names omitted for privacy; salary_lpa units are unverified): " + "; ".join(lines)
        return json.dumps(result[:20], ensure_ascii=False, default=str)
    return json.dumps(result, ensure_ascii=False, default=str)
