#!/usr/bin/env python3
"""
Sentence Transformer Model Pre-Download Script.

This script downloads and caches the embedding model during Docker build.
This prevents runtime downloads and potential timeouts.

Usage (in Dockerfile):
    RUN python scripts/download_model.py

Model: all-MiniLM-L6-v2
    - Dimension: 384
    - Size: ~80MB
    - Purpose: Fast, efficient semantic embeddings
"""

import os
import sys

# Suppress TensorFlow warnings during download
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"

from sentence_transformers import SentenceTransformer


def download_model(model_name: str = "all-MiniLM-L6-v2") -> bool:
    """
    Download and cache the sentence transformer model.
    
    Args:
        model_name: HuggingFace model identifier
        
    Returns:
        True if successful, False on error
    """
    print(f"[INFO] Downloading model: {model_name}")
    print("[INFO] This may take a few minutes on first run...")
    
    try:
        # Download and initialize the model
        model = SentenceTransformer(model_name)
        
        # Verify the model works with a test embedding
        test_embedding = model.encode("Hello, World!")
        
        print(f"[SUCCESS] Model downloaded and verified")
        print(f"  - Model: {model_name}")
        print(f"  - Embedding dimension: {len(test_embedding)}")
        print(f"  - Cache location: {model.get_module_path()}")
        
        return True
        
    except Exception as e:
        print(f"[ERROR] Failed to download model: {e}")
        return False


def main() -> int:
    """
    Main entry point.
    
    Returns:
        Exit code (0 for success, 1 for failure)
    """
    print("=" * 60)
    print("  Sentence Transformer Model Pre-Download")
    print("=" * 60)
    print()
    
    success = download_model()
    
    print()
    if success:
        print("[DONE] Model ready for use in worker container")
        return 0
    else:
        print("[FAILED] Model download failed")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
