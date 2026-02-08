"""
Integration Tests - End-to-End Processing Flow

These tests require the Docker stack to be running:
    docker compose up -d

Run with:
    python -m pytest tests/integration/ -v
"""

import os
import sys
import time
import uuid
import unittest
import requests

# Configuration
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")


class TestEndToEndProcessing(unittest.TestCase):
    """End-to-end tests for the complete processing flow."""
    
    @classmethod
    def setUpClass(cls):
        """Verify the API is accessible before running tests."""
        max_retries = 5
        for attempt in range(1, max_retries + 1):
            try:
                response = requests.get(f"{API_BASE_URL}/health", timeout=5)
                if response.status_code == 200:
                    print(f"\n[Setup] API is healthy on attempt {attempt}")
                    return
            except requests.exceptions.ConnectionError:
                pass
            time.sleep(2)
        
        raise RuntimeError(
            f"API not accessible at {API_BASE_URL}. "
            "Ensure Docker stack is running: docker compose up -d"
        )
    
    def test_process_new_prompt_returns_completed(self):
        """Test: New prompt is processed and returns completed status."""
        prompt_id = f"test-{uuid.uuid4()}"
        
        response = requests.post(
            f"{API_BASE_URL}/process",
            json={
                "user_id": "test-user",
                "prompt_id": prompt_id,
                "text": "What is integration testing?",
                "priority": "normal",
            },
            timeout=60,
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        self.assertEqual(data["status"], "completed")
        self.assertEqual(data["user_id"], "test-user")
        self.assertEqual(data["prompt_id"], prompt_id)
        self.assertIn("response", data)
        self.assertIn("cached", data)
        self.assertIn("processing_time_ms", data)
    
    def test_duplicate_prompt_is_cached(self):
        """Test: Same prompt text returns cached=true on second request."""
        unique_text = f"Unique prompt for cache test {uuid.uuid4()}"
        
        # First request - should NOT be cached
        response1 = requests.post(
            f"{API_BASE_URL}/process",
            json={
                "user_id": "cache-test",
                "prompt_id": f"cache-test-1-{uuid.uuid4()}",
                "text": unique_text,
                "priority": "normal",
            },
            timeout=60,
        )
        
        self.assertEqual(response1.status_code, 200)
        data1 = response1.json()
        self.assertEqual(data1["status"], "completed")
        # First request may or may not be cached depending on semantic similarity
        
        # Second request with SAME text - should be cached
        response2 = requests.post(
            f"{API_BASE_URL}/process",
            json={
                "user_id": "cache-test",
                "prompt_id": f"cache-test-2-{uuid.uuid4()}",
                "text": unique_text,  # Same text
                "priority": "normal",
            },
            timeout=60,
        )
        
        self.assertEqual(response2.status_code, 200)
        data2 = response2.json()
        self.assertEqual(data2["status"], "completed")
        self.assertTrue(data2["cached"], "Second request should be cached")
        
        # Cached request should be faster
        self.assertLess(
            data2["processing_time_ms"],
            data1["processing_time_ms"] * 2,
            "Cached request should not be much slower"
        )
    
    def test_priority_high_is_processed(self):
        """Test: High priority request is processed successfully."""
        response = requests.post(
            f"{API_BASE_URL}/process",
            json={
                "user_id": "priority-test",
                "prompt_id": f"high-priority-{uuid.uuid4()}",
                "text": "This is a high priority request",
                "priority": "high",
            },
            timeout=60,
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "completed")
    
    def test_priority_low_is_processed(self):
        """Test: Low priority request is processed successfully."""
        response = requests.post(
            f"{API_BASE_URL}/process",
            json={
                "user_id": "priority-test",
                "prompt_id": f"low-priority-{uuid.uuid4()}",
                "text": "This is a low priority request",
                "priority": "low",
            },
            timeout=60,
        )
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "completed")
    
    def test_health_endpoint_returns_healthy(self):
        """Test: Health endpoint returns healthy status with components."""
        response = requests.get(f"{API_BASE_URL}/health", timeout=5)
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        self.assertIn("status", data)
        self.assertIn("timestamp", data)
        self.assertIn("components", data)
        self.assertIn("database", data["components"])
        self.assertIn("worker", data["components"])
        self.assertIn("cache", data["components"])
    
    def test_metrics_endpoint_returns_stats(self):
        """Test: Metrics endpoint returns cache statistics."""
        response = requests.get(f"{API_BASE_URL}/metrics", timeout=5)
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        self.assertIn("total_prompts", data)
        self.assertIn("cache_hits", data)
        self.assertIn("cache_misses", data)
        self.assertIn("cache_hit_rate", data)
        self.assertIn("avg_processing_time_ms", data)
    
    def test_validation_rejects_empty_text(self):
        """Test: Validation rejects request with empty text."""
        response = requests.post(
            f"{API_BASE_URL}/process",
            json={
                "user_id": "validation-test",
                "prompt_id": f"empty-text-{uuid.uuid4()}",
                "text": "",  # Empty text should fail
                "priority": "normal",
            },
            timeout=10,
        )
        
        # Should return 422 for validation error
        self.assertEqual(response.status_code, 422)
    
    def test_idempotency_same_prompt_id(self):
        """Test: Same prompt_id returns same result (idempotency)."""
        shared_prompt_id = f"idempotent-{uuid.uuid4()}"
        
        # First request
        response1 = requests.post(
            f"{API_BASE_URL}/process",
            json={
                "user_id": "idempotent-test",
                "prompt_id": shared_prompt_id,
                "text": "Test idempotency",
                "priority": "normal",
            },
            timeout=60,
        )
        
        self.assertEqual(response1.status_code, 200)
        data1 = response1.json()
        
        # Second request with SAME prompt_id
        response2 = requests.post(
            f"{API_BASE_URL}/process",
            json={
                "user_id": "idempotent-test",
                "prompt_id": shared_prompt_id,  # Same ID
                "text": "Test idempotency",
                "priority": "normal",
            },
            timeout=60,
        )
        
        self.assertEqual(response2.status_code, 200)
        data2 = response2.json()
        
        # Both should have same response (idempotent)
        self.assertEqual(data1["response"], data2["response"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
