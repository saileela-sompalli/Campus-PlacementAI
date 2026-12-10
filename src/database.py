"""MySQL-backed relational store with SQLite for fully local no-server operation."""
from __future__ import annotations
import os
import sqlite3
import json
from uuid import uuid4
from pathlib import Path
from contextlib import contextmanager
from src.config import load_local_env

ROOT = Path(__file__).resolve().parents[1]
load_local_env()
SQLITE_PATH = Path(os.getenv("SQLITE_PATH", str(ROOT / "database" / "campus_placement.db")))

SCHEMA = [
"CREATE TABLE IF NOT EXISTS students (student_id VARCHAR(64) PRIMARY KEY, student_name VARCHAR(255) NOT NULL, branch VARCHAR(80), college_tier VARCHAR(20), cgpa DOUBLE)",
"CREATE TABLE IF NOT EXISTS assessments (student_id VARCHAR(64) PRIMARY KEY, coding_score DOUBLE, communication_score DOUBLE, aptitude_score DOUBLE, internships INT, projects INT, backlogs INT, resume_score DOUBLE, skill_score DOUBLE, FOREIGN KEY(student_id) REFERENCES students(student_id))",
"CREATE TABLE IF NOT EXISTS student_skills (student_id VARCHAR(64) PRIMARY KEY, python_skill INT, dsa_skill INT, ml_skill INT, web_dev_skill INT, FOREIGN KEY(student_id) REFERENCES students(student_id))",
"CREATE TABLE IF NOT EXISTS placement_records (student_id VARCHAR(64) PRIMARY KEY, placed INT NOT NULL, company_type VARCHAR(80), job_role VARCHAR(120), salary_lpa DOUBLE, FOREIGN KEY(student_id) REFERENCES students(student_id))",
"CREATE INDEX IF NOT EXISTS idx_student_branch ON students(branch)",
"CREATE INDEX IF NOT EXISTS idx_placement_outcome ON placement_records(placed)",
"CREATE TABLE IF NOT EXISTS agent_executions (execution_id VARCHAR(36) PRIMARY KEY, created_at VARCHAR(40) NOT NULL, request TEXT NOT NULL, selected_tools TEXT, status VARCHAR(30) NOT NULL, trace TEXT, final_response TEXT, error TEXT)",
"CREATE TABLE IF NOT EXISTS dashboard_definitions (dashboard_id VARCHAR(36) PRIMARY KEY, name VARCHAR(120) NOT NULL UNIQUE, definition TEXT NOT NULL, updated_at VARCHAR(40) NOT NULL)",
"CREATE TABLE IF NOT EXISTS sql_query_history (query_id VARCHAR(36) PRIMARY KEY, created_at VARCHAR(40) NOT NULL, query_text TEXT NOT NULL, parameters TEXT, row_count INT, status VARCHAR(30) NOT NULL, error TEXT)",
"CREATE TABLE IF NOT EXISTS audit_events (event_id VARCHAR(36) PRIMARY KEY, created_at VARCHAR(40) NOT NULL, actor VARCHAR(80) NOT NULL, action VARCHAR(100) NOT NULL, status VARCHAR(30) NOT NULL, details TEXT)",
]
MYSQL_SCHEMA = [s.replace("CREATE INDEX IF NOT EXISTS", "CREATE INDEX") for s in SCHEMA]


class Database:
    def __init__(self):
        self.mysql = bool(os.getenv("DB_HOST"))
        self.connection = None

    def connect(self):
        if self.mysql:
            import pymysql
            self.connection = pymysql.connect(host=os.getenv("DB_HOST"), port=int(os.getenv("DB_PORT", "3306")),
                user=os.getenv("DB_USER", ""), password=os.getenv("DB_PASSWORD", ""),
                database=os.getenv("DB_NAME", "campus_placement"), charset="utf8mb4",
                cursorclass=pymysql.cursors.DictCursor, connect_timeout=5, read_timeout=15,
                write_timeout=15, autocommit=False)
        else:
            SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)
            self.connection = sqlite3.connect(SQLITE_PATH, timeout=10)
            self.connection.row_factory = sqlite3.Row
            self.connection.execute("PRAGMA foreign_keys=ON")
        return self

    def test_connection(self):
        if not self.connection:
            self.connect()
        with self.cursor() as cur:
            cur.execute("SELECT 1 AS connected")
            result=cur.fetchone()
        return bool(result["connected"] if isinstance(result,dict) else result[0])

    def schema(self):
        """Return the known application schema without exposing credentials."""
        approved={"students","assessments","student_skills","placement_records",
                  "agent_executions","dashboard_definitions","sql_query_history","audit_events"}
        if self.mysql:
            q="%s"
            sql="SELECT table_name AS table_name,column_name AS column_name,data_type AS data_type,is_nullable AS is_nullable FROM information_schema.columns WHERE table_schema=%s ORDER BY table_name,ordinal_position"
            with self.cursor() as cur:
                cur.execute(sql,(os.getenv("DB_NAME","campus_placement"),)); rows=cur.fetchall()
            return [dict(row) for row in rows if row["table_name"] in approved]
        details=[]
        with self.cursor() as cur:
            for table in sorted(approved):
                cur.execute(f"PRAGMA table_info({table})")
                for row in cur.fetchall():
                    details.append({"table_name":table,"column_name":row["name"],
                                    "data_type":row["type"],"is_nullable":not bool(row["notnull"])})
        return details

    def close(self):
        if self.connection:
            self.connection.close(); self.connection = None

    @contextmanager
    def cursor(self):
        if not self.connection:
            self.connect()
        cursor = self.connection.cursor()
        try:
            yield cursor
        finally:
            cursor.close()

    def setup(self):
        schemas = MYSQL_SCHEMA if self.mysql else SCHEMA
        with self.cursor() as cur:
            for statement in schemas:
                try:
                    cur.execute(statement)
                except Exception as exc:
                    if self.mysql and getattr(exc, "args", (None,))[0] == 1061:
                        continue
                    raise
        self.connection.commit()

    def health(self):
        self.setup()
        with self.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS count FROM students")
            result = cur.fetchone()
        return {"backend": "MySQL" if self.mysql else "SQLite local fallback",
                "connected": True, "students": int(result["count"] if isinstance(result, dict) else result[0])}

    def import_rows(self, rows: list[dict]) -> int:
        """Validate first, then upsert a dataset within one transaction."""
        from src.dataset import EXPECTED_COLUMNS, validate_dataset, clean_for_analysis
        if not rows:
            raise ValueError("No records to import.")
        report = validate_dataset(rows, list(rows[0].keys()))
        if not report["valid"]:
            raise ValueError("Dataset validation failed; import was not started.")
        rows = clean_for_analysis(rows)
        q = "%s" if self.mysql else "?"
        def upsert(table, columns):
            names = ",".join(columns); placeholders = ",".join([q]*len(columns))
            updates = ",".join(f"{c}=VALUES({c})" for c in columns[1:]) if self.mysql else ",".join(f"{c}=excluded.{c}" for c in columns[1:])
            tail = f"ON DUPLICATE KEY UPDATE {updates}" if self.mysql else f"ON CONFLICT({columns[0]}) DO UPDATE SET {updates}"
            sql = f"INSERT INTO {table} ({names}) VALUES ({placeholders}) {tail}"
            cur.executemany(sql, [tuple(row.get(c) for c in columns) for row in rows])
        try:
            with self.cursor() as cur:
                if not self.mysql:
                    cur.execute("PRAGMA foreign_keys=ON")
                upsert("students", ["student_id", "student_name", "branch", "college_tier", "cgpa"])
                upsert("assessments", ["student_id", "coding_score", "communication_score", "aptitude_score", "internships", "projects", "backlogs", "resume_score", "skill_score"])
                upsert("student_skills", ["student_id", "python_skill", "dsa_skill", "ml_skill", "web_dev_skill"])
                upsert("placement_records", ["student_id", "placed", "company_type", "job_role", "salary_lpa"])
            self.connection.commit()
        except Exception:
            self.connection.rollback(); raise
        return len(rows)

    def records(self, limit=250000):
        sql = """SELECT s.*, a.coding_score, a.communication_score, a.aptitude_score, a.internships,
                 a.projects, a.backlogs, a.resume_score, a.skill_score, k.python_skill, k.dsa_skill,
                 k.ml_skill, k.web_dev_skill, p.placed, p.company_type, p.job_role, p.salary_lpa
                 FROM students s JOIN assessments a USING(student_id) JOIN student_skills k USING(student_id)
                 JOIN placement_records p USING(student_id) LIMIT """ + str(max(1, min(int(limit), 250000)))
        with self.cursor() as cur:
            cur.execute(sql); data = cur.fetchall()
        return [dict(row) for row in data]

    def search_records(self, query: str, category="All", limit=100):
        """Search fixed approved columns with parameterized filters and no names."""
        from src.dataset import EXPECTED_COLUMNS
        q=query.casefold().strip()
        if not q: return []
        if any(term in q for term in ("placement rate","placement percentage","placement statistics","overall placement")):
            with self.cursor() as cur:
                cur.execute("SELECT COUNT(*) AS total, SUM(placed) AS placed FROM placement_records")
                row=cur.fetchone()
            total=int(row["total"] if isinstance(row,dict) else row[0]); placed=int((row["placed"] or 0) if isinstance(row,dict) else (row[1] or 0))
            return [{"result_type":"placement_statistics","total_students":total,"placed_students":placed,
                     "unplaced_students":total-placed,"placement_percentage":100*placed/total if total else 0}]
        if any(term in q for term in ("dataset","data quality","reliable")):
            return [{"result_type":"dataset_information","records":len(self.records()),
                     "columns":EXPECTED_COLUMNS,"notes":["Dataset provenance is unverified.",
                     "salary_lpa units are unverified.","resume_score scale is unverified."]}]
        skills={"python":"python_skill","python skill":"python_skill","dsa":"dsa_skill",
            "data structures":"dsa_skill","ml":"ml_skill","machine learning":"ml_skill",
            "web":"web_dev_skill","web development":"web_dev_skill"}
        matched={column for label,column in skills.items() if q in label or label in q}
        if category=="Skills" or (category=="All" and matched):
            if not matched: return []
            column=sorted(matched)[0]
            skill_name=column.replace("_skill","").replace("_"," ").title()
            sql="""SELECT s.student_id,s.branch,s.college_tier,p.placed,p.company_type,p.job_role,
                   %s AS matched_skill FROM students s JOIN student_skills k USING(student_id)
                   JOIN placement_records p USING(student_id) WHERE k.%s=1 LIMIT %s""" % (
                       ("?" if not self.mysql else "%s"),column,"?" if not self.mysql else "%s")
            params=(skill_name,max(1,min(int(limit),200)))
        else:
            field_map={"Students":"s.student_id","Branches":"s.branch","Companies":"p.company_type","Job roles":"p.job_role"}
            cols=([field_map[category]] if category in field_map else
                  ["s.student_id","s.branch","p.company_type","p.job_role"])
            clause=" OR ".join(f"LOWER({c}) LIKE {('%s' if self.mysql else '?')}" for c in cols)
            sql=("SELECT s.student_id,s.branch,s.college_tier,p.placed,p.company_type,p.job_role "
                 "FROM students s JOIN placement_records p USING(student_id) WHERE "+clause+
                 " LIMIT "+("%s" if self.mysql else "?"))
            pattern="%"+q+"%"; params=tuple([pattern]*len(cols)+[max(1,min(int(limit),200))])
        with self.cursor() as cur:
            cur.execute(sql,params); result=cur.fetchall()
        return [dict(row) for row in result]

    def read_only_query(self, query: str, limit=200, parameters=None, ai_safe=False):
        """Allow only a single SELECT over approved tables, bounded to 500 rows."""
        import re
        q = query.strip().rstrip(";")
        if len(q)>10000:raise ValueError("SQL queries are limited to 10,000 characters.")
        if parameters is not None and not isinstance(parameters,(list,tuple)):
            raise ValueError("SQL parameters must be a list or tuple.")
        if parameters is not None and (len(parameters)>25 or any(not isinstance(x,(str,int,float,type(None))) for x in parameters)
                                       or any(isinstance(x,str) and len(x)>4000 for x in parameters)):
            raise ValueError("Use at most 25 scalar SQL parameters, with text values no longer than 4,000 characters.")
        compact = re.sub(r"\s+", " ", q).strip()
        upper = compact.upper()
        if not re.match(r"^SELECT\b", upper) or any(token in upper for token in (";", "--", "/*", "*/", "INSERT ", "UPDATE ", "DELETE ", "DROP ", "ALTER ", "CREATE ", "UNION ", "INTO ", "SLEEP(", "BENCHMARK(", "LOAD_FILE(", "SQLITE_MASTER", "SQLITE_SCHEMA", "SQLITE_TEMP_MASTER", "INFORMATION_SCHEMA")):
            raise ValueError("Only a single read-only SELECT query is allowed.")
        if re.search(r"\bSELECT\s+(?:[A-Za-z_][A-Za-z_0-9]*\.)?\*", upper) or "STUDENT_NAME" in upper:
            raise ValueError("Wildcard projections and student names are not available to AI SQL tools.")
        allowed = {"STUDENTS", "ASSESSMENTS", "STUDENT_SKILLS", "PLACEMENT_RECORDS"}
        from_clauses = re.findall(r"\b(?:FROM|JOIN)\s+(.+?)(?=\b(?:WHERE|GROUP|HAVING|ORDER|LIMIT|JOIN|ON|USING)\b|$)", upper)
        names = set()
        for clause in from_clauses:
            for part in clause.split(","):
                tokens = part.strip().split()
                if tokens:
                    names.add(tokens[0].strip("`\"[]"))
        if not names or not names <= allowed:
            raise ValueError("Query refers to a table outside the approved analytics schema.")
        bounded = f"SELECT * FROM ({q}) AS safe_query LIMIT {max(1, min(int(limit), 500))}"
        readonly_connection = self.connection
        should_close = False
        if self.mysql and ai_safe:
            ai_user=os.getenv("AI_DB_USER", ""); ai_password=os.getenv("AI_DB_PASSWORD", "")
            if not ai_user or not ai_password:
                raise RuntimeError("Configure AI_DB_USER and AI_DB_PASSWORD as a SELECT-only MySQL account before using the SQL agent tool.")
            import pymysql
            readonly_connection=pymysql.connect(host=os.getenv("DB_HOST"),port=int(os.getenv("DB_PORT","3306")),
                user=ai_user,password=ai_password,database=os.getenv("DB_NAME","campus_placement"),
                charset="utf8mb4",cursorclass=pymysql.cursors.DictCursor,connect_timeout=5,
                read_timeout=10,write_timeout=10,autocommit=True)
            should_close=True
        else:
            readonly_connection=sqlite3.connect(f"file:{SQLITE_PATH.resolve().as_posix()}?mode=ro",uri=True,timeout=5)
            readonly_connection.row_factory=sqlite3.Row; should_close=True
        cur=None
        try:
            cur=readonly_connection.cursor()
            if self.mysql:
                cur.execute("SET SESSION max_execution_time = 5000")
            else:
                import time
                started=time.monotonic()
                readonly_connection.set_progress_handler(lambda: 1 if time.monotonic()-started>3 else 0,10000)
            safe_params=tuple(parameters or ())
            if self.mysql:
                bounded=bounded.replace("?", "%s")
            cur.execute(bounded,safe_params); result=cur.fetchall()
        finally:
            if cur is not None:cur.close()
            if should_close: readonly_connection.close()
        return [dict(r) for r in result]

    def save_agent_execution(self, entry: dict) -> str:
        execution_id=entry.get("execution_id") or str(uuid4())
        values=(execution_id,entry.get("time",""),entry.get("request",""),
                json.dumps(entry.get("tools",[])),entry.get("status","error"),
                json.dumps(entry.get("steps",[]),ensure_ascii=False,default=str),
                entry.get("final_response",""),entry.get("error"))
        q="%s" if self.mysql else "?"
        with self.cursor() as cur:
            cur.execute(f"INSERT INTO agent_executions (execution_id,created_at,request,selected_tools,status,trace,final_response,error) VALUES ({','.join([q]*8)})",values)
        self.connection.commit()
        return execution_id

    def agent_executions(self, limit=200, status=None):
        q="%s" if self.mysql else "?"
        sql="SELECT execution_id,created_at,request,selected_tools,status,trace,final_response,error FROM agent_executions"
        params=[]
        if status and status!="All": sql+=f" WHERE status={q}"; params.append(status)
        order_by = "created_at DESC" if self.mysql else "created_at DESC, rowid DESC"
        sql+=f" ORDER BY {order_by} LIMIT "+str(max(1,min(int(limit),1000)))
        with self.cursor() as cur: cur.execute(sql,params); rows=cur.fetchall()
        result=[]
        for row in rows:
            item=dict(row)
            for key in ("selected_tools","trace"):
                try:item[key]=json.loads(item[key] or "[]")
                except (ValueError,TypeError):item[key]=[]
            result.append(item)
        return result

    def save_dashboard(self, name, definition, dashboard_id=None):
        name=str(name).strip()[:120]
        if not name: raise ValueError("Dashboard name is required.")
        from datetime import datetime,timezone
        q="%s" if self.mysql else "?"
        definitions=self.dashboard_definitions()
        existing=next((x for x in definitions if x["name"].casefold()==name.casefold()),None)
        if dashboard_id and existing and existing["dashboard_id"]!=dashboard_id:
            raise ValueError("A dashboard with that name already exists.")
        identifier=dashboard_id or (existing["dashboard_id"] if existing else str(uuid4()))
        values=(identifier,name,json.dumps(definition,ensure_ascii=False),datetime.now(timezone.utc).isoformat())
        if dashboard_id or existing:
            sql=f"UPDATE dashboard_definitions SET name={q},definition={q},updated_at={q} WHERE dashboard_id={q}"
            values=(values[1],values[2],values[3],identifier)
        else:
            sql=f"INSERT INTO dashboard_definitions (dashboard_id,name,definition,updated_at) VALUES ({','.join([q]*4)})"
        with self.cursor() as cur:cur.execute(sql,values)
        self.connection.commit();return identifier

    def dashboard_definitions(self):
        with self.cursor() as cur:cur.execute("SELECT dashboard_id,name,definition,updated_at FROM dashboard_definitions ORDER BY name");rows=cur.fetchall()
        result=[]
        for row in rows:
            item=dict(row)
            try:item["definition"]=json.loads(item["definition"])
            except (ValueError,TypeError):item["definition"]={}
            result.append(item)
        return result

    def delete_dashboard(self, dashboard_id):
        q="%s" if self.mysql else "?"
        with self.cursor() as cur:cur.execute(f"DELETE FROM dashboard_definitions WHERE dashboard_id={q}",(dashboard_id,))
        self.connection.commit();return cur.rowcount>0

    def save_sql_history(self, query, parameters, row_count, status="success", error=None):
        from datetime import datetime,timezone
        q="%s" if self.mysql else "?"; identifier=str(uuid4())
        values=(identifier,datetime.now(timezone.utc).isoformat(),query,json.dumps(parameters or []),row_count,status,error)
        with self.cursor() as cur:cur.execute(f"INSERT INTO sql_query_history VALUES ({','.join([q]*7)})",values)
        self.connection.commit();return identifier

    def sql_history(self, limit=100):
        order_by = "created_at DESC" if self.mysql else "created_at DESC, rowid DESC"
        with self.cursor() as cur:cur.execute(f"SELECT query_id,created_at,query_text,parameters,row_count,status,error FROM sql_query_history ORDER BY {order_by} LIMIT "+str(max(1,min(int(limit),500))));rows=cur.fetchall()
        result=[]
        for row in rows:
            item=dict(row)
            try:item["parameters"]=json.loads(item["parameters"] or "[]")
            except (ValueError,TypeError):item["parameters"]=[]
            result.append(item)
        return result

    def record_audit_event(self, action, status="success", details=None, actor="local"):
        from datetime import datetime,timezone
        q="%s" if self.mysql else "?"
        values=(str(uuid4()),datetime.now(timezone.utc).isoformat(),str(actor)[:80],str(action)[:100],str(status)[:30],json.dumps(details or {},ensure_ascii=False,default=str))
        with self.cursor() as cur:cur.execute(f"INSERT INTO audit_events VALUES ({','.join([q]*6)})",values)
        self.connection.commit()

    def recent_audit_events(self,limit=100):
        order_by = "created_at DESC" if self.mysql else "created_at DESC, rowid DESC"
        with self.cursor() as cur:cur.execute(f"SELECT event_id,created_at,actor,action,status,details FROM audit_events ORDER BY {order_by} LIMIT "+str(max(1,min(int(limit),500))));rows=cur.fetchall()
        result=[]
        for row in rows:
            item=dict(row)
            try:item["details"]=json.loads(item["details"] or "{}")
            except (ValueError,TypeError):item["details"]={}
            result.append(item)
        return result


def get_database() -> Database:
    db = Database().connect()
    db.setup()
    return db
