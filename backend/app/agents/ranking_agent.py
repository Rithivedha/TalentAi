import logging
from typing import List, Dict, Any, Tuple
from backend.app.agents.job_agent import JobProfile
from backend.app.agents.intelligence_agent import CandidateIntelligenceAgent
from backend.app.utils.honeypots import is_honeypot

logger = logging.getLogger("ranking_agent")

class CandidateRankingAgent:
    def __init__(self):
        self.intelligence_agent = CandidateIntelligenceAgent()

    def rank_candidates(
        self, 
        retrieved_candidates: List[Tuple[Dict[str, Any], float]], 
        job: JobProfile,
        weights: Dict[str, float]
    ) -> List[Dict[str, Any]]:
        """
        Takes retrieved candidates, computes intelligence scores, applies weight configuration,
        runs anti-stuffing penalties, and returns a fully decorated and ranked candidate list.
        """
        ranked_list = []
        
        # Get weight configuration
        w_sim = weights.get("WEIGHT_SEMANTIC_SIMILARITY", 0.35)
        w_skill = weights.get("WEIGHT_SKILL_MATCH", 0.20)
        w_proj = weights.get("WEIGHT_PROJECT_RELEVANCE", 0.15)
        w_exp = weights.get("WEIGHT_EXPERIENCE", 0.10)
        w_growth = weights.get("WEIGHT_CAREER_GROWTH", 0.05)
        w_fresh = weights.get("WEIGHT_SKILL_FRESHNESS", 0.05)
        w_trans = weights.get("WEIGHT_TRANSFERABILITY", 0.05)
        w_edu = weights.get("WEIGHT_EDUCATION", 0.03)
        w_cert = weights.get("WEIGHT_CERTIFICATION", 0.02)
        
        for cand, sim_score in retrieved_candidates:
            # Skip honeypots
            if is_honeypot(cand):
                continue
                
            # Calculate intelligence dimensions
            intel = self.intelligence_agent.analyze_candidate(cand, job)
            
            # Extract scores (scaled 0-1)
            s_skill = intel["skill_match"] / 100.0
            s_exp = intel["experience_match"] / 100.0
            s_edu = intel["education_match"] / 100.0
            s_proj = intel["project_relevance"] / 100.0
            s_growth = intel["career_growth"] / 100.0
            s_fresh = intel["skill_freshness"] / 100.0
            s_trans = intel["skill_transferability"] / 100.0
            s_cert = intel["certification_score"] / 100.0
            
            # Base composite score
            composite = (
                w_sim * sim_score +
                w_skill * s_skill +
                w_proj * s_proj +
                w_exp * s_exp +
                w_growth * s_growth +
                w_fresh * s_fresh +
                w_trans * s_trans +
                w_edu * s_edu +
                w_cert * s_cert
            )
            
            # Anti-Keyword Stuffing Penalty
            skills = cand.get("skills", [])
            current_title = cand.get("profile", {}).get("current_title", "").lower()
            history = cand.get("career_history", [])
            history_titles = [job_hist.get("title", "").lower() for job_hist in history]
            
            non_tech_keywords = {"marketing", "writer", "sales", "hr", "recruiter", "content", "finance", "legal", "accountant"}
            is_current_non_tech = any(kw in current_title for kw in non_tech_keywords)
            is_history_all_non_tech = all(any(kw in t for kw in non_tech_keywords) for t in history_titles if t)
            
            penalty = 1.0
            if is_current_non_tech or is_history_all_non_tech:
                tech_skills_listed = sum(1 for s in skills if s.get("name", "").lower() in {"embeddings", "nlp", "pytorch", "tensorflow", "rag", "faiss", "vector search"})
                if tech_skills_listed >= 2:
                    penalty = 0.1 # strong penalty
                    
            # Services company penalty / Startup bonus
            companies = [job_hist.get("company", "").lower() for job_hist in history]
            service_companies = {"tcs", "infosys", "wipro", "accenture", "cognizant", "capgemini"}
            is_pure_services = all(any(svc in c for svc in service_companies) for c in companies if c)
            
            company_multiplier = 1.0
            if is_pure_services:
                company_multiplier = 0.6
                
            final_weighted_score = composite * penalty * company_multiplier
            
            # Append decorated candidate structure
            ranked_list.append({
                "candidate_id": cand["candidate_id"],
                "profile": cand["profile"],
                "skills": cand["skills"],
                "career_history": cand["career_history"],
                "education": cand["education"],
                "certifications": cand["certifications"],
                "redrob_signals": cand["redrob_signals"],
                "intelligence_scores": intel,
                "overall_score": round(final_weighted_score * 100.0, 1),
                "is_stuffer": penalty < 1.0
            })
            
        # Sort by overall score descending, then candidate_id ascending for tie-breakers
        ranked_list.sort(key=lambda x: (-x["overall_score"], x["candidate_id"]))
        
        # Add rank
        for idx, item in enumerate(ranked_list, 1):
            item["rank"] = idx
            
        return ranked_list
