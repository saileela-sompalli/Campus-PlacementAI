CREATE DATABASE IF NOT EXISTS campus_placement CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE campus_placement;

CREATE TABLE IF NOT EXISTS students (
  student_id VARCHAR(64) PRIMARY KEY,
  student_name VARCHAR(255) NOT NULL,
  branch VARCHAR(80), college_tier VARCHAR(20), cgpa DOUBLE
);
CREATE TABLE IF NOT EXISTS assessments (
  student_id VARCHAR(64) PRIMARY KEY,
  coding_score DOUBLE, communication_score DOUBLE, aptitude_score DOUBLE,
  internships INT, projects INT, backlogs INT, resume_score DOUBLE, skill_score DOUBLE,
  CONSTRAINT fk_assessment_student FOREIGN KEY(student_id) REFERENCES students(student_id)
);
CREATE TABLE IF NOT EXISTS student_skills (
  student_id VARCHAR(64) PRIMARY KEY,
  python_skill TINYINT, dsa_skill TINYINT, ml_skill TINYINT, web_dev_skill TINYINT,
  CONSTRAINT fk_skills_student FOREIGN KEY(student_id) REFERENCES students(student_id)
);
CREATE TABLE IF NOT EXISTS placement_records (
  student_id VARCHAR(64) PRIMARY KEY, placed TINYINT NOT NULL,
  company_type VARCHAR(80), job_role VARCHAR(120), salary_lpa DOUBLE,
  CONSTRAINT fk_placement_student FOREIGN KEY(student_id) REFERENCES students(student_id)
);
CREATE INDEX idx_students_branch ON students(branch);
CREATE INDEX idx_placement_outcome ON placement_records(placed);

-- Local application operations and persistent user-defined analytics.
CREATE TABLE IF NOT EXISTS agent_executions (
  execution_id VARCHAR(36) PRIMARY KEY,
  created_at VARCHAR(40) NOT NULL,
  request TEXT NOT NULL,
  selected_tools TEXT,
  status VARCHAR(30) NOT NULL,
  trace TEXT,
  final_response TEXT,
  error TEXT
);
CREATE TABLE IF NOT EXISTS dashboard_definitions (
  dashboard_id VARCHAR(36) PRIMARY KEY,
  name VARCHAR(120) NOT NULL UNIQUE,
  definition TEXT NOT NULL,
  updated_at VARCHAR(40) NOT NULL
);
CREATE TABLE IF NOT EXISTS sql_query_history (
  query_id VARCHAR(36) PRIMARY KEY,
  created_at VARCHAR(40) NOT NULL,
  query_text TEXT NOT NULL,
  parameters TEXT,
  row_count INT,
  status VARCHAR(30) NOT NULL,
  error TEXT
);
CREATE TABLE IF NOT EXISTS audit_events (
  event_id VARCHAR(36) PRIMARY KEY,
  created_at VARCHAR(40) NOT NULL,
  actor VARCHAR(80) NOT NULL,
  action VARCHAR(100) NOT NULL,
  status VARCHAR(30) NOT NULL,
  details TEXT
);
