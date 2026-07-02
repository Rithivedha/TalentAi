import os
import json
import logging
import numpy as np
from typing import List, Dict, Any, Tuple, Optional
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer
from backend.app.config import settings
from backend.app.utils.honeypots import is_honeypot

# Import faiss safely (since it might be missing or fail to import on some setups)
try:
    import faiss
except ImportError:
    faiss = None

logger = logging.getLogger("retrieval_agent")

class CandidateRetrievalAgent:
    def __init__(self):
        self.candidates: List[Dict[str, Any]] = []
        self.bm25_index: Optional[BM25Okapi] = None
        self.faiss_index: Any = None
        
        # Load local lightweight sentence-transformer model
        logger.info("Initializing SentenceTransformer BAAI/bge-base-en-v1.5...")
        self.model = SentenceTransformer("BAAI/bge-base-en-v1.5")
        
        # Paths for cached index files
        self.index_dir = Path("India_runs_data_and_ai_challenge/indices")
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.faiss_path = self.index_dir / "faiss.index"
        self.candidates_path = self.index_dir / "candidates_cache.json"

    def get_candidate_text(self, cand: Dict[str, Any]) -> str:
        """Constructs a clean textual summary of a candidate for search indexing."""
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

    def load_candidates_and_index(self, limit: Optional[int] = 5000):
        """
        Loads the candidates and sets up FAISS and BM25 indexes.
        If precomputed caches exist, they are loaded.
        Otherwise, it indexes a subset (e.g. 5,000 candidates) in memory for the demo.
        """
        # Try loading precomputed caches first
        if self.faiss_path.exists() and self.candidates_path.exists() and faiss is not None:
            try:
                logger.info("Loading precomputed FAISS and candidates cache...")
                self.faiss_index = faiss.read_index(str(self.faiss_path))
                with open(self.candidates_path, "r", encoding="utf-8") as f:
                    self.candidates = json.load(f)
                
                # Re-initialize BM25
                corpus_tokens = [self.get_candidate_text(c).lower().split() for c in self.candidates]
                self.bm25_index = BM25Okapi(corpus_tokens)
                logger.info(f"Loaded index successfully! Pool size: {len(self.candidates)} candidates.")
                return
            except Exception as e:
                logger.error(f"Error loading precomputed indices: {e}. Re-indexing...")

        # If cache not found, build index dynamically on a subset
        logger.info(f"Building in-memory index on first {limit} candidates...")
        candidates_pool = []
        
        # Load from candidates.jsonl
        candidates_file = Path(settings.CANDIDATES_JSONL_PATH)
        if not candidates_file.exists():
            # Fallback to sample
            candidates_file = Path(settings.SAMPLE_CANDIDATES_PATH)
            logger.warning(f"{settings.CANDIDATES_JSONL_PATH} not found. Using sample: {candidates_file}")

        try:
            with open(candidates_file, "r", encoding="utf-8") as f:
                count = 0
                for line in f:
                    if not line.strip():
                        continue
                    cand = json.loads(line)
                    if not is_honeypot(cand):
                        candidates_pool.append(cand)
                        count += 1
                        if limit and count >= limit:
                            break
        except Exception as e:
            logger.error(f"Failed to read candidates file: {e}")
            return

        self.candidates = candidates_pool
        logger.info(f"Valid candidates loaded: {len(self.candidates)}")

        # Build BM25 index
        corpus_texts = [self.get_candidate_text(c) for c in self.candidates]
        corpus_tokens = [t.lower().split() for t in corpus_texts]
        self.bm25_index = BM25Okapi(corpus_tokens)
        
        # Build FAISS index
        if faiss is not None and len(self.candidates) > 0:
            logger.info("Generating BGE embeddings for FAISS index...")
            embeddings = self.model.encode(
                corpus_texts, 
                show_progress_bar=True, 
                batch_size=32, 
                convert_to_numpy=True
            )
            dimension = embeddings.shape[1]
            self.faiss_index = faiss.IndexFlatIP(dimension) # Inner product similarity (BGE is normalized)
            
            # Normalize embeddings for Cosine similarity
            faiss.normalize_L2(embeddings)
            self.faiss_index.add(embeddings)
            logger.info("FAISS flat index built successfully.")
        else:
            logger.warning("FAISS index skipped (FAISS not installed or candidates empty).")

    async def retrieve_candidates(self, search_query: str, top_n: int = 100) -> List[Tuple[Dict[str, Any], float]]:
        """
        Executes hybrid retrieval:
        1. BM25 score for query terms.
        2. FAISS vector score using BGE embedding query.
        3. Combines scores dynamically to return the top_n candidate profiles.
        """
        if not self.candidates:
            logger.warning("Retrieval pool is empty. Running index setup...")
            self.load_candidates_and_index()
            
        if not self.candidates:
            return []

        # 1. Sparse BM25 scoring
        query_tokens = search_query.lower().split()
        bm25_scores = np.array(self.bm25_index.get_scores(query_tokens)) if self.bm25_index else np.zeros(len(self.candidates))
        
        # Max-min scaling for BM25 scores
        if bm25_scores.max() > bm25_scores.min():
            bm25_scores = (bm25_scores - bm25_scores.min()) / (bm25_scores.max() - bm25_scores.min())
            
        # 2. Dense Vector scoring
        vector_scores = np.zeros(len(self.candidates))
        if self.faiss_index is not None and faiss is not None:
            query_emb = self.model.encode([search_query], convert_to_numpy=True)
            faiss.normalize_L2(query_emb)
            
            # Search all candidates
            k = len(self.candidates)
            distances, indices = self.faiss_index.search(query_emb, k)
            
            # Map FAISS scores back to original candidate indexes
            for i, score in zip(indices[0], distances[0]):
                if i != -1:
                    vector_scores[i] = score
                    
        # 3. Hybrid fusion
        # Equal weights (0.5 BM25 + 0.5 Dense Vector)
        hybrid_scores = 0.5 * bm25_scores + 0.5 * vector_scores
        
        # Combine candidate profiles with scores
        candidates_with_scores = []
        for idx, score in enumerate(hybrid_scores):
            candidates_with_scores.append((self.candidates[idx], float(score)))
            
        # Sort descending by score
        candidates_with_scores.sort(key=lambda x: -x[1])
        return candidates_with_scores[:top_n]

from pathlib import Path
