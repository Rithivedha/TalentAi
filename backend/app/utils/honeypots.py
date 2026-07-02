from datetime import datetime

def parse_date(date_str):
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str, "%Y-%m-%d")
    except Exception:
        return None

def is_honeypot(cand: dict) -> bool:
    """
    Returns True if the candidate profile has logical inconsistencies (honeypot trap),
    False otherwise.
    
    Checks:
    1. Job duration > calendar duration + 6 months.
    2. Experience mismatch (profile years vs career history sum) > 2.0 years.
    3. 3 or more expert skills with 0 duration.
    """
    profile = cand.get("profile", {})
    history = cand.get("career_history", [])
    skills = cand.get("skills", [])
    
    # Check 1: Job duration anomaly
    for job in history:
        start = parse_date(job.get("start_date"))
        end = parse_date(job.get("end_date"))
        if not end and job.get("is_current"):
            end = datetime(2026, 6, 28)
        if start and end:
            elapsed_months = (end.year - start.year) * 12 + (end.month - start.month) + 1
            stated_duration = job.get("duration_months", 0)
            if stated_duration > elapsed_months + 6:
                return True
                
    # Check 2: Experience mismatch
    profile_exp = profile.get("years_of_experience", 0)
    history_months = sum(job.get("duration_months", 0) for job in history)
    history_exp = history_months / 12.0
    if abs(profile_exp - history_exp) > 2.0:
        return True
        
    # Check 3: Skill duration anomaly
    expert_zero = sum(1 for s in skills if s.get("proficiency") == "expert" and s.get("duration_months") == 0)
    if expert_zero >= 3:
        return True
        
    return False
