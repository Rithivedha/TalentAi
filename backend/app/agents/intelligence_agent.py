import logging
from typing import Dict, Any, List
from datetime import datetime
from backend.app.agents.job_agent import JobProfile

logger = logging.getLogger("intelligence_agent")

# Skill transferability mapping
TRANSFERABLE_MAP = {
    # AI Group
    "pytorch": "tensorflow", "tensorflow": "pytorch", "jax": "pytorch",
    # Agents Group
    "langchain": "crewai", "crewai": "langchain", "autogen": "langchain", "llamaindex": "langchain",
    # Frontend Group
    "react": "vue", "vue": "react", "angular": "react",
    # Backend Group
    "node": "express", "express": "nestjs", "nestjs": "node",
    # Vector databases Group
    "faiss": "pinecone", "pinecone": "milvus", "milvus": "qdrant", "qdrant": "weaviate"
}

def parse_date(date_str):
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str, "%Y-%m-%d")
    except Exception:
        return None

class CandidateIntelligenceAgent:
    def analyze_candidate(self, cand: Dict[str, Any], job: JobProfile) -> Dict[str, Any]:
        """
        Analyzes a candidate profile against a structured JobProfile.
        Generates 11 sub-scores and a summary.
        """
        profile = cand.get("profile", {})
        history = cand.get("career_history", [])
        skills = cand.get("skills", [])
        signals = cand.get("redrob_signals", {})
        certifications = cand.get("certifications", [])
        
        # 1. Skill Match Score (0-100)
        # Check matching skills
        job_skills = {s.lower() for s in job.skills}
        cand_skills = {s.get("name", "").lower(): s for s in skills}
        
        skills_matched = 0
        for js in job_skills:
            if js in cand_skills:
                skills_matched += 1
                
        skill_match = (skills_matched / len(job_skills) * 100) if job_skills else 50.0
        
        # 2. Experience Match Score (0-100)
        years_exp = profile.get("years_of_experience", 0)
        # Check alignment with job experience requirement
        # Simple extraction of years from job.experience description, e.g. "5-9 years"
        # We can default to the 5-9 years band as specified by default
        if 5.0 <= years_exp <= 9.0:
            exp_match = 100.0
        elif 4.0 <= years_exp < 5.0 or 9.0 < years_exp <= 11.0:
            exp_match = 80.0
        elif 3.0 <= years_exp < 4.0 or 11.0 < years_exp <= 13.0:
            exp_match = 50.0
        else:
            exp_match = 20.0
            
        # 3. Education Match Score (0-100)
        education_list = cand.get("education", [])
        edu_match = 50.0 # baseline
        
        # Check tier and field of study
        has_tier1 = any(edu.get("tier") == "tier_1" for edu in education_list)
        has_tier2 = any(edu.get("tier") == "tier_2" for edu in education_list)
        
        field_match = any(
            any(f in edu.get("field_of_study", "").lower() for f in ["computer", "machine learning", "data", "information", "electrical"])
            for edu in education_list
        )
        
        if has_tier1:
            edu_match = 100.0
        elif has_tier2:
            edu_match = 85.0
        elif len(education_list) > 0:
            edu_match = 70.0
            
        if not field_match:
            edu_match = max(20.0, edu_match - 30.0) # penalty for unrelated fields
            
        # 4. Project Relevance (0-100)
        # Analyze project complexity and details from career descriptions
        project_score = 50.0 # baseline
        keywords = {s.lower() for s in job.skills} | {"recommend", "search", "indexing", "retrieval", "vector"}
        
        match_count = 0
        desc_combined = " ".join([job_hist.get("description", "").lower() for job_hist in history]) + " " + profile.get("summary", "").lower()
        
        for kw in keywords:
            if kw in desc_combined:
                match_count += 1
                
        project_score = min(100.0, 30.0 + (match_count * 8.0))
        
        # 5. Career Growth (0-100)
        # promotion trend, technology evolution, learning velocity
        growth_score = 50.0 # baseline
        
        # promotion: titles changing from junior/developer to senior/lead/founding
        titles = [job_hist.get("title", "").lower() for job_hist in history]
        has_promotion = False
        for i in range(len(titles) - 1):
            curr_title = titles[i]
            prev_title = titles[i+1]
            if ("senior" in curr_title or "lead" in curr_title or "architect" in curr_title) and not any(lead in prev_title for lead in ["senior", "lead", "architect"]):
                has_promotion = True
                break
                
        # learning velocity: number of skills accumulated relative to years of experience
        skill_density = len(skills) / max(1.0, years_exp)
        growth_score += (skill_density * 4.0)
        if has_promotion:
            growth_score += 20.0
            
        # cap
        growth_score = min(100.0, max(10.0, growth_score))
        
        # 6. Skill Freshness Score (0-100)
        # Freshness is based on skills used in current job or recently
        fresh_score = 60.0 # baseline
        current_job_skills = []
        for job_hist in history:
            if job_hist.get("is_current"):
                desc = job_hist.get("description", "").lower()
                for s in skills:
                    s_name = s.get("name", "").lower()
                    if s_name in desc:
                        current_job_skills.append(s_name)
                        
        if len(skills) > 0:
            fresh_fraction = len(current_job_skills) / len(skills)
            fresh_score = 50.0 + (fresh_fraction * 50.0)
            
        # 7. Skill Transferability (0-100)
        # Credit for related skills
        transfer_score = 50.0 # baseline
        transfer_matches = 0
        for js in job_skills:
            if js not in cand_skills:
                # check transfer map
                alt = TRANSFERABLE_MAP.get(js)
                if alt and alt in cand_skills:
                    transfer_matches += 1
                    
        transfer_score = min(100.0, 50.0 + (transfer_matches * 20.0))
        
        # 8. Certification Score (0-100)
        cert_score = 0.0
        if len(certifications) > 0:
            cert_score = min(100.0, 40.0 + len(certifications) * 20.0)
            
        # 9. Platform Activity Score (0-100)
        # based on login dates, profile completeness, connection counts
        completeness = signals.get("profile_completeness_score", 50.0)
        last_act = parse_date(signals.get("last_active_date"))
        activity_bonus = 0.0
        if last_act:
            days_since_active = (datetime(2026, 6, 28) - last_act).days
            if days_since_active <= 30:
                activity_bonus = 40.0
            elif days_since_active <= 90:
                activity_bonus = 25.0
            elif days_since_active <= 180:
                activity_bonus = 10.0
                
        activity_score = min(100.0, (completeness * 0.6) + activity_bonus)
        
        # 10. Leadership Score (0-100)
        # based on title like "senior", "lead", "founding", connection count
        leadership_score = 30.0
        curr_title = profile.get("current_title", "").lower()
        if any(term in curr_title for term in ["senior", "lead", "architect", "manager", "head"]):
            leadership_score += 40.0
            
        connections = signals.get("connection_count", 0)
        if connections > 500:
            leadership_score += 20.0
        elif connections > 200:
            leadership_score += 10.0
            
        leadership_score = min(100.0, leadership_score)
        
        # 11. Innovation Score (0-100)
        # based on github activity score, projects description complexity
        github_score = signals.get("github_activity_score", -1)
        innovation_score = 50.0 # baseline
        if github_score > 0:
            innovation_score = (innovation_score * 0.4) + (github_score * 0.6)
            
        # search for patent / research / paper / publish keywords
        if any(kw in desc_combined for kw in ["patent", "research", "paper", "publish", "novel", "optimize"]):
            innovation_score += 15.0
            
        innovation_score = min(100.0, innovation_score)
        
        # Generate summary payload
        return {
            "skill_match": round(skill_match, 1),
            "experience_match": round(exp_match, 1),
            "education_match": round(edu_match, 1),
            "project_relevance": round(project_score, 1),
            "career_growth": round(growth_score, 1),
            "skill_freshness": round(fresh_score, 1),
            "skill_transferability": round(transfer_score, 1),
            "certification_score": round(cert_score, 1),
            "platform_activity_score": round(activity_score, 1),
            "leadership_score": round(leadership_score, 1),
            "innovation_score": round(innovation_score, 1)
        }
