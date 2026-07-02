import logging
import asyncio
from typing import List, Dict, Any, Optional
from fastapi import FastAPI, HTTPException, Body, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.app.config import settings
from backend.app.agents.job_agent import parse_job_description, JobProfile
from backend.app.agents.retrieval_agent import CandidateRetrievalAgent
from backend.app.agents.ranking_agent import CandidateRankingAgent
from backend.app.agents.explain_agent import generate_explanation, ExplanationProfile
from backend.app.agents.interview_agent import generate_interview_questions, InterviewGuide
from backend.app.agents.copilot_agent import chat_with_copilot, CopilotResponse

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("main")

app = FastAPI(title=settings.APP_NAME, version="1.0.0")

# Enable CORS for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, restrict this to specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global instances of agents
retrieval_agent = CandidateRetrievalAgent()
ranking_agent = CandidateRankingAgent()

# Cache for the last ranked candidate list to enable copilot/analytics lookups
global_ranked_cache: List[Dict[str, Any]] = []
global_job_profile: Optional[JobProfile] = None

class JobParseRequest(BaseModel):
    description: str

class RankRequest(BaseModel):
    job_profile: JobProfile
    weights: Optional[Dict[str, float]] = None
    limit: int = 100

class ExplainRequest(BaseModel):
    candidate: Dict[str, Any]
    job_profile: JobProfile
    rank: int
    total: int = 100

class InterviewRequest(BaseModel):
    candidate: Dict[str, Any]
    job_profile: JobProfile
    missing_skills: List[str]

class CopilotRequest(BaseModel):
    query: str

async def load_index_background():
    logger.info("Starting background indexing of candidates...")
    try:
        # Load up to 5,000 candidates for fast dynamic in-memory demo, 
        # or full cached index if precomputed
        retrieval_agent.load_candidates_and_index(limit=30)
        logger.info("Background candidate indexing complete!")
    except Exception as e:
        logger.error(f"Error during background indexing: {e}")

@app.on_event("startup")
async def startup_event():
    # Execute indexing in the event loop background
    asyncio.create_task(load_index_background())

@app.get("/")
def read_root():
    return {"status": "ok", "app": settings.APP_NAME}

@app.post("/api/job/parse", response_model=JobProfile)
async def api_parse_job(payload: JobParseRequest):
    try:
        logger.info("Received job parsing request...")
        profile = await parse_job_description(payload.description)
        global global_job_profile
        global_job_profile = profile
        return profile
    except Exception as e:
        logger.error(f"Job parsing endpoint error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/candidates/rank")
async def api_rank_candidates(payload: RankRequest):
    global global_ranked_cache, global_job_profile
    try:
        logger.info("Executing retrieval + ranking pipeline...")
        # 1. Retrieve candidates
        # Create a search query combining role title and key skills
        query_skills = " ".join(payload.job_profile.skills)
        search_query = f"{payload.job_profile.role} {query_skills}"
        
        retrieved = await retrieval_agent.retrieve_candidates(search_query, top_n=payload.limit)
        
        # 2. Get weights configuration
        weights = payload.weights or {
            "WEIGHT_SEMANTIC_SIMILARITY": settings.WEIGHT_SEMANTIC_SIMILARITY,
            "WEIGHT_SKILL_MATCH": settings.WEIGHT_SKILL_MATCH,
            "WEIGHT_PROJECT_RELEVANCE": settings.WEIGHT_PROJECT_RELEVANCE,
            "WEIGHT_EXPERIENCE": settings.WEIGHT_EXPERIENCE,
            "WEIGHT_CAREER_GROWTH": settings.WEIGHT_CAREER_GROWTH,
            "WEIGHT_SKILL_FRESHNESS": settings.WEIGHT_SKILL_FRESHNESS,
            "WEIGHT_TRANSFERABILITY": settings.WEIGHT_TRANSFERABILITY,
            "WEIGHT_EDUCATION": settings.WEIGHT_EDUCATION,
            "WEIGHT_CERTIFICATION": settings.WEIGHT_CERTIFICATION
        }
        
        # 3. Rank
        ranked = ranking_agent.rank_candidates(retrieved, payload.job_profile, weights)
        
        # Cache for Copilot and Analytics
        global_ranked_cache = ranked
        global_job_profile = payload.job_profile
        
        return {
            "total_matches": len(ranked),
            "candidates": ranked
        }
    except Exception as e:
        logger.error(f"Ranking endpoint error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/candidate/explain", response_model=ExplanationProfile)
async def api_explain_candidate(payload: ExplainRequest):
    try:
        explanation = await generate_explanation(
            payload.candidate, 
            payload.job_profile, 
            payload.rank, 
            payload.total
        )
        return explanation
    except Exception as e:
        logger.error(f"Explain endpoint error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/candidate/interview", response_model=InterviewGuide)
async def api_interview_candidate(payload: InterviewRequest):
    try:
        guide = await generate_interview_questions(
            payload.candidate, 
            payload.job_profile, 
            payload.missing_skills
        )
        return guide
    except Exception as e:
        logger.error(f"Interview endpoint error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/copilot/chat", response_model=CopilotResponse)
async def api_copilot_chat(payload: CopilotRequest):
    global global_ranked_cache, global_job_profile
    if not global_ranked_cache or not global_job_profile:
        # Fallback empty context
        # Try loading sample profiles
        try:
            logger.info("Initializing copilot default context from cache...")
            if not retrieval_agent.candidates:
                retrieval_agent.load_candidates_and_index(limit=200)
            
            # Mock job profile if missing
            if not global_job_profile:
                global_job_profile = JobProfile(
                    role="Senior AI Engineer",
                    skills=["embeddings", "vector search", "faiss"],
                    responsibilities=["Build retrieval pipelines"],
                    soft_skills=["Writing"],
                    education=["CS degree"],
                    experience="5-9 years",
                    preferred_skills=["LoRA"],
                    technology_stack=["Python"]
                )
            # Create a mock retrieved list
            mock_retrieved = [(c, 0.8) for c in retrieval_agent.candidates[:20]]
            global_ranked_cache = ranking_agent.rank_candidates(mock_retrieved, global_job_profile, {})
        except Exception as e:
            logger.error(f"Copilot context initialization error: {e}")
            raise HTTPException(status_code=400, detail="Rank candidates first to initialize copilot context.")
            
    try:
        response = await chat_with_copilot(payload.query, global_ranked_cache, global_job_profile)
        return response
    except Exception as e:
        logger.error(f"Copilot chat endpoint error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/analytics")
async def api_analytics():
    """Generates charts metadata for the candidate dashboard."""
    global global_ranked_cache
    if not global_ranked_cache:
        return {
            "total_candidates": 0,
            "avg_score": 0,
            "experience_dist": {},
            "location_dist": {},
            "top_skills": {},
            "salary_min_avg": 0,
            "response_rate_avg": 0
        }
        
    try:
        total = len(global_ranked_cache)
        avg_score = sum(c["overall_score"] for c in global_ranked_cache) / total
        
        # Distributions
        exp_dist = {"1-3 yrs": 0, "4-6 yrs": 0, "7-9 yrs": 0, "10+ yrs": 0}
        loc_dist = {}
        skill_counts = {}
        total_sal_min = 0.0
        total_resp_rate = 0.0
        
        for c in global_ranked_cache:
            years = c["profile"].get("years_of_experience", 0)
            if years <= 3:
                exp_dist["1-3 yrs"] += 1
            elif years <= 6:
                exp_dist["4-6 yrs"] += 1
            elif years <= 9:
                exp_dist["7-9 yrs"] += 1
            else:
                exp_dist["10+ yrs"] += 1
                
            loc = c["profile"].get("location", "Unknown").split(",")[0].strip()
            loc_dist[loc] = loc_dist.get(loc, 0) + 1
            
            for s in c["skills"][:5]:
                name = s.get("name", "")
                skill_counts[name] = skill_counts.get(name, 0) + 1
                
            total_sal_min += c["redrob_signals"].get("expected_salary_range_inr_lpa", {}).get("min", 15.0)
            total_resp_rate += c["redrob_signals"].get("recruiter_response_rate", 0.5)
            
        # Top 8 skills
        sorted_skills = sorted(skill_counts.items(), key=lambda x: -x[1])[:8]
        
        return {
            "total_candidates": total,
            "avg_score": round(avg_score, 1),
            "experience_dist": exp_dist,
            "location_dist": dict(sorted(loc_dist.items(), key=lambda x: -x[1])[:6]),
            "top_skills": dict(sorted_skills),
            "salary_min_avg": round(total_sal_min / total, 1),
            "response_rate_avg": round((total_resp_rate / total) * 100.0, 1)
        }
    except Exception as e:
        logger.error(f"Analytics endpoint error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
