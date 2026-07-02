import json
import logging
from pathlib import Path
import numpy as np
from sentence_transformers import SentenceTransformer

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("build_index")

# Try importing faiss
try:
    import faiss
except ImportError:
    faiss = None

def get_candidate_text(cand) -> str:
    profile = cand.get("profile", {})
    skills = ", ".join([s.get("name", "") for s in cand.get("skills", [])])
    
    history_parts = []
    for job in cand.get("career_history", []):
        history_parts.append(f"{job.get('title', '')} at {job.get('company', '')}: {job.get('description', '')}")
    history_str = " | ".join(history_parts)
    
    education_parts = []
    for edu in cand.get("education", []):
        education_parts.append(f"{edu.get('degree', '')} in {edu.get('field_of_study', '')} from {edu.get('institution', '')}")
    edu_str = " | ".join(education_parts)
    
    text = (
        f"Candidate: {profile.get('anonymized_name', '')}. "
        f"Headline: {profile.get('headline', '')}. "
        f"Current Title: {profile.get('current_title', '')}. "
        f"Summary: {profile.get('summary', '')}. "
        f"Skills: {skills}. "
        f"History: {history_str}. "
        f"Education: {edu_str}."
    )
    return text

def main():
    if faiss is None:
        logger.error("FAISS is not installed. Cannot build index.")
        return
        
    candidates_file = Path("India_runs_data_and_ai_challenge/candidates.jsonl")
    index_dir = Path("India_runs_data_and_ai_challenge/indices")
    index_dir.mkdir(parents=True, exist_ok=True)
    
    faiss_path = index_dir / "faiss.index"
    candidates_path = index_dir / "candidates_cache.json"
    
    limit = 30 # Build index over first 30 candidates for instant demo retrieval
    logger.info(f"Loading first {limit} candidates...")
    
    candidates = []
    from backend.app.utils.honeypots import is_honeypot
    
    with open(candidates_file, "r", encoding="utf-8") as f:
        count = 0
        for line in f:
            if not line.strip():
                continue
            cand = json.loads(line)
            if not is_honeypot(cand):
                candidates.append(cand)
                count += 1
                if count >= limit:
                    break
                    
    logger.info(f"Loaded {len(candidates)} valid candidates.")
    
    # Save candidates json
    with open(candidates_path, "w", encoding="utf-8") as f:
        json.dump(candidates, f, indent=2)
    logger.info(f"Saved candidates cache to {candidates_path}")
    
    # Embed text
    logger.info("Initializing SentenceTransformer and generating embeddings...")
    model = SentenceTransformer("BAAI/bge-base-en-v1.5")
    
    texts = [get_candidate_text(c) for c in candidates]
    embeddings = model.encode(texts, show_progress_bar=True, batch_size=32, convert_to_numpy=True)
    
    # Normalize for cosine similarity
    faiss.normalize_L2(embeddings)
    
    # Create Index
    dimension = embeddings.shape[1]
    index = faiss.IndexFlatIP(dimension)
    index.add(embeddings)
    
    # Write Index
    faiss.write_index(index, str(faiss_path))
    logger.info(f"FAISS vector index successfully written to {faiss_path}")

if __name__ == "__main__":
    main()
