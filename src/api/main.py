# details the rest api inteface
import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional, Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator
from temporalio.client import Client

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

#configs
host = os.getenv("TEMPORAL_HOST", "localhost")
port = os.getenv("TEMPORAL_PORT", "7233")
TEMPORAL_ADDRESS = f"{host}:{port}" if ":" not in host else host

# priority based task queues
TASK_QUEUES = {
    "high": "prompt-queue-high",
    "normal": "prompt-queue-normal",
    "low": "prompt-queue-low",
}

temporal_client: Optional[Client] = None

class ProcessRequest(BaseModel):
    user_id: str = Field(..., min_length=1, description="Required, unique string")
    prompt_id: str = Field(..., min_length=1, description="Required, unique string")
    text: str = Field(..., min_length=1, description="Required, non-empty string")
    priority: Literal["high", "normal", "low"] = Field(
        default="normal", 
        description="Optional, defaults to 'normal'"
    )  
    @field_validator('user_id', 'prompt_id', 'text')
    @classmethod
    def not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError('Field cannot be empty')
        return v.strip()


class ProcessResponse(BaseModel):
    user_id: str
    prompt_id: str
    status: Literal["completed", "failed"]
    cached: bool
    response: Optional[str] = None
    processing_time_ms: float
    error: Optional[str] = None
    retry_count: Optional[int] = None


class ComponentStatus(BaseModel):
    database: str
    worker: str
    cache: str


class HealthResponse(BaseModel):
    status: str
    timestamp: str
    components: ComponentStatus


class MetricsResponse(BaseModel):
    #counts
    total_prompts: int
    successful_prompts: int
    failed_prompts: int
    error_rate: float
    #cache
    cache_hits: int
    cache_misses: int
    cache_hit_rate: float
    #latency
    avg_processing_time_ms: float
    #throughput
    prompts_per_minute: float
    #retries
    total_retries: int
    avg_retries_per_prompt: float

@asynccontextmanager
async def lifespan(app: FastAPI):
    global temporal_client
    
    logger.info(f"Connecting to Temporal at {TEMPORAL_ADDRESS}...")
    
    for attempt in range(1, 6):
        try:
            temporal_client = await Client.connect(TEMPORAL_ADDRESS)
            logger.info(f"Connected to Temporal on attempt {attempt}!")
            break
        except Exception as e:
            logger.warning(f"Attempt {attempt} failed: {e}")
            if attempt < 5:
                await asyncio.sleep(2)
            else:
                logger.error("Failed to connect after 5 attempts")
                raise
    yield


app = FastAPI(
    title="Prompt Processing System",
    description="prompt processing system ",
    version="1.0.0",
    lifespan=lifespan,
)

@app.get("/health", response_model=HealthResponse)
async def health_check():
    from sqlalchemy import text
    worker_status = "running" if temporal_client else "disconnected"
    db_status = "disconnected"
    cache_status = "unavailable"   
    try:
        from src.core.database import engine
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            db_status = "connected"      
            result = conn.execute(text(
                "SELECT 1 FROM pg_extension WHERE extname = 'vector'"
            ))
            if result.fetchone():
                cache_status = "available"
    except Exception as e:
        logger.warning(f"Database health check failed: {e}")
    
    return HealthResponse(
        status="healthy" if all([
            worker_status == "running",
            db_status == "connected",
            cache_status == "available"
        ]) else "degraded",
        timestamp=datetime.now(timezone.utc).isoformat(),
        components=ComponentStatus(
            database=db_status,
            worker=worker_status,
            cache=cache_status,
        ),
    )

@app.get("/metrics", response_model=MetricsResponse)
async def get_metrics():
    from sqlalchemy import text
    
    try:
        from src.core.database import engine
        with engine.connect() as conn:
            #total prompts
            total_result = conn.execute(text("SELECT COUNT(*) FROM prompt_logs"))
            total_prompts = total_result.scalar() or 0
            successful_prompts = total_prompts
            failed_prompts = 0

            #cache stats
            hits_result = conn.execute(text(
                "SELECT COUNT(*) FROM prompt_logs WHERE is_cached = true"
            ))
            cache_hits = hits_result.scalar() or 0
            cache_misses = total_prompts - cache_hits
            
            #avg latency
            avg_result = conn.execute(text(
                "SELECT AVG(execution_time_ms) FROM prompt_logs WHERE execution_time_ms IS NOT NULL"
            ))
            avg_time = avg_result.scalar() or 0
            
            #throughput (prompts per minute based on last hour)
            throughput_result = conn.execute(text("""
                SELECT COUNT(*) FROM prompt_logs 
                WHERE created_at > NOW() - INTERVAL '1 hour'
            """))
            prompts_last_hour = throughput_result.scalar() or 0
            prompts_per_minute = prompts_last_hour / 60.0
            
            #retry stats
            retry_result = conn.execute(text("""
                SELECT COALESCE(SUM(retry_count), 0), COALESCE(AVG(retry_count), 0)
                FROM prompt_logs
            """))
            retry_row = retry_result.fetchone()
            total_retries = int(retry_row[0]) if retry_row else 0
            avg_retries = float(retry_row[1]) if retry_row else 0
            
            return MetricsResponse(
                total_prompts=total_prompts,
                successful_prompts=successful_prompts,
                failed_prompts=failed_prompts,
                error_rate=failed_prompts / total_prompts if total_prompts > 0 else 0,
                cache_hits=cache_hits,
                cache_misses=cache_misses,
                cache_hit_rate=cache_hits / total_prompts if total_prompts > 0 else 0,
                avg_processing_time_ms=round(avg_time, 2),
                prompts_per_minute=round(prompts_per_minute, 2),
                total_retries=total_retries,
                avg_retries_per_prompt=round(avg_retries, 2),
            )
    except Exception as e:
        logger.error(f"Metrics query failed: {e}")
        return MetricsResponse(
            total_prompts=0,
            successful_prompts=0,
            failed_prompts=0,
            error_rate=0,
            cache_hits=0,
            cache_misses=0,
            cache_hit_rate=0,
            avg_processing_time_ms=0,
            prompts_per_minute=0,
            total_retries=0,
            avg_retries_per_prompt=0,
        )


@app.post("/process", response_model=ProcessResponse)
async def process_prompt(request: ProcessRequest):
    if temporal_client is None:
        raise HTTPException(status_code=503, detail="Temporal client not connected")
    
    # routes to the appropriate task priority queue
    task_queue = TASK_QUEUES.get(request.priority, TASK_QUEUES["normal"])
    
    logger.info(
        f"Processing prompt: user_id={request.user_id}, "
        f"prompt_id={request.prompt_id}, priority={request.priority}, "
        f"queue={task_queue}"
    )
    
    try:

        result = await temporal_client.execute_workflow(
            "PromptWorkflow",
            args=[request.text],
            id=request.prompt_id,  # uses prompt_id to maintain idempotency
            task_queue=task_queue,
        )
        
        logger.info(f"Workflow completed: prompt_id={request.prompt_id}")
        
        return ProcessResponse(
            user_id=request.user_id,
            prompt_id=request.prompt_id,
            status="completed",
            cached=result.get("is_cached", False),
            response=result.get("result"),
            processing_time_ms=result.get("execution_time_ms", 0),
            retry_count=result.get("retry_count", 0),
        )
        
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Workflow failed: prompt_id={request.prompt_id}, error={error_msg}")
        
        # check to ensure idempotency
        if "already started" in error_msg.lower():
            try:
                handle = temporal_client.get_workflow_handle(request.prompt_id)
                result = await handle.result()
                return ProcessResponse(
                    user_id=request.user_id,
                    prompt_id=request.prompt_id,
                    status="completed",
                    cached=result.get("is_cached", False),
                    response=result.get("result"),
                    processing_time_ms=result.get("execution_time_ms", 0),
                    retry_count=result.get("retry_count", 0),
                )
            except Exception:
                pass
        return ProcessResponse(
            user_id=request.user_id,
            prompt_id=request.prompt_id,
            status="failed",
            cached=False,
            processing_time_ms=0,
            error=error_msg,
            retry_count=3,
        )
