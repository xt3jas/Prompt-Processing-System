# semantic cache service - vector similarity search using pgvector

import logging
from typing import Optional

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from src.core.config import settings
from src.models.prompt_log import PromptLog

logger = logging.getLogger(__name__)


class SemanticCacheService:
    def __init__(self, threshold: float = settings.CACHE_SIMILARITY_THRESHOLD) -> None:
        self.default_threshold = threshold
    
    def search_cache(
        self,
        session: Session,
        embedding: list[float],
        threshold: Optional[float] = None,
    ) -> Optional[str]:
        if threshold is None:
            threshold = self.default_threshold
        
        # similarity = 1 - cosine_distance
        similarity = 1 - PromptLog.embedding.cosine_distance(embedding)
        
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
            logger.info(f"Cache HIT: log_id={log_id}, similarity={sim_score:.4f}")
            self._increment_hit_count(session, log_id)
            return response
        
        logger.debug("Cache MISS")
        return None
    
    def _increment_hit_count(self, session: Session, log_id: int) -> None:
        try:
            log_entry = session.get(PromptLog, log_id)
            if log_entry:
                log_entry.hit_count += 1
                session.commit()
        except Exception as e:
            logger.warning(f"Failed to increment hit count: {e}")
            session.rollback()
