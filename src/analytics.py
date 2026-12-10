"""Database-derived placement metrics, filters and search."""
from __future__ import annotations
from collections import defaultdict

FEATURES = ["cgpa", "coding_score", "communication_score", "aptitude_score", "internships", "projects", "resume_score"]


def filtered_records(records, branch=None, tier=None, placed=None):
    result = records
    if branch and branch != "All": result = [r for r in result if r.get("branch") == branch]
    if tier and tier != "All": result = [r for r in result if str(r.get("college_tier")) == str(tier)]
    if placed not in (None, "All"):
        value = int(placed) if isinstance(placed, str) else placed
        result = [r for r in result if int(r.get("placed", -1)) == value]
    return result


def summarize(records):
    n = len(records)
    count = sum(int(r.get("placed", 0)) == 1 for r in records)
    output = {"total_students": n, "placed_students": count, "unplaced_students": n-count,
              "placement_percentage": (100*count/n if n else 0)}
    for feature in FEATURES:
        values = [float(r[feature]) for r in records if r.get(feature) is not None]
        output[f"average_{feature}"] = sum(values)/len(values) if values else None
    return output


def grouped_placement(records, field):
    groups = defaultdict(list)
    for r in records:
        key = str(r.get(field) or "Unknown")
        groups[key].append(r)
    return [{"group": key, "students": len(rs), "placed": sum(int(r["placed"]) == 1 for r in rs),
             "placement_rate": 100*sum(int(r["placed"]) == 1 for r in rs)/len(rs)}
            for key, rs in sorted(groups.items())]


def skill_summary(records):
    skills = ["python_skill", "dsa_skill", "ml_skill", "web_dev_skill"]
    return [{"skill": s.replace("_skill", "").replace("_", " ").title(),
             "students_with_skill": sum(int(r[s]) for r in records),
             "placement_rate_with_skill": _rate([r for r in records if int(r[s]) == 1]),
             "placement_rate_without_skill": _rate([r for r in records if int(r[s]) == 0])} for s in skills]


def _rate(rs):
    return 100*sum(int(r["placed"]) == 1 for r in rs)/len(rs) if rs else 0


def search(records, query, category="All", limit=100):
    q = query.casefold().strip()
    if not q: return []
    if any(term in q for term in ("placement rate", "placement percentage", "placement statistics", "overall placement")):
        return [{"result_type":"placement_statistics",**summarize(records)}]
    if any(term in q for term in ("dataset", "data quality", "reliable")):
        return [{"result_type":"dataset_information","records":len(records),
                 "columns":list(records[0]) if records else [],
                 "notes":["Dataset provenance is unverified.","salary_lpa units are unverified.",
                          "resume_score scale is unverified."]}]
    skill_columns={"python":"python_skill","python skill":"python_skill","dsa":"dsa_skill",
        "data structures":"dsa_skill","ml":"ml_skill","machine learning":"ml_skill",
        "web":"web_dev_skill","web development":"web_dev_skill"}
    selected={col for label,col in skill_columns.items() if q in label or label in q}
    if category == "Skills" or (category == "All" and selected):
        if not selected: return []
        result=[]
        for row in records:
            for col in selected:
                if int(row.get(col,0)):
                    result.append({"student_id":row.get("student_id"),"branch":row.get("branch"),
                        "college_tier":row.get("college_tier"),"placed":row.get("placed"),
                        "matched_skill":col.replace("_skill","").replace("_"," ").title()})
                    break
            if len(result)>=min(limit,200): break
        return result
    fields = {"Students": ["student_id"], "Branches": ["branch"], "Skills": ["python_skill", "dsa_skill", "ml_skill", "web_dev_skill"],
              "Companies": ["company_type"], "Job roles": ["job_role"], "All": ["student_id", "branch", "company_type", "job_role", "python_skill", "dsa_skill", "ml_skill", "web_dev_skill"]}
    cols = fields.get(category, fields["All"])
    matches = []
    for r in records:
        if any(q in str(r.get(c, "")).casefold() for c in cols):
            matches.append({k: r.get(k) for k in ("student_id", "branch", "college_tier", "placed", "company_type", "job_role")})
            if len(matches) >= min(limit, 200): break
    return matches


def skill_gaps(records, student):
    placed = [r for r in records if int(r["placed"]) == 1]
    unplaced = [r for r in records if int(r["placed"]) == 0]
    skill_cols = ["python_skill", "dsa_skill", "ml_skill", "web_dev_skill"]
    gaps = []
    for c in skill_cols:
        overall = sum(int(r[c]) for r in placed)/len(placed) if placed else 0
        applicant = int(float(student.get(c, 0)))
        if not applicant:
            gaps.append({"skill": c.replace("_skill", "").replace("_", " ").title(),
                         "share_among_placed": overall, "share_among_unplaced": sum(int(r[c]) for r in unplaced)/len(unplaced) if unplaced else 0,
                         "student_has_skill": False, "evidence": f"{overall:.1%} of placed records include this skill."})
    return {"gaps": gaps, "based_on_placed_records": len(placed),
            "note": "Associations describe this dataset and do not establish that a skill causes placement."}
