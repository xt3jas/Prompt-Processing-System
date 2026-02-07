"""
PromptLog ORM Model - Core Data Schema.

This model serves dual purposes:
1. Audit Log: Durable storage of all prompt processing requests
2. Semantic Cache: Vector storage for similarity-based cache lookups

The prompt_id field enforces idempotency at the database level.
"""

from datetime import datetime, timezone
from typing import Optional

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, DateTime, Float, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database import Base


class PromptLog(Base):
    """
    Unified Prompt Log and Semantic Cache table.
    
    Design Rationale:
    - Single table for both audit logging and semantic caching
    - Vector column enables pgvector cosine similarity searches
    - prompt_id uniqueness enforces idempotency
    
    Attributes:
        id: Auto-incrementing primary key
        user_id: External user identifier (indexed for filtering)
        prompt_id: Unique idempotency key (prevents duplicate processing)
        text: Raw prompt text
        embedding: 384-dimensional vector for semantic similarity
        response: LLM-generated response (nullable for pending requests)
        is_cached: Whether response was served from cache
        execution_time_ms: Total processing time in milliseconds
        hit_count: Number of times this entry was served as cache hit
        retry_count: Number of retries needed for successful LLM call
        created_at: Timestamp of initial creation (UTC)
    """
    
    __tablename__ = "prompt_logs"
    
    # Primary Key
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    
    # User Identification (Indexed for efficient filtering)
    user_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
    )
    
    # Idempotency Key (Unique constraint prevents duplicate processing)
    prompt_id: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
        index=True,
    )
    
    # Prompt Content
    text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    
    # Semantic Vector (384-dimensional for all-MiniLM-L6-v2)
    # Uses pgvector's Vector type for efficient similarity search
    embedding: Mapped[Optional[list]] = mapped_column(
        Vector(384),
        nullable=True,
    )
    
    # Response Data
    response: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    
    # Cache Metadata
    is_cached: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    
    # Performance Metrics
    execution_time_ms: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    
    # Cache Analytics
    hit_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    
    # Resilience Metrics
    retry_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    
    def __repr__(self) -> str:
        return (
            f"<PromptLog(id={self.id}, "
            f"prompt_id='{self.prompt_id}', "
            f"is_cached={self.is_cached}, "
            f"hit_count={self.hit_count})>"
        )


# =============================================================================
# Additional Indexes for Performance Optimization
# =============================================================================
# Note: Vector index (HNSW or IVFFlat) would be added here for production
# For now, we rely on sequential scan for vector similarity which is 
# acceptable for moderate dataset sizes (<100k rows)
# =============================================================================
Index("idx_prompt_logs_created_at", PromptLog.created_at.desc())
