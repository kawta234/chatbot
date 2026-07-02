from __future__ import annotations

import os
import time
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config.settings import OPENAI_API_KEY, EMBEDDING_MODEL

from openai import OpenAI

_client: OpenAI | None = None

def _get_client() -> OpenAI:
    global _client
    if _client is None:
        key = OPENAI_API_KEY or os.environ.get("OPENAI_API_KEY", "")
        if not key:
            raise EnvironmentError(
                "\n❌  OPENAI_API_KEY manquante.\n"
                "    Crée un fichier .env avec : OPENAI_API_KEY=sk-...\n"
            )
        _client = OpenAI(api_key=key)
    return _client


def embed_texts(texts: list[str], batch_size: int = 100) -> list[list[float]]:
    """
    Envoie les textes à OpenAI en batches de 100 et retourne les vecteurs.
    """
    client  = _get_client()
    vectors: list[list[float]] = []
    total_tokens = 0

    for i in range(0, len(texts), batch_size):
        batch    = texts[i : i + batch_size]
        attempt  = 0

        while attempt < 3:
            try:
                response = client.embeddings.create(
                    input=batch,
                    model=EMBEDDING_MODEL,
                )
                batch_vectors = [item.embedding for item in response.data]
                vectors.extend(batch_vectors)
                tokens = response.usage.total_tokens
                total_tokens += tokens
                cost   = tokens * 0.00000013   # $0.13 / 1M tokens
                print(
                    f"[embedder] batch {i//batch_size + 1}/{(len(texts)-1)//batch_size + 1} "
                    f"— {len(batch)} textes | {tokens} tokens | ~${cost:.5f}"
                )
                break   # succès
            except Exception as e:
                attempt += 1
                print(f"[embedder] ⚠️  Erreur batch {i//batch_size + 1}, tentative {attempt}/3 : {e}")
                time.sleep(2 ** attempt)

    total_cost = total_tokens * 0.00000013
    print(f"[embedder] ✅  {len(vectors)} vecteurs générés | {total_tokens} tokens | coût total ~${total_cost:.4f}")
    return vectors


def embed_query(query: str) -> list[float]:
    """
    Embed une seule question à la volée (Phase 2 — query pipeline).
    """
    client   = _get_client()
    response = client.embeddings.create(input=[query], model=EMBEDDING_MODEL)
    return response.data[0].embedding
