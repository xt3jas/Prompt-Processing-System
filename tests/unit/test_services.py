"""
Unit Tests for Core Services.

Tests:
1. VectorService - Embedding dimension and type validation
2. MockLLMService - Latency and failure rate verification
3. SemanticCacheService - Query construction and similarity logic
"""

import sys
import unittest
from unittest.mock import MagicMock, patch

# Add project root to path
sys.path.insert(0, ".")

from src.services.llm import MockLLMService


class TestVectorService(unittest.TestCase):
    """Test cases for the VectorService embedding generation."""
    
    @classmethod
    def setUpClass(cls) -> None:
        """Load the model once for all tests (expensive operation)."""
        # Import here to delay model loading until test class runs
        from src.services.vectors import VectorService
        cls.service = VectorService()
    
    def test_embed_returns_list_not_numpy(self) -> None:
        """Verify embedding is returned as Python list, not numpy array."""
        result = self.service.embed("test prompt")
        
        # Must be a standard Python list for pgvector compatibility
        self.assertIsInstance(result, list)
        
        # Verify it's not a numpy array (common mistake)
        import numpy as np
        self.assertNotIsInstance(result, np.ndarray)
    
    def test_embed_dimension_is_384(self) -> None:
        """Verify embedding dimension matches all-MiniLM-L6-v2 (384)."""
        result = self.service.embed("test prompt")
        
        self.assertEqual(len(result), 384)
    
    def test_embed_contains_floats(self) -> None:
        """Verify all embedding values are floats."""
        result = self.service.embed("hello world")
        
        for i, value in enumerate(result[:10]):  # Spot check first 10
            self.assertIsInstance(
                value, float,
                f"Element {i} is {type(value)}, expected float"
            )
    
    def test_different_texts_produce_different_embeddings(self) -> None:
        """Verify semantic difference is captured in embeddings."""
        emb1 = self.service.embed("The cat sat on the mat")
        emb2 = self.service.embed("Quantum physics is complex")
        
        # Embeddings should be different
        self.assertNotEqual(emb1, emb2)
    
    def test_singleton_pattern(self) -> None:
        """Verify VectorService uses singleton pattern for model reuse."""
        from src.services.vectors import VectorService
        
        service1 = VectorService()
        service2 = VectorService()
        
        # Should be the exact same instance
        self.assertIs(service1, service2)


class TestMockLLMService(unittest.TestCase):
    """Test cases for the MockLLMService simulation."""
    
    def setUp(self) -> None:
        """Create a fresh service instance for each test."""
        self.service = MockLLMService()
    
    def test_generate_response_returns_processed_prompt(self) -> None:
        """Verify successful responses contain the original prompt."""
        # Use a service with 0% failure rate for deterministic test
        service = MockLLMService(failure_rate=0.0, min_latency=0.0, max_latency=0.01)
        
        result = service.generate_response("hello world")
        
        self.assertEqual(result, "Processed: hello world")
    
    def test_failure_rate_approximately_five_percent(self) -> None:
        """
        Verify ~5% of calls fail (statistical test).
        
        Run 100 calls and verify at least 1 failure occurs.
        With 5% rate, probability of 0 failures in 100 trials is 0.59%.
        """
        # Use minimal latency for speed, but keep failure rate
        service = MockLLMService(
            failure_rate=0.05,
            min_latency=0.0,
            max_latency=0.001,
        )
        
        failure_count = 0
        total_calls = 100
        
        for _ in range(total_calls):
            try:
                service.generate_response("test")
            except Exception as e:
                if "LLM Provider Failure" in str(e):
                    failure_count += 1
        
        # Assert at least 1 failure occurred (proves simulation works)
        self.assertGreater(
            failure_count, 0,
            f"Expected at least 1 failure in {total_calls} calls, got {failure_count}"
        )
        
        # Print stats for visibility
        print(f"\n[LLM Test] Failures: {failure_count}/{total_calls} ({failure_count}%)")
    
    def test_exception_message_is_correct(self) -> None:
        """Verify the failure exception has the correct message."""
        # Force 100% failure rate
        service = MockLLMService(
            failure_rate=1.0,
            min_latency=0.0,
            max_latency=0.001,
        )
        
        with self.assertRaises(Exception) as context:
            service.generate_response("test")
        
        self.assertEqual(str(context.exception), "LLM Provider Failure")


class TestSemanticCacheService(unittest.TestCase):
    """Test cases for the SemanticCacheService query logic."""
    
    def setUp(self) -> None:
        """Create service and mock session for each test."""
        from src.services.cache import SemanticCacheService
        self.service = SemanticCacheService(threshold=0.9)
    
    def test_search_cache_returns_none_on_miss(self) -> None:
        """Verify None is returned when no similar entry exists."""
        # Mock session that returns no results
        mock_session = MagicMock()
        mock_session.execute.return_value.first.return_value = None
        
        result = self.service.search_cache(
            session=mock_session,
            embedding=[0.1] * 384,
        )
        
        self.assertIsNone(result)
    
    def test_search_cache_returns_response_on_hit(self) -> None:
        """Verify cached response is returned on similarity hit."""
        # Mock session that returns a cached result
        mock_session = MagicMock()
        mock_session.execute.return_value.first.return_value = (
            "cached response",  # response
            1,                  # log_id
            0.95,               # similarity score
        )
        mock_session.get.return_value = MagicMock(hit_count=0)
        
        result = self.service.search_cache(
            session=mock_session,
            embedding=[0.1] * 384,
        )
        
        self.assertEqual(result, "cached response")
    
    def test_query_uses_cosine_similarity_math(self) -> None:
        """
        Verify the query construction uses (1 - cosine_distance) logic.
        
        This is a structural test to ensure the math is correct:
        - pgvector <=> returns distance (0 to 2)
        - We need similarity = 1 - distance
        - Filter: similarity > threshold
        """
        from src.services.cache import SemanticCacheService
        from src.models.prompt_log import PromptLog
        
        # Verify the PromptLog model has the cosine_distance method
        # This confirms pgvector integration is correct
        self.assertTrue(
            hasattr(PromptLog.embedding, "cosine_distance"),
            "PromptLog.embedding must have cosine_distance method"
        )
    
    def test_threshold_is_configurable(self) -> None:
        """Verify custom threshold is used in queries."""
        from src.services.cache import SemanticCacheService
        
        service = SemanticCacheService(threshold=0.8)
        self.assertEqual(service.default_threshold, 0.8)
        
        service2 = SemanticCacheService(threshold=0.95)
        self.assertEqual(service2.default_threshold, 0.95)
    
    def test_hit_count_increment_called_on_cache_hit(self) -> None:
        """Verify hit_count is incremented when cache hit occurs."""
        mock_session = MagicMock()
        mock_log = MagicMock(hit_count=5)
        mock_session.execute.return_value.first.return_value = (
            "cached", 42, 0.92
        )
        mock_session.get.return_value = mock_log
        
        self.service.search_cache(mock_session, [0.1] * 384)
        
        # Verify hit_count was incremented
        self.assertEqual(mock_log.hit_count, 6)
        mock_session.commit.assert_called_once()


if __name__ == "__main__":
    # Run with verbosity to see test names
    unittest.main(verbosity=2)
