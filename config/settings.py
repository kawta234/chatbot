import os
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()
PDF_DIR = Path(__file__).resolve().parents[1] / "data" / "pdfs"

# OpenAI
OPENAI_API_KEY: str    = os.getenv("OPENAI_API_KEY", "")
EMBEDDING_MODEL: str   = "text-embedding-3-small"

# LLM
LLM_MODEL: str         = "gpt-4.1"
LLM_TEMPERATURE: float = 0.2
LLM_MAX_TOKENS: int    = 800

# ChromaDB
CHROMA_DIR: Path       = Path("data/chroma_db")
COLLECTION_NAME: str   = "hightech_rag"

# Chunking
CHUNK_SIZE: int    = 350  
CHUNK_OVERLAP: int = 70   

# Retrieval  
TOP_K: int         = 10   
MIN_SCORE: float   = 0.25  




# Données source
SCRAPED_JSON: Path     = Path("data/hightech_data_complet.json")