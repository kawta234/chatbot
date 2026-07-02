from __future__ import annotations

import sys
from pathlib import Path

import chromadb
from chromadb.config import Settings
from dotenv import load_dotenv
load_dotenv()
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config.settings import CHROMA_DIR, COLLECTION_NAME
from ingestion.loader   import load_scraped_json

from ingestion.chunker  import chunk_documents
from ingestion.embedder import embed_texts


# ── ChromaDB helpers ──────────────────────────────────────────────────────────

def get_client() -> chromadb.ClientAPI:
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(
        path=str(CHROMA_DIR),
        settings=Settings(anonymized_telemetry=False),
    )


def get_collection(client: chromadb.ClientAPI, reset: bool = False) -> chromadb.Collection:
    if reset:
        try:
            client.delete_collection(COLLECTION_NAME)
            print(f"[chroma] 🗑️   Collection '{COLLECTION_NAME}' supprimée")
        except Exception:
            pass

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )
    return collection


def store_chunks(chunks: list[dict], reset: bool = False) -> chromadb.Collection:
    """
    Insère tous les chunks dans ChromaDB.
    Upsert par batches de 500 (limite de l'API ChromaDB).
    """
    client     = get_client()
    collection = get_collection(client, reset=reset)

    ids        = [c["id"]   for c in chunks]
    texts      = [c["text"] for c in chunks]
    metadatas  = []

    # ChromaDB n'accepte que str | int | float | bool dans les métadonnées
    for c in chunks:
        meta = {k: (str(v) if not isinstance(v, (str, int, float, bool)) else v)
                for k, v in c["metadata"].items()}
        metadatas.append(meta)

    # Générer les embeddings
    vectors = embed_texts(texts)

    # Upsert par batches de 500
    batch_size = 500
    for start in range(0, len(ids), batch_size):
        end = start + batch_size
        collection.upsert(
            ids        = ids       [start:end],
            embeddings = vectors   [start:end],
            documents  = texts     [start:end],
            metadatas  = metadatas [start:end],
        )
        print(f"[chroma] upsert batch {start//batch_size + 1} "
              f"({min(end, len(ids)) - start} chunks)")

    total = collection.count()
    print(f"[chroma] ✅  Collection '{COLLECTION_NAME}' → {total} vecteurs stockés")
    return collection


# ── Pipeline principal ────────────────────────────────────────────────────────

def run(reset: bool = True) -> None:
    print("\n" + "="*55)
    print("  HIGHTECH RAG — Phase 1 : Ingestion Pipeline")
    print("="*55 + "\n")

    # Étape 1 — Charger le JSON du scraper
    print("── Étape 1 : Chargement du JSON ──")
    documents = load_scraped_json()

    # Étape 2 — Chunking
    print("\n── Étape 2 : Chunking ──")
    chunks = chunk_documents(documents)

    # Étape 3 — Embedding + stockage ChromaDB
    print("\n── Étape 3 : Embedding & stockage ChromaDB ──")
    store_chunks(chunks, reset=reset)

    print("\n✅  Phase 1 terminée — ChromaDB prêt pour la Phase 2 !\n")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Phase 1 — Ingestion pipeline Hightech RAG")
    parser.add_argument(
        "--no-reset",
        action="store_true",
        help="Ajouter aux vecteurs existants au lieu de recréer la collection",
    )
    args = parser.parse_args()
    run(reset=not args.no_reset)
