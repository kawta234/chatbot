from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ingestion.loader import load_pdf_documents_all
from ingestion.chunker import chunk_documents


def main() -> None:
    docs   = load_pdf_documents_all()
    chunks = chunk_documents(docs)

    tables = [c for c in chunks if c["metadata"]["content_type"] == "table"]

    print(f"\n{'═' * 60}")
    print(f"  {len(chunks)} chunks au total  |  {len(tables)} chunks tableau")
    print(f"{'═' * 60}\n")

    if not tables:
        print("⚠️  Aucun chunk tableau trouvé.")
        return

    for i, c in enumerate(tables, 1):
        meta = c["metadata"]
        print(f"┌── Tableau {i}/{len(tables)} {'─' * 40}")
        print(f"│  ID      : {c['id']}")
        print(f"│  Source  : {meta['source']}  |  page {meta['page']}")
        print(f"│  Méthode : {meta['method']}")
        print(f"│  Chars   : {len(c['text'])}")
        print(f"└{'─' * 50}")
        print(c["text"])
        print()


if __name__ == "__main__":
    main()