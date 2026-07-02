from pydantic import BaseModel, Field
from typing import List
from backend.app.utils.llm_router import call_llm

class JobProfile(BaseModel):
    role: str = Field(..., description="The official title of the role (e.g. Senior AI Engineer)")
    skills: List[str] = Field(..., description="Core required technical skills")
    responsibilities: List[str] = Field(..., description="Key job responsibilities")
    soft_skills: List[str] = Field(..., description="Required soft skills or cultural values")
    education: List[str] = Field(..., description="Minimum/preferred education requirements")
    experience: str = Field(..., description="Description of the experience band required (e.g. 5-9 years)")
    preferred_skills: List[str] = Field(..., description="Nice-to-have technical skills")
    technology_stack: List[str] = Field(..., description="Primary developer tools, databases, or frameworks in their stack")

async def parse_job_description(jd_text: str) -> JobProfile:
    """
    Parses a plain-text job description into a structured JobProfile using the LLM Router.
    """
    system_prompt = (
        "You are an Elite AI Recruitment Researcher. Your task is to analyze the provided "
        "Job Description (JD) and extract a highly structured JSON profile. Be precise, "
        "filtering out boilerplate company details and focusing on specific technical competencies. "
        "Respond ONLY with a valid JSON object matching the requested schema. No markdown formatting outside of JSON."
    )
    
    user_prompt = f"Please extract details from this Job Description:\n\n{jd_text}"
    
    # Route through our LLM Router
    parsed_data = await call_llm(system_prompt, user_prompt, expected_schema=JobProfile)
    return JobProfile(**parsed_data)
