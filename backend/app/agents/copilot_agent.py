from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from backend.app.utils.llm_router import call_llm
from backend.app.agents.job_agent import JobProfile

class CopilotResponse(BaseModel):
    message: str = Field(..., description="The main text response from the copilot")
    action_type: str = Field(..., description="Action category: 'chat', 'filter', 'compare', 'explain_rank'")
    highlighted_candidate_ids: List[str] = Field(default=[], description="List of candidate IDs relevant to this response")

async def chat_with_copilot(
    query: str, 
    candidates: List[Dict[str, Any]], 
    job: JobProfile
) -> CopilotResponse:
    """
    Handles natural language queries from recruiters about the candidate pool or rankings.
    """
    # Create a small summary of top candidates for context
    cand_ctx = []
    for cand in candidates[:10]:
        cand_ctx.append({
            "id": cand["candidate_id"],
            "name": cand["profile"]["anonymized_name"],
            "title": cand["profile"]["current_title"],
            "company": cand["profile"]["current_company"],
            "experience": cand["profile"]["years_of_experience"],
            "skills": [s["name"] for s in cand["skills"][:5]],
            "score": cand["overall_score"],
            "rank": cand["rank"]
        })
        
    system_prompt = (
        "You are TalentMind AI Copilot, a senior talent acquisition strategist. "
        "Your role is to help recruiters search, evaluate, and compare candidates from the pool. "
        "You have access to candidate data summaries. For queries asking for filter, list, comparison, "
        "or rank explanation, identify the relevant candidate IDs and return them in highlighted_candidate_ids. "
        "Keep your message response professional, direct, and recruiter-focused. "
        "Respond ONLY with a valid JSON object matching the requested schema."
    )
    
    user_prompt = (
        f"Job Requirement:\n"
        f"- Role: {job.role}\n"
        f"- Core Skills: {', '.join(job.skills)}\n\n"
        f"Top Candidates Context:\n{json.dumps(cand_ctx, indent=2)}\n\n"
        f"Recruiter Query: '{query}'\n"
        f"Please provide your response."
    )
    
    parsed_data = await call_llm(system_prompt, user_prompt, expected_schema=CopilotResponse)
    return CopilotResponse(**parsed_data)

import json
