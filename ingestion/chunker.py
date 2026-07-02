from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config.settings import CHUNK_SIZE, CHUNK_OVERLAP

from langchain_text_splitters import RecursiveCharacterTextSplitter


_splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    separators=["\n\n", "\n", ". ", ", ", " ", ""],
    length_function=len,
)

# Minimum meaningful chunk length for regular text
MIN_CHUNK_LEN = 120


# ─────────────────────────────────────────────────────────────────────────────
# STEP 1 — PARSING  (split raw text into candidate chunks)
# ─────────────────────────────────────────────────────────────────────────────

def parse_chunks(text: str, content_type: str) -> list[str]:
    """
    Tables are kept whole (no splitting — splitting a markdown table
    destroys its structure and makes it unreadable by the embedder).
    Regular text goes through the recursive character splitter.
    """
    if content_type == "table":
        return [text]
    return _splitter.split_text(text)


# ─────────────────────────────────────────────────────────────────────────────
# STEP 2 — ENRICHMENT  (filter noise, inject context, tag metadata)
# ─────────────────────────────────────────────────────────────────────────────

# 2-a  Noise detection ────────────────────────────────────────────────────────

def is_noise(text: str, content_type: str) -> bool:
    """
    Detect chunks that are pure OCR garbage.
    Tables bypass the noise filter — a short table is still meaningful.
    """
    if content_type == "table":
        return False

    words = text.split()
    if len(words) < 3:
        return True

    alpha_chars = sum(c.isalpha() for c in text)
    if len(text) > 0 and alpha_chars / len(text) < 0.4:
        return True

    single_chars = sum(1 for w in words if len(w) == 1)
    if len(words) > 0 and single_chars / len(words) > 0.4:
        return True

    return False


# 2-b  Context injection ──────────────────────────────────────────────────────

def _strip_loader_header(text: str) -> str:
    """
    Supprime le header ajouté par le loader ('[Source: X | Page Y]' ou
    '[X | p.Y]') pour éviter le double-header après injection de contexte.
    Le header occupe toujours la première ligne.
    """
    lines = text.split("\n", 1)
    first = lines[0].strip()

    # Formats possibles du loader :
    #   [Source: titre | Page N]
    #   [titre | p.N]
    if (first.startswith("[Source:") or first.startswith("[")) and first.endswith("]"):
        return lines[1].strip() if len(lines) > 1 else ""

    return text


def inject_context(chunk_text: str, metadata: dict) -> str:
    """
    Construit un header uniforme pour chaque chunk.

    Format texte  : [titre | p.N] contenu...
    Format tableau: [TABLE | titre | p.N]\n|col|col|...

    Le header du loader est retiré avant injection pour éviter la duplication.
    Les tableaux reçoivent toujours le marqueur [TABLE] même s'ils avaient
    déjà un header [Source:...], ce qui permet à l'embedder de les pondérer
    différemment.
    """
    titre        = metadata.get("titre", "")
    page         = metadata.get("page", "")
    content_type = metadata.get("content_type", "text")

    # Retire le header du loader quelle que soit la source
    body = _strip_loader_header(chunk_text)

    if content_type == "table":
        return f"[TABLE | {titre} | p.{page}]\n{body}"

    return f"[{titre} | p.{page}] {body}"


# 2-c  Metadata extraction ────────────────────────────────────────────────────

def build_chunk_metadata(base_metadata: dict, chunk_index: int) -> dict:
    return {
        **base_metadata,
        "chunk_index":  chunk_index,
        "content_type": base_metadata.get("content_type", "text"),
    }


# ─────────────────────────────────────────────────────────────────────────────
# MAIN ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────

def chunk_documents(documents: list[dict]) -> list[dict]:
    """
    Pipeline:
      1. Parse  → split text into candidate chunks (tables kept whole).
      2. Enrich → filter noise, inject context header, tag metadata.
    """
    all_chunks:  list[dict] = []
    global_index = 0
    skipped      = 0
    table_chunks = 0
    text_chunks  = 0

    for doc in documents:
        text         = doc["text"]
        metadata     = doc["metadata"]
        content_type = metadata.get("content_type", "text")

        # ── Step 1: Parsing ──────────────────────────────────────────────────
        splits = parse_chunks(text, content_type)

        for i, split in enumerate(splits):
            split = split.strip()

            # ── Step 2: Enrichment ───────────────────────────────────────────

            # 2-a  Length filter (tables are exempt)
            if content_type != "table" and len(split) < MIN_CHUNK_LEN:
                skipped += 1
                continue
            real_words = [w for w in split.split() if len(w) > 2 and any(c.isalpha() for c in w)]
            if len(real_words) < 5 and content_type != "table":
               skipped += 1
               continue
            # 2-b  Noise filter (tables are exempt)
            if is_noise(split, content_type):
                skipped += 1
                continue

            # 2-c  Context injection (header uniforme, sans doublon)
            enriched = inject_context(split, metadata)

            # 2-d  Metadata
            chunk_meta = build_chunk_metadata(metadata, chunk_index=i)

            all_chunks.append({
                "id":       f"{metadata['source']}__c{global_index}",
                "text":     enriched,
                "metadata": chunk_meta,
            })

            global_index += 1
            if content_type == "table":
                table_chunks += 1
            else:
                text_chunks += 1

    print(
        f"[chunker] ✅  {len(documents)} documents → {len(all_chunks)} chunks "
        f"({text_chunks} texte · {table_chunks} tableau · {skipped} fragments ignorés)"
    )
    return all_chunks