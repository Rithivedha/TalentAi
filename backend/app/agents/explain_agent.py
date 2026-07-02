from pydantic import BaseModel, Field
from typing import List, Dict, Any
from backend.app.utils.llm_router import call_llm
from backend.app.agents.job_agent import JobProfile

class ExplanationProfile(BaseModel):
    strengths: List[str] = Field(..., description="Key technical or professional strengths matching the JD")
    weaknesses: List[str] = Field(..., description="Potential concerns, red flags, or gaps")
    missing_skills: List[str] = Field(..., description="Specific requested skills/tools that are missing")
    hiring_recommendation: str = Field(..., description="Recommendation (e.g. Strongly Recommend, Recommend, Pass)")
    confidence_score: float = Field(..., description="Hiring confidence score from 0 to 100")
    reason_behind_score: str = Field(..., description="Detailed justification of the scoring based on credentials and signals")
    why_ranked_here: str = Field(..., description="Why this candidate is placed at this rank")
    why_not_higher: str = Field(..., description="What prevented this candidate from ranking higher (e.g. notice period, missing skill)")
    learning_recommendations: List[str] = Field(..., description="Recommended learning pathway to close gaps")

async def generate_explanation(cand: Dict[str, Any], job: JobProfile, rank: int, total_candidates: int) -> ExplanationProfile:
    """
    Generates a full explainability profile for a candidate using the LLM Router.
    """
    profile = cand.get("profile", {})
    history = cand.get("career_history", [])
    skills = cand.get("skills", [])
    signals = cand.get("redrob_signals", {})
    
    # Construct prompt summarizing candidate
    cand_summary = (
        f"Candidate ID: {cand.get('candidate_id')}\n"
        f"Name: {profile.get('anonymized_name')}\n"
        f"Title: {profile.get('current_title')} at {profile.get('current_company')}\n"
        f"Experience: {profile.get('years_of_experience')} years\n"
        f"Skills: {', '.join([s.get('name') for s in skills])}\n"
        f"Notice Period: {signals.get('notice_period_days')} days\n"
        f"Response Rate: {int(signals.get('recruiter_response_rate', 0.5) * 100)}%\n"
        f"Rank Position: {rank} out of {total_candidates}\n"
    )
    
    system_prompt = (
        "You are a Senior Recruiter and Explainable AI Expert. Your job is to explain "
        "the AI ranking score of a candidate against a job description. Provide specific evidence "
        "and avoid generic praise or hallucinations. Connect your evaluation directly to the candidate's profile "
        "and active behavioral signals (such as response rate and notice period). "
        "Respond ONLY with a valid JSON object matching the requested schema."
    )
    
    user_prompt = (
        f"Job Description requirements:\n"
        f"- Role: {job.role}\n"
        f"- Skills: {', '.join(job.skills)}\n"
        f"- Tech Stack: {', '.join(job.technology_stack)}\n\n"
        f"Candidate profile details:\n{cand_summary}\n"
        f"Please generate the explanation."
    )
    
    parsed_data = await call_llm(system_prompt, user_prompt, expected_schema=ExplanationProfile)
    return ExplanationProfile(**parsed_data)
