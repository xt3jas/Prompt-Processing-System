# temporal worker entry point

import asyncio
import logging
import os
import sys

from temporalio.client import Client
from temporalio.worker import Worker

from src.worker.activities import generate_embedding, check_cache, process_llm, save_result
from src.worker.workflows import PromptWorkflow

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def main():
    host = os.getenv("TEMPORAL_HOST", "localhost")
    port = os.getenv("TEMPORAL_PORT", "7233")
    
    if ":" in host:
        temporal_address = host
    else:
        temporal_address = f"{host}:{port}"
    
    task_queue = os.getenv("TASK_QUEUE", "prompt-queue")

    logger.info(f"Starting worker | Temporal: {temporal_address} | Queue: {task_queue}")

    client = await Client.connect(temporal_address)
    logger.info("Connected to Temporal")

    worker = Worker(
        client,
        task_queue=task_queue,
        workflows=[PromptWorkflow],
        activities=[generate_embedding, check_cache, process_llm, save_result],
        max_concurrent_activities=5,
        max_task_queue_activities_per_second=5.0,
    )

    logger.info(f"Listening on: {task_queue}")
    await worker.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Worker stopped")
    except Exception as e:
        logger.error(f"Worker failed: {e}")
        sys.exit(1)
