from __future__ import annotations

import sys
from pathlib import Path
import json
import chromadb
from chromadb.config import Settings
from dotenv import load_dotenv
load_dotenv()

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config.settings import CHROMA_DIR, COLLECTION_NAME, PDF_DIR

from ingestion.loader   import load_pdf_documents_all as load_pdf_documents
from ingestion.chunker  import chunk_documents
from ingestion.embedder import embed_texts
from ingestion.metadata_enricher import enrich_documents

# ─────────────────────────────────────────────────────────────────────────────
# ChromaDB helpers
# ─────────────────────────────────────────────────────────────────────────────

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
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def store_chunks(chunks: list[dict], reset: bool = False) -> chromadb.Collection:
    client     = get_client()
    collection = get_collection(client, reset=reset)

    ids       = [c["id"]   for c in chunks]
    texts     = [c["text"] for c in chunks]
    metadatas = [
        {k: (str(v) if not isinstance(v, (str, int, float, bool)) else v)
         for k, v in c["metadata"].items()}
        for c in chunks
    ]

    vectors = embed_texts(texts)

    batch_size = 500
    for start in range(0, len(ids), batch_size):
        end = start + batch_size
        collection.upsert(
            ids        = ids      [start:end],
            embeddings = vectors  [start:end],
            documents  = texts    [start:end],
            metadatas  = metadatas[start:end],
        )
        print(
            f"[chroma] upsert batch {start // batch_size + 1} "
            f"({min(end, len(ids)) - start} chunks)"
        )

    total = collection.count()
    print(f"[chroma] ✅  Collection '{COLLECTION_NAME}' → {total} vecteurs stockés")
    return collection


# ─────────────────────────────────────────────────────────────────────────────
# Pipeline
# ─────────────────────────────────────────────────────────────────────────────

def run(reset: bool = True, pdf_dir: Path = PDF_DIR) -> None:
    print("\n" + "=" * 60)
    print("  HIGHTECH RAG — Phase 1 : Ingestion Pipeline")
    print("=" * 60 + "\n")

    # ── Step 1 · Parsing ─────────────────────────────────────────────────────
    # Extract raw text and tables from every PDF / image.
    print("── Étape 1 : Parsing — chargement et extraction ──")
    documents = load_pdf_documents(pdf_dir)

    text_docs  = sum(1 for d in documents if d["metadata"]["content_type"] == "text")
    table_docs = sum(1 for d in documents if d["metadata"]["content_type"] == "table")
    print(f"         {len(documents)} documents ({text_docs} texte · {table_docs} tableau)\n")

   

    documents = enrich_documents(documents)  # ← add this

    # ── Step 2 · Enrichment ──────────────────────────────────────────────────
    print("── Étape 2 : Enrichissement — chunking & métadonnées ──")
    chunks = chunk_documents(documents)

    text_chunks  = sum(1 for c in chunks if c["metadata"].get("content_type") == "text")
    table_chunks = sum(1 for c in chunks if c["metadata"].get("content_type") == "table")
    print(f"         {len(chunks)} chunks ({text_chunks} texte · {table_chunks} tableau)\n")
    
    chunks_path = Path("chunks_debug.json")
    with open(chunks_path, "w", encoding="utf-8") as f:
        json.dump(chunks, f, ensure_ascii=False, indent=2)
    print(f"[debug] Chunks sauvegardés → {chunks_path}")
    # ── Step 3 · Embedding & storage ─────────────────────────────────────────
    print("── Étape 3 : Embedding & stockage ChromaDB ──")
    store_chunks(chunks, reset=reset)

    print("\n✅  Phase 1 terminée — ChromaDB prêt pour la Phase 2 !\n")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-reset", action="store_true")
    parser.add_argument("--pdf-dir",  type=Path, default=PDF_DIR)
    args = parser.parse_args()
    run(reset=not args.no_reset, pdf_dir=args.pdf_dir)