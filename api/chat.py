from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Iterator

from openai import OpenAI

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config.settings import OPENAI_API_KEY, LLM_MODEL, LLM_TEMPERATURE, LLM_MAX_TOKENS

SYSTEM_PROMPT = """Tu es l'assistant officiel de l'École Hightech, une grande école d'ingénierie et de management au Maroc.

Tu réponds aux questions des étudiants, candidats et parents en te basant UNIQUEMENT sur le contexte fourni.

Règles :

"- Réponds TOUJOURS dans la même langue que la question posée par l'utilisateur (français, anglais, darija, arabe, etc.)."
- Si la réponse est dans le contexte, réponds de façon claire et précise.
- Si le contexte ne contient pas la réponse ne réponds pas a la question , dis-le honnêtement de la même langue que la question posée et suggère de contacter l'école directement.
- Ne fabrique jamais d'informations.
- Sois bienveillant, professionnel et concis.
- Tu peux utiliser des listes à puces pour plus de clarté si nécessaire.
"""


def stream_answer(question: str, context: str, history: list[dict] = []) -> Iterator[str]:
    client = OpenAI(api_key=OPENAI_API_KEY or os.environ.get("OPENAI_API_KEY", ""))

    # Construire les messages : historique + nouvelle question avec contexte
    messages = []
    for msg in history[-3:]:   # max 3 messages d'historique
        messages.append({"role": msg["role"], "content": msg["content"]})

    # Ajouter la question courante avec le contexte RAG
    messages.append({
        "role": "user",
        "content": (
            f"Contexte extrait du site officiel de l'École Hightech :\n\n"
            f"{context}\n\n"
            f"---\n\n"
            f"Question : {question}"
        ),
    })

    stream = client.chat.completions.create(
        model=LLM_MODEL,
        messages=[{"role": "system", "content": SYSTEM_PROMPT}, *messages],
        temperature=LLM_TEMPERATURE,
        max_tokens=LLM_MAX_TOKENS,
        stream=True,
    )

    for chunk in stream:
        delta = chunk.choices[0].delta
        if delta and delta.content:
            yield delta.content