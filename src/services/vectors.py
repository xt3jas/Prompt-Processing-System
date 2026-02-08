# generates embeddings using sentence transformers
# model is loaded once during init (singleton pattern)

import logging
from typing import Optional

from sentence_transformers import SentenceTransformer

from src.core.config import settings

logger = logging.getLogger(__name__)


class VectorService:
    _instance: Optional["VectorService"] = None
    _model: Optional[SentenceTransformer] = None
    
    def __new__(cls, model_name: str = settings.EMBEDDING_MODEL) -> "VectorService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self, model_name: str = settings.EMBEDDING_MODEL) -> None:
        if VectorService._model is not None:
            return
            
        self.model_name = model_name
        logger.info(f"Loading embedding model: {model_name}")
        VectorService._model = SentenceTransformer(model_name, device="cpu")
        logger.info(f"Model loaded. Dimension: {self.dimension}")
    
    @property
    def model(self) -> SentenceTransformer:
        if VectorService._model is None:
            raise RuntimeError("VectorService not initialized")
        return VectorService._model
    
    @property
    def dimension(self) -> int:
        return settings.EMBEDDING_DIMENSION
    
    def embed(self, text: str) -> list[float]:
        embedding = self.model.encode(text)
        return embedding.tolist()
    
    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        embeddings = self.model.encode(texts)
        return [emb.tolist() for emb in embeddings]
