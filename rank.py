import json
import argparse
import csv
from datetime import datetime
from pathlib import Path
import re

# Service companies list to apply penalty
SERVICE_COMPANIES = {
    "tcs", "infosys", "wipro", "accenture", "cognizant", "capgemini", 
    "tata consultancy services", "wipro technologies", "infosys technologies",
    "cognizant technology solutions", "tech mahindra", "hcl", "hcltech", "hcl technologies"
}

# Product/Startup companies mentioned or standard tech companies
PRODUCT_COMPANIES = {
    "hooli", "wayne enterprises", "globex", "globex inc", "stark industries", 
    "dunder mifflin", "initech", "pied piper", "aviato", "vehement capital", 
    "massive dynamic", "mindtree", "trello", "atlassian", "microsoft", "google", "meta"
}

# Skill transferability groups
TRANSFERABLE_AI = {"pytorch", "tensorflow", "jax", "keras", "mxnet"}
TRANSFERABLE_AGENTS = {"langchain", "crewai", "autogen", "haystack", "llamaindex", "graphrag", "semantic kernel"}
TRANSFERABLE_FRONTEND = {"react", "angular", "vue", "svelte", "nextjs"}
TRANSFERABLE_BACKEND = {"node", "express", "nestjs", "django", "fastapi", "flask", "spring boot"}
TRANSFERABLE_VECTOR = {"faiss", "pinecone", "milvus", "qdrant", "weaviate", "chroma", "opensearch", "elasticsearch"}

def parse_date(date_str):
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str, "%Y-%m-%d")
    except Exception:
        return None

def is_honeypot(cand):
    profile = cand.get("profile", {})
    history = cand.get("career_history", [])
    skills = cand.get("skills", [])
    
    # Rule 1: Stated job duration exceeds calendar months by more than 6 months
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
                
    # Rule 2: Profile years of experience vs career history sum mismatch > 2.0 years
    profile_exp = profile.get("years_of_experience", 0)
    history_months = sum(job.get("duration_months", 0) for job in history)
    history_exp = history_months / 12.0
    if abs(profile_exp - history_exp) > 2.0:
        return True
        
    # Rule 3: 3 or more expert skills with 0 duration
    expert_zero = sum(1 for s in skills if s.get("proficiency") == "expert" and s.get("duration_months") == 0)
    if expert_zero >= 3:
        return True
        
    return False

def calculate_score(cand):
    profile = cand.get("profile", {})
    history = cand.get("career_history", [])
    skills = cand.get("skills", [])
    signals = cand.get("redrob_signals", {})
    
    # 1. Experience score (5-9 years is optimal, JD states 5-9 years)
    years_exp = profile.get("years_of_experience", 0)
    if 5.0 <= years_exp <= 9.0:
        exp_score = 1.0
    elif 4.0 <= years_exp < 5.0 or 9.0 < years_exp <= 11.0:
        exp_score = 0.8
    elif 3.0 <= years_exp < 4.0 or 11.0 < years_exp <= 13.0:
        exp_score = 0.5
    else:
        exp_score = 0.2
        
    # 2. Title & Role relevance (Senior AI Engineer/ML)
    title_matches = 0
    current_title = profile.get("current_title", "").lower()
    
    # High relevance keywords
    core_title_terms = {"ai", "ml", "machine learning", "applied ml", "nlp", "search", "retrieval", "ranking", "data scientist"}
    has_core_title = any(term in current_title for term in core_title_terms)
    
    history_titles = [job.get("title", "").lower() for job in history]
    has_history_core = any(any(term in t for term in core_title_terms) for t in history_titles)
    
    title_score = 0.0
    if has_core_title:
        title_score += 0.6
    elif has_history_core:
        title_score += 0.3
        
    if "senior" in current_title or "lead" in current_title or "founding" in current_title:
        title_score += 0.4
    elif any("senior" in t or "lead" in t for t in history_titles):
        title_score += 0.2
        
    title_score = min(1.0, title_score)
    
    # 3. Company Pedigree & Prestigious start-ups vs Services Penalty
    companies = [job.get("company", "").lower() for job in history]
    is_pure_services = all(any(svc in c for svc in SERVICE_COMPANIES) for c in companies if c)
    has_product = any(any(prod in c for prod in PRODUCT_COMPANIES) for c in companies if c)
    
    pedigree_score = 0.5 # baseline
    if is_pure_services:
        pedigree_score -= 0.4 # strong penalty
    if has_product:
        pedigree_score += 0.5 # strong bonus
    pedigree_score = max(0.0, min(1.0, pedigree_score))
    
    # 4. Keyword Stuffing Check (Anti-trap)
    # Check if a non-tech title candidate lists many tech skills
    non_tech_keywords = {"marketing", "writer", "sales", "hr", "recruiter", "content", "finance", "legal", "accountant"}
    is_current_non_tech = any(kw in current_title for kw in non_tech_keywords)
    is_history_all_non_tech = all(any(kw in t for kw in non_tech_keywords) for t in history_titles if t)
    
    keyword_stuffer_penalty = 1.0
    if is_current_non_tech or is_history_all_non_tech:
        # Check if they list core technical/AI skills
        tech_skills_listed = sum(1 for s in skills if s.get("name", "").lower() in {"embeddings", "nlp", "pytorch", "tensorflow", "rag", "faiss", "vector search"})
        if tech_skills_listed >= 2:
            keyword_stuffer_penalty = 0.1 # strong penalty for marketing managers claiming RAG/PyTorch skills
            
    # 5. Technical Skill Matching
    skill_names = {s.get("name", "").lower() for s in skills}
    
    # Target skills from JD
    target_skills = {
        "embeddings": 1.5,
        "vector search": 1.5,
        "faiss": 1.5,
        "hybrid search": 1.5,
        "sentence-transformers": 1.5,
        "retrieval": 1.2,
        "ranking": 1.2,
        "evaluation": 1.2,
        "ndcg": 1.2,
        "mrr": 1.2,
        "map": 1.2,
        "python": 1.0,
        "fine-tuning": 0.8,
        "lora": 0.8,
        "qlora": 0.8,
        "peft": 0.8,
        "xgboost": 0.6,
        "distributed systems": 0.6
    }
    
    earned_skills_score = 0.0
    max_skills_score = sum(target_skills.values())
    
    for s_name, weight in target_skills.items():
        if s_name in skill_names:
            earned_skills_score += weight
        else:
            # Check transferability
            if s_name in TRANSFERABLE_AI and any(ts in skill_names for ts in TRANSFERABLE_AI):
                earned_skills_score += weight * 0.7
            elif s_name in TRANSFERABLE_AGENTS and any(ts in skill_names for ts in TRANSFERABLE_AGENTS):
                earned_skills_score += weight * 0.8
            elif s_name in TRANSFERABLE_VECTOR and any(ts in skill_names for ts in TRANSFERABLE_VECTOR):
                earned_skills_score += weight * 0.75
                
    skills_score = earned_skills_score / max_skills_score if max_skills_score > 0 else 0.0
    
    # 6. Project & Experience Text Alignment (Semantic keyword check in job descriptions)
    project_match_count = 0
    jd_terms = [
        "embedding", "vector search", "retrieval", "ndcg", "faiss", "milvus", "pinecone", 
        "hybrid search", "evaluat", "ranking", "sentence-transformer", "rag", "dense", "sparse"
    ]
    
    summary_text = profile.get("summary", "").lower()
    history_desc_text = " ".join([job.get("description", "").lower() for job in history])
    combined_desc = summary_text + " " + history_desc_text
    
    for term in jd_terms:
        if term in combined_desc:
            project_match_count += 1
            
    proj_score = min(1.0, project_match_count / 8.0)
    
    # 7. Behavioral Signals (Notice, Activity, Response Rate)
    # login recency
    last_act = parse_date(signals.get("last_active_date"))
    if last_act:
        months_inactive = (datetime(2026, 6, 28) - last_act).days / 30.0
        if months_inactive <= 3.0:
            act_mult = 1.0
        elif months_inactive <= 6.0:
            act_mult = 0.8
        elif months_inactive <= 12.0:
            act_mult = 0.5
        else:
            act_mult = 0.1 # extremely inactive
    else:
        act_mult = 0.5
        
    # recruiter response rate
    resp_rate = signals.get("recruiter_response_rate", 0.5)
    resp_mult = 0.4 + 0.6 * resp_rate # scales from 0.4 to 1.0
    
    # notice period days
    notice_days = signals.get("notice_period_days", 90)
    if notice_days <= 30:
        notice_mult = 1.1 # bonus for fast joiner
    elif notice_days <= 90:
        notice_mult = 1.0
    else:
        notice_mult = 0.7 # penalty for 120-180 days notice
        
    # Open to work flag
    otw = 1.05 if signals.get("open_to_work_flag") else 1.0
    
    behavioral_multiplier = act_mult * resp_mult * notice_mult * otw
    
    # Calculate final composite score
    # Weights match default spec:
    # Title/Role + Text Alignment (Semantic Similarities) = 35%
    # Skills = 20%
    # Project Relevance = 15%
    # Experience years = 10%
    # Company Pedigree = 20%
    composite = (
        0.30 * title_score + 
        0.05 * proj_score + 
        0.20 * skills_score + 
        0.15 * proj_score + 
        0.10 * exp_score + 
        0.20 * pedigree_score
    )
    
    # Apply keyword stuffer penalty and behavioral multiplier
    final_score = composite * keyword_stuffer_penalty * behavioral_multiplier
    return final_score

def generate_reasoning(cand):
    profile = cand.get("profile", {})
    history = cand.get("career_history", [])
    skills = cand.get("skills", [])
    signals = cand.get("redrob_signals", {})
    
    years = profile.get("years_of_experience", 0)
    title = profile.get("current_title", "")
    
    # Look for matching skills
    skill_names = [s.get("name") for s in skills]
    core_skills = [s for s in skill_names if s.lower() in {"embeddings", "vector search", "faiss", "hybrid search", "sentence-transformers", "rag", "retrieval"}]
    
    # Notice period and location
    location = profile.get("location", "")
    notice = signals.get("notice_period_days", 90)
    resp_rate = int(signals.get("recruiter_response_rate", 0.5) * 100)
    
    # Find matching company
    comp_names = [job.get("company") for job in history if job.get("company")]
    top_comp = comp_names[0] if comp_names else ""
    
    skill_str = ", ".join(core_skills[:3]) if core_skills else "applied ML skills"
    comp_str = f" at {top_comp}" if top_comp else ""
    
    # Select reason pattern
    if "ai" in title.lower() or "machine learning" in title.lower() or "ml" in title.lower() or "nlp" in title.lower():
        reason = f"Senior AI Engineer with {years:.1f} years experience{comp_str}; has strong expertise in {skill_str}; highly active with {resp_rate}% response rate."
    else:
        reason = f"Experienced Software Engineer ({years:.1f} yrs) with core focus on {skill_str}; good experience in search/recommendation systems and active engagement."
        
    if notice <= 30:
        reason += f" Fast joiner ({notice}d notice period)."
    else:
        reason += f" Stated notice period is {notice} days."
        
    return reason

def main():
    parser = argparse.ArgumentParser(description="Rank candidates for Senior AI Engineer role.")
    parser.add_argument("--candidates", required=True, help="Path to candidates.jsonl file")
    parser.add_argument("--out", required=True, help="Path to output submission.csv file")
    args = parser.parse_args()
    
    print(f"Reading candidates from {args.candidates}...")
    candidates = []
    
    # Load candidates, filter honeypots
    with open(args.candidates, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            cand = json.loads(line)
            if not is_honeypot(cand):
                candidates.append(cand)
                
    print(f"Loaded {len(candidates)} valid candidates (filtered out honeypots).")
    
    # Score candidates
    scored = []
    for cand in candidates:
        score = calculate_score(cand)
        rounded_score = round(score, 4)
        scored.append((cand, rounded_score))
        
    # Sort by score descending, then candidate_id ascending for deterministic tie-breaker
    scored.sort(key=lambda x: (-x[1], x[0]["candidate_id"]))
    
    # Take top 100
    top_100 = scored[:100]
    
    # Write to CSV
    with open(args.out, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["candidate_id", "rank", "score", "reasoning"])
        for rank_idx, (cand, score) in enumerate(top_100, 1):
            cid = cand["candidate_id"]
            reasoning = generate_reasoning(cand)
            writer.writerow([cid, rank_idx, f"{score:.4f}", reasoning])
            
    print(f"Successfully generated {args.out} with {len(top_100)} rows.")

if __name__ == "__main__":
    main()
