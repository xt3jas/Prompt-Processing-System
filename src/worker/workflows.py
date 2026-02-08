# temporal workflow: orchestrates the prompt processing pipeline

from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy


@workflow.defn
class PromptWorkflow:
    @workflow.run
    async def run(self, text: str) -> dict:
        start_time = workflow.now()

        llm_retry = RetryPolicy(
            maximum_attempts=3,
            backoff_coefficient=2.0,
            initial_interval=timedelta(seconds=1),
            maximum_interval=timedelta(seconds=10),
        )

        #generate embedding
        embedding = await workflow.execute_activity(
            "generate_embedding",
            text,
            start_to_close_timeout=timedelta(seconds=60),
        )

        # check cache
        cached_response = await workflow.execute_activity(
            "check_cache",
            embedding,
            start_to_close_timeout=timedelta(seconds=30),
        )

        response_text = ""
        is_cached = False

        if cached_response:
            response_text = cached_response
            is_cached = True
            workflow.logger.info("Cache HIT")
        else:
            workflow.logger.info("Cache MISS - calling LLM")
            response_text = await workflow.execute_activity(
                "process_llm",
                text,
                start_to_close_timeout=timedelta(seconds=60),
                retry_policy=llm_retry,
            )
            is_cached = False

        # save result
        end_time = workflow.now()
        duration_ms = (end_time - start_time).total_seconds() * 1000
        
        #get retry count from workflow info
        info = workflow.info()
        retry_count = info.attempt - 1  #attempt starts at 1

        log_data = {
            "prompt_text": text,
            "response": response_text,
            "embedding": embedding,
            "is_cached": is_cached,
            "execution_time_ms": duration_ms,
            "retry_count": retry_count,
        }

        await workflow.execute_activity(
            "save_result",
            log_data,
            start_to_close_timeout=timedelta(seconds=30),
        )

        return {
            "status": "completed",
            "result": response_text,
            "is_cached": is_cached,
            "execution_time_ms": duration_ms,
            "retry_count": retry_count,
        }