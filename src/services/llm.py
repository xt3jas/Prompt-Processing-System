"""
Mock LLM Service - Simulates a flaky external LLM provider.

This service mimics real-world LLM API behavior including:
- Variable latency (200-500ms)
- Random failures (~5% failure rate)

The Temporal RetryPolicy (configured in Phase 3) will handle failures
with exponential backoff.
"""

import random
import time


class MockLLMService:
    """
    Mock LLM service that simulates real-world provider behavior.
    
    Attributes:
        failure_rate: Probability of simulated failure (default 5%)
        min_latency: Minimum response time in seconds
        max_latency: Maximum response time in seconds
    """
    
    def __init__(
        self,
        failure_rate: float = 0.05,
        min_latency: float = 0.2,
        max_latency: float = 0.5,
    ) -> None:
        """
        Initialize the Mock LLM Service.
        
        Args:
            failure_rate: Probability of failure (0.0 to 1.0)
            min_latency: Minimum simulated latency in seconds
            max_latency: Maximum simulated latency in seconds
        """
        self.failure_rate = failure_rate
        self.min_latency = min_latency
        self.max_latency = max_latency
    
    def generate_response(self, prompt: str) -> str:
        """
        Generate a response for the given prompt.
        
        Simulates:
        1. Network latency (200-500ms random delay)
        2. Provider flakiness (5% random failure rate)
        
        Args:
            prompt: The input prompt text
            
        Returns:
            A processed response string
            
        Raises:
            Exception: Simulated LLM provider failure (~5% of calls)
        """
        # Simulate network latency
        latency = random.uniform(self.min_latency, self.max_latency)
        time.sleep(latency)
        
        # Simulate random failures (5% failure rate)
        if random.random() < self.failure_rate:
            raise Exception("LLM Provider Failure")
        
        # Success path: return processed response
        return f"Processed: {prompt}"
