import os

class Settings:
    # App configs
    APP_NAME: str = "TalentMind AI Backend"
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = True
    
    # Dataset Configs
    CANDIDATES_JSONL_PATH: str = os.getenv("CANDIDATES_JSONL_PATH", "India_runs_data_and_ai_challenge/candidates.jsonl")
    SAMPLE_CANDIDATES_PATH: str = os.getenv("SAMPLE_CANDIDATES_PATH", "India_runs_data_and_ai_challenge/sample_candidates.json")
    
    # API Keys (LLM Router)
    GROK_API_KEY: str = os.getenv("GROK_API_KEY", "")
    OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "")
    TOGETHER_API_KEY: str = os.getenv("TOGETHER_API_KEY", "")
    
    # Default Agent Weights
    WEIGHT_SEMANTIC_SIMILARITY: float = 0.35
    WEIGHT_SKILL_MATCH: float = 0.20
    WEIGHT_PROJECT_RELEVANCE: float = 0.15
    WEIGHT_EXPERIENCE: float = 0.10
    WEIGHT_CAREER_GROWTH: float = 0.05
    WEIGHT_SKILL_FRESHNESS: float = 0.05
    WEIGHT_TRANSFERABILITY: float = 0.05
    WEIGHT_EDUCATION: float = 0.03
    WEIGHT_CERTIFICATION: float = 0.02

settings = Settings()
