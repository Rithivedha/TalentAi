from pydantic import BaseModel, Field
from typing import List, Dict, Any
from backend.app.utils.llm_router import call_llm
from backend.app.agents.job_agent import JobProfile

class InterviewQuestion(BaseModel):
    question: str = Field(..., description="The interview question")
    difficulty: str = Field(..., description="Difficulty level (easy, medium, hard)")
    category: str = Field(..., description="Category (technical, scenario, coding, behavioral)")
    sample_answer: str = Field(..., description="An outline of what a high-quality answer looks like")

class InterviewGuide(BaseModel):
    candidate_id: str = Field(..., description="ID of the candidate")
    role: str = Field(..., description="Role title")
    questions: List[InterviewQuestion] = Field(..., description="List of generated questions")

async def generate_interview_questions(cand: Dict[str, Any], job: JobProfile, missing_skills: List[str]) -> InterviewGuide:
    """
    Generates tailored interview questions depending on the candidate's profile, the JD,
    and identified skill gaps (missing skills).
    """
    profile = cand.get("profile", {})
    skills = cand.get("skills", [])
    
    cand_summary = (
        f"Candidate ID: {cand.get('candidate_id')}\n"
        f"Current Title: {profile.get('current_title')} at {profile.get('current_company')}\n"
        f"Stated Skills: {', '.join([s.get('name') for s in skills])}\n"
        f"Identified Missing Skills: {', '.join(missing_skills) if missing_skills else 'None'}\n"
    )
    
    system_prompt = (
        "You are an Expert Technical Interview Designer. Generate exactly 5-8 highly relevant "
        "interview questions customized to test this candidate's specific gaps relative to the job requirements. "
        "Include technical, coding, scenario, and behavioral questions across Easy, Medium, and Hard. "
        "Provide a model outline/answer guideline for the interviewer. "
        "Respond ONLY with a valid JSON object matching the requested schema."
    )
    
    user_prompt = (
        f"Job Role: {job.role}\n"
        f"Job Core Stack: {', '.join(job.technology_stack)}\n"
        f"Candidate details:\n{cand_summary}\n"
        f"Please generate the interview guide."
    )
    
    parsed_data = await call_llm(system_prompt, user_prompt, expected_schema=InterviewGuide)
    return InterviewGuide(**parsed_data)
