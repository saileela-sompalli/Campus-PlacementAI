import random
from src.ml import train_placement, predict_placement, train_salary, estimate_salary

def sample_rows(n=240):
    random.seed(41); rows=[]
    for i in range(n):
        x=random.random(); placed=int(x>.3)
        skill=int(x>.5)
        rows.append({"student_id":f"S{i}","student_name":f"Name{i}","cgpa":5+5*x,"branch":"CSE" if i%2 else "IT",
            "college_tier":str(i%3+1),"python_skill":skill,"dsa_skill":skill,"ml_skill":int(x>.7),"web_dev_skill":int(x>.6),
            "coding_score":100*x,"communication_score":4+6*x,"aptitude_score":40+60*x,"internships":int(x*3),
            "projects":1+int(x*5),"backlogs":int((1-x)*3),"resume_score":20+100*x,"skill_score":skill*2,
            "placed":placed,"company_type":"MNC" if placed else "None","job_role":"Engineer" if placed else "None",
            "salary_lpa":30+70*x if placed else 0})
    return rows

def test_train_and_predict_placement_and_salary(tmp_path):
    rows=sample_rows()
    result=train_placement(rows,tmp_path,cross_validate=False,tune=True)
    assert set(result["models"])=={"Logistic Regression","Decision Tree","Random Forest"}
    prediction=predict_placement(rows[5],tmp_path)
    assert 0<=prediction["probability"]<=1
    assert prediction["model"]==result["chosen_model"]
    assert prediction["top_feature_signals"]
    assert result["hyperparameter_tuning"]["candidates"]==4
    assert result["feature_importance"]
    salary=train_salary(rows,tmp_path,tune=True)
    assert salary["hyperparameter_tuning"]["candidates"]==4
    estimate=estimate_salary(rows[-1],tmp_path)
    assert estimate["model"]==salary["chosen_model"]
    assert estimate["estimate_salary_lpa_field"]>0
    assert "not verified" in estimate["disclaimer"]
