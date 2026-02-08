# temporal activities

import logging
import uuid
from typing import Optional

from temporalio import activity

from src.core.database import SessionLocal
from src.models.prompt_log import PromptLog
from src.services.cache import SemanticCacheService
from src.services.llm import MockLLMService
from src.services.vectors import VectorService

logger = logging.getLogger(__name__)

#services initialized once at module load
vector_service = VectorService()
llm_service = MockLLMService()
cache_service = SemanticCacheService()

logger.info("Activities module loaded")


@activity.defn
async def generate_embedding(text: str) -> list[float]:
    logger.info(f"generate_embedding: {text[:50]}...")
    embedding = vector_service.embed(text)
    logger.info(f"Embedding generated. dim: {len(embedding)}")
    return embedding


@activity.defn
async def check_cache(embedding: list[float]) -> Optional[str]:
    logger.info("check_cache: searching...")
    
    with SessionLocal() as session:
        result = cache_service.search_cache(session, embedding)
    
    if result:
        logger.info("Cache HIT")
    else:
        logger.info("Cache MISS")
    
    return result


@activity.defn
async def process_llm(prompt: str) -> str:
    logger.info(f"process_llm: {prompt[:50]}...")
    response = llm_service.complete(prompt)
    logger.info("LLM response received")
    return response


@activity.defn
async def save_result(log_data: dict) -> str:
    text = log_data.get("prompt_text") or log_data.get("text", "")
    prompt_id = log_data.get("prompt_id") or f"auto-{uuid.uuid4()}"
    user_id = log_data.get("user_id", "system")
    
    logger.info(f"save_result: prompt_id={prompt_id}")
    
    with SessionLocal() as session:
        try:
            existing = session.query(PromptLog).filter(
                PromptLog.prompt_id == prompt_id
            ).first()
            
            if existing:
                existing.response = log_data.get("response")
                existing.embedding = log_data.get("embedding")
                existing.is_cached = log_data.get("is_cached", False)
                existing.execution_time_ms = log_data.get("execution_time_ms")
                existing.retry_count = log_data.get("retry_count", 0)
                logger.info(f"Updated existing: {existing.id}")
            else:
                prompt_log = PromptLog(
                    user_id=user_id,
                    prompt_id=prompt_id,
                    text=text,
                    embedding=log_data.get("embedding"),
                    response=log_data.get("response"),
                    is_cached=log_data.get("is_cached", False),
                    execution_time_ms=log_data.get("execution_time_ms"),
                    retry_count=log_data.get("retry_count", 0),
                )
                session.add(prompt_log)
                logger.info("Created new entry")
            
            session.commit()
            
        except Exception as e:
            session.rollback()
            logger.error(f"Failed to save: {e}")
            raise
    
    return "Saved"
