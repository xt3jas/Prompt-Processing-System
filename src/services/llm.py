# mock llm service - simulates llm provider w 200-500ms latency, 5% failure, 300/min rate limit

import random
import time
import threading
from collections import deque
from typing import Optional


class RateLimitExceeded(Exception):
    pass


class MockLLM:
    def __init__(
        self,
        failure_rate: float = 0.05,
        min_latency: float = 0.2,
        max_latency: float = 0.5,
        rate_limit_calls: int = 300,
        rate_limit_window: int = 60,
    ) -> None:
        self.failure_rate = failure_rate
        self.min_latency = min_latency
        self.max_latency = max_latency
        self.rate_limit_calls = rate_limit_calls
        self.rate_limit_window = rate_limit_window
        
        # sliding window for rate limiting
        self._call_timestamps: deque = deque()
        self._lock = threading.Lock()
        
        # metrics
        self.total_calls = 0
        self.total_failures = 0
        self.rate_limit_rejections = 0
    
    def _check_rate_limit(self) -> bool:
        current_time = time.time()
        window_start = current_time - self.rate_limit_window
        
        with self._lock:
            while self._call_timestamps and self._call_timestamps[0] < window_start:
                self._call_timestamps.popleft()
            
            if len(self._call_timestamps) >= self.rate_limit_calls:
                return False
            
            self._call_timestamps.append(current_time)
            return True
    
    def complete(self, prompt: str) -> str:
        self.total_calls += 1
        
        if not self._check_rate_limit():
            self.rate_limit_rejections += 1
            raise RateLimitExceeded(
                f"Rate limit exceeded: {self.rate_limit_calls} calls per "
                f"{self.rate_limit_window} seconds"
            )
        
        # simulate latency
        latency = random.uniform(self.min_latency, self.max_latency)
        time.sleep(latency)
        
        # simulate failures
        if random.random() < self.failure_rate:
            self.total_failures += 1
            raise Exception("LLM Provider Failure")
        
        return f"Processed: {prompt}"
    
    def get_metrics(self) -> dict:
        with self._lock:
            current_window_calls = len(self._call_timestamps)
        
        return {
            "total_calls": self.total_calls,
            "total_failures": self.total_failures,
            "failure_rate_actual": (
                self.total_failures / self.total_calls 
                if self.total_calls > 0 else 0
            ),
            "rate_limit_rejections": self.rate_limit_rejections,
            "current_window_calls": current_window_calls,
            "rate_limit_remaining": max(0, self.rate_limit_calls - current_window_calls),
        }


MockLLMService = MockLLM
