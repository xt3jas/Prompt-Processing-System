"""
Vector Service - Embedding generation using Sentence Transformers.

This service generates 384-dimensional semantic embeddings using
the all-MiniLM-L6-v2 model. The model is loaded once at initialization
(singleton pattern) to avoid repeated loading overhead.

Critical Design Decisions:
1. Model loaded in __init__, not per-request
2. Explicit CPU device for Docker compatibility
3. Output converted to Python list (not numpy) for pgvector serialization
"""

import logging
from typing import Optional

from sentence_transformers import SentenceTransformer

from src.core.config import settings

logger = logging.getLogger(__name__)


class VectorService:
    """
    Embedding generation service using Sentence Transformers.
    
    The model is loaded once during initialization to avoid
    the 1-2 second loading overhead on each request.
    
    Attributes:
        model: The loaded SentenceTransformer model instance
        model_name: Name of the HuggingFace model being used
    """
    
    _instance: Optional["VectorService"] = None
    _model: Optional[SentenceTransformer] = None
    
    def __new__(cls, model_name: str = settings.EMBEDDING_MODEL) -> "VectorService":
        """
        Implement singleton pattern to reuse model across instances.
        
        This ensures the heavy model is loaded only once per process.
        """
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self, model_name: str = settings.EMBEDDING_MODEL) -> None:
        """
        Initialize the Vector Service with the specified model.
        
        Args:
            model_name: HuggingFace model identifier
                       (default: all-MiniLM-L6-v2)
        """
        # Skip re-initialization if model already loaded (singleton)
        if VectorService._model is not None:
            return
            
        self.model_name = model_name
        logger.info(f"Loading embedding model: {model_name}")
        
        # Load model on CPU for consistent behavior across environments
        # GPU would require CUDA setup in Docker which adds complexity
        VectorService._model = SentenceTransformer(model_name, device="cpu")
        
        logger.info(f"Model loaded successfully. Dimension: {self.dimension}")
    
    @property
    def model(self) -> SentenceTransformer:
        """Get the loaded model instance."""
        if VectorService._model is None:
            raise RuntimeError("VectorService not initialized")
        return VectorService._model
    
    @property
    def dimension(self) -> int:
        """Get the embedding dimension (384 for all-MiniLM-L6-v2)."""
        return settings.EMBEDDING_DIMENSION
    
    def embed(self, text: str) -> list[float]:
        """
        Generate embedding vector for the given text.
        
        Args:
            text: Input text to embed
            
        Returns:
            384-dimensional embedding as a Python list of floats
            
        Note:
            Output is explicitly converted from numpy array to Python list
            for compatibility with pgvector and SQLAlchemy serialization.
        """
        # Generate embedding (returns numpy array)
        embedding = self.model.encode(text)
        
        # Convert to Python list for pgvector compatibility
        # pgvector cannot serialize numpy arrays directly
        return embedding.tolist()
    
    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """
        Generate embeddings for multiple texts efficiently.
        
        Args:
            texts: List of input texts to embed
            
        Returns:
            List of 384-dimensional embeddings as Python lists
        """
        embeddings = self.model.encode(texts)
        return [emb.tolist() for emb in embeddings]
