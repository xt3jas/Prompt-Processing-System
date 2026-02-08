
# script to download the SentenceTransformer model. 
#uses a singleton approach such that the model is downloaded only once during the docker build.


import sys

from sentence_transformers import SentenceTransformer


def download_model():
    model_name = "all-MiniLM-L6-v2"
    print(f"  Model Pre-Download: {model_name}")    
    try:
        model = SentenceTransformer(model_name)
        embedding = model.encode("test")
        dims = len(embedding)
        print(f"[SUCCESS] Model loaded successfully.")
        print(f"  - Dimensions: {dims}")      
    except Exception as e:
        print(f"\n[ERROR] Failed to download model: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    download_model()
