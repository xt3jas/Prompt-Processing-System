"""
Semantic Cache Service - Vector similarity search using pgvector.

This service performs semantic cache lookups by comparing embedding
vectors using cosine similarity. It queries PostgreSQL using the
pgvector extension's <=> (cosine distance) operator.

Cache Hit Logic:
- Similarity = 1 - Cosine Distance
- Hit if Similarity > threshold (default 0.9)
"""

import logging
from typing import Optional

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from src.core.config import settings
from src.models.prompt_log import PromptLog

logger = logging.getLogger(__name__)


class SemanticCacheService:
    """
    Semantic cache lookup using pgvector cosine similarity.
    
    This service queries the prompt_logs table to find semantically
    similar prompts and returns cached responses when similarity
    exceeds the configured threshold.
    """
    
    def __init__(self, threshold: float = settings.CACHE_SIMILARITY_THRESHOLD) -> None:
        """
        Initialize the Semantic Cache Service.
        
        Args:
            threshold: Minimum similarity score for cache hit (0.0 to 1.0)
                      Default: 0.9 (90% similarity required)
        """
        self.default_threshold = threshold
    
    def search_cache(
        self,
        session: Session,
        embedding: list[float],
        threshold: Optional[float] = None,
    ) -> Optional[str]:
        """
        Search for a semantically similar cached response.
        
        Uses pgvector's cosine distance operator (<=>) to find similar
        embeddings. Returns the most similar cached response if the
        similarity exceeds the threshold.
        
        Args:
            session: SQLAlchemy database session
            embedding: Query embedding vector (384 dimensions)
            threshold: Minimum similarity for cache hit (default: 0.9)
            
        Returns:
            Cached response string if found, None otherwise
            
        Math:
            - pgvector <=> returns Cosine Distance (0 to 2)
            - Similarity = 1 - Distance
            - Filter: (1 - distance) > threshold
        """
        if threshold is None:
            threshold = self.default_threshold
        
        # Calculate similarity as (1 - cosine_distance)
        # pgvector's cosine_distance returns values from 0 (identical) to 2 (opposite)
        similarity = 1 - PromptLog.embedding.cosine_distance(embedding)
        
        # Build query:
        # SELECT response, similarity
        # FROM prompt_logs
        # WHERE response IS NOT NULL
        #   AND (1 - cosine_distance(embedding, :query)) > threshold
        # ORDER BY similarity DESC
        # LIMIT 1
        stmt = (
            select(PromptLog.response, PromptLog.id, similarity.label("similarity"))
            .where(PromptLog.response.isnot(None))
            .where(PromptLog.embedding.isnot(None))
            .where(similarity > threshold)
            .order_by(desc("similarity"))
            .limit(1)
        )
        
        result = session.execute(stmt).first()
        
        if result is not None:
            response, log_id, sim_score = result
            logger.info(
                f"Cache HIT: log_id={log_id}, similarity={sim_score:.4f}"
            )
            
            # Increment hit count for analytics
            self._increment_hit_count(session, log_id)
            
            return response
        
        logger.debug("Cache MISS: No similar prompt found above threshold")
        return None
    
    def _increment_hit_count(self, session: Session, log_id: int) -> None:
        """
        Increment the hit_count for the cached entry.
        
        Args:
            session: SQLAlchemy database session
            log_id: ID of the PromptLog entry to update
        """
        try:
            log_entry = session.get(PromptLog, log_id)
            if log_entry:
                log_entry.hit_count += 1
                session.commit()
        except Exception as e:
            logger.warning(f"Failed to increment hit count: {e}")
            session.rollback()
