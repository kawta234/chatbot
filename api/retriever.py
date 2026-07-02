from __future__ import annotations

import os
import sys
from pathlib import Path

import chromadb
from chromadb.config import Settings
from openai import OpenAI

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config.settings import CHROMA_DIR, COLLECTION_NAME, TOP_K, MIN_SCORE
from ingestion.embedder import embed_query


_collection: chromadb.Collection | None = None


def get_collection() -> chromadb.Collection:
    global _collection
    if _collection is None:
        client = chromadb.PersistentClient(
            path=str(CHROMA_DIR),
            settings=Settings(anonymized_telemetry=False),
        )
        _collection = client.get_collection(
            name=COLLECTION_NAME,
            embedding_function=None,
        )
        print(f"[retriever] Collection chargée — {_collection.count()} vecteurs")
    return _collection

"""
def rewrite_query(question: str, history: list[dict]) -> str:
    
    Reformule la question en une requête de recherche autonome et claire,
    en tenant compte du contexte conversationnel.
    
    if not history:
        return question

    client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))

    # 2 derniers échanges seulement
    last = history[-4:]  # [-0:] = toute la liste, probablement un bug aussi
    conv = "\n".join(
        f"{m['role'].upper()}: {m['content'][:120]}" for m in last
    )

    resp = client.chat.completions.create(
        model="gpt-4.1",
        max_tokens=60,          # une reformulation n'a pas besoin de plus
        temperature=0,
        messages=[
            {
                "role": "system",
                 "content": (
                    "tu es un assistant qui repond strictement à la question posée en se basant  sur le contexte données] "
                    "Essay de repondre juste à la question posée avec un minimum de mots. "
                    "Ne réponds JAMAIS à partir de tes connaissances générales. " 
                    "Ne répond jamais si le contexte ne contient pas la réponse; ou il n'ya pas de contexte."
                     "Ne dis jamais si l'info existe ou non."
                    
                ),
            },
            {
                "role": "user",
                "content": f"Conversation précédente :\n{conv}\n\nNouvelle question : {question}\n\nRequête de recherche :",
            },
        ],
    )

    rewritten = resp.choices[0].message.content.strip()

    # Garde-fou : si le LLM a quand même répondu (trop long ou multiligne)
    if len(rewritten) > 120 or "\n" in rewritten:
        print(f"[retriever] rewrite ignoré (LLM a répondu), fallback sur question originale")
        rewritten = question

    print(f"[retriever] rewrite: '{question}' → '{rewritten}'")
    return rewritten
"""
def retrieve(question: str, history: list[dict] = [], top_k: int = TOP_K) -> list[dict]:
    
    vector     = embed_query(question)  # question directe, sans rewrite
    collection = get_collection()

    results = collection.query(
        query_embeddings=[vector],
        n_results=top_k,
        include=["documents", "metadatas", "distances"],
    )

    chunks = []
    for doc, meta, dist in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        score = 1 - dist
        if score < MIN_SCORE:
            continue
        chunks.append({
            "text":    doc,
            "source":  meta.get("source", ""),
            "titre":   meta.get("titre", ""),
            "section": meta.get("section", ""),
            "score":   round(score, 3),
        })
    print(f"[question] {question}")
    print("\n── Chunks récupérés ──────────────────────────────")
    for i, c in enumerate(chunks, 1):
        print(f"[{i}] score={c['score']} | {c['titre']} | {c['section'][:60]}")
        print(f"     {c['text'][:150]}...")
    print("──────────────────────────────────────────────────\n")

    return chunks

def build_context(chunks: list[dict]) -> str:
    if not chunks:
        return "Aucun document pertinent trouvé."
    parts = []
    for c in chunks:
        parts.append(
            f"{c['titre']}\n{c['text']}"
        )

    return "\n\n---\n\n".join(parts)