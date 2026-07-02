from __future__ import annotations

import re
import sys
from pathlib import Path

import pdfplumber
import pytesseract
from pdf2image import convert_from_path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config.settings import PDF_DIR

POPPLER_PATH     = r"C:\poppler\poppler-26.02.0\Library\bin"
OCR_LANG         = "fra"
OCR_DPI          = 300
OCR_THRESHOLD    = 50
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tiff", ".bmp", ".webp"}

# Minimum cells a pdfplumber table must have to be kept
MIN_TABLE_CELLS  = 4


# ─────────────────────────────────────────────────────────────────────────────
# STEP 1 — PARSING  (raw → structured text / table objects)
# ─────────────────────────────────────────────────────────────────────────────

def parse_native_text(page) -> str:
    """Extract text layer directly from a pdfplumber page."""
    return (page.extract_text() or "").strip()


def parse_native_tables(page) -> list[list[list[str | None]]]:
    """
    Extract all tables detected by pdfplumber on a page.
    Returns a list of tables; each table is a list of rows; each row is a list of cells.
    """
    try:
        return page.extract_tables() or []
    except Exception:
        return []


def parse_ocr_text(pdf_path: Path, page_num: int) -> str:
    """Fall back to Tesseract full-page OCR when the native text layer is sparse."""
    try:
        images = convert_from_path(
            str(pdf_path),
            dpi=OCR_DPI,
            first_page=page_num,
            last_page=page_num,
            poppler_path=POPPLER_PATH,
        )
        if images:
            config = r"--oem 3 --psm 6"
            return pytesseract.image_to_string(
                images[0], lang=OCR_LANG, config=config
            ).strip()
    except Exception as e:
        print(f"[loader]    OCR échoué page {page_num} : {e}")
    return ""


# ─────────────────────────────────────────────────────────────────────────────
# FIX 1 — Regroupement par position visuelle (X/Y) au lieu de line_num
# ─────────────────────────────────────────────────────────────────────────────

def _cluster_positions(positions: list[int], gap: float) -> list[float]:
    """Regroupe les positions X proches en colonnes."""
    if not positions:
        return []
    clusters = [[positions[0]]]
    for x in positions[1:]:
        if x - clusters[-1][-1] < gap:
            clusters[-1].append(x)
        else:
            clusters.append([x])
    return [sum(c) / len(c) for c in clusters]


def _ocr_table_from_image(img: Image.Image) -> str | None:
    """
    Reconstruit un tableau depuis une image PIL via Tesseract.

    Stratégie :
      1. Récupère les bounding boxes mot par mot (image_to_data).
      2. Groupe les mots par ligne visuelle (tolérance sur Y).
      3. Trie chaque ligne par X → ordre naturel des colonnes.
      4. Détecte les colonnes par clustering des positions X.
      5. Aligne chaque mot dans sa colonne → markdown.
    """
    try:
        data = pytesseract.image_to_data(
            img,
            lang=OCR_LANG,
            config=r"--oem 3 --psm 6",
            output_type=pytesseract.Output.DICT,
        )

        # Collecte des mots avec position
        words = []
        for i in range(len(data["text"])):
            word = data["text"][i].strip()
            conf = int(data["conf"][i])
            if not word or conf < 30:
                continue
            words.append({
                "text": word,
                "x":    data["left"][i],
                "y":    data["top"][i],
                "h":    data["height"][i],
            })

        if not words:
            return None

        # Tolérance verticale = moitié de la hauteur moyenne d'un mot
        avg_h     = sum(w["h"] for w in words) / len(words)
        tolerance = avg_h * 0.6

        # Groupement par ligne visuelle
        rows: list[list[dict]] = []
        for word in sorted(words, key=lambda w: w["y"]):
            placed = False
            for row in rows:
                if abs(word["y"] - row[0]["y"]) < tolerance:
                    row.append(word)
                    placed = True
                    break
            if not placed:
                rows.append([word])

        # Tri par X à l'intérieur de chaque ligne
        rows = [sorted(r, key=lambda w: w["x"]) for r in rows]

        # Heuristique : au moins 2 lignes avec 2+ cellules
        multi_cell = sum(1 for r in rows if len(r) > 1)
        if multi_cell < 2 or len(rows) < 2:
            return None

        # Détection des colonnes par clustering des positions X
        all_x         = sorted(set(w["x"] for r in rows for w in r))
        col_positions = _cluster_positions(all_x, gap=avg_h * 2)
        ncols         = len(col_positions)

        if ncols < 2:
            return None

        def assign_col(x: int) -> int:
            return min(range(ncols), key=lambda i: abs(col_positions[i] - x))

        # Construction des lignes alignées
        md_rows = []
        for row in rows:
            cells = [""] * ncols
            for w in row:
                c        = assign_col(w["x"])
                cells[c] = (cells[c] + " " + w["text"]).strip()
            md_rows.append(cells)

        header    = "| " + " | ".join(md_rows[0]) + " |"
        separator = "| " + " | ".join(["---"] * ncols) + " |"
        body      = "\n".join("| " + " | ".join(r) + " |" for r in md_rows[1:])
        result    = "\n".join([header, separator, body])

        # Filtre qualité : rejeter les faux tableaux OCR (photos, infographies)
        if not is_ocr_table_meaningful(result):
            return None

        return result

    except Exception as e:
        print(f"[loader]    OCR table (image) échoué : {e}")
        return None


def parse_ocr_table(pdf_path: Path, page_num: int) -> str | None:
    """
    Même logique que _ocr_table_from_image mais à partir d'un PDF scanné.
    Convertit la page en image puis délègue à _ocr_table_from_image.
    """
    try:
        images = convert_from_path(
            str(pdf_path),
            dpi=OCR_DPI,
            first_page=page_num,
            last_page=page_num,
            poppler_path=POPPLER_PATH,
        )
        if not images:
            return None
        return _ocr_table_from_image(images[0])
    except Exception as e:
        print(f"[loader]    OCR table échoué page {page_num} : {e}")
        return None


# ─────────────────────────────────────────────────────────────────────────────
# STEP 2 — ENRICHMENT  (add metadata, remove noise)
# ─────────────────────────────────────────────────────────────────────────────

def extract_content_type(is_table: bool) -> str:
    return "table" if is_table else "text"


def extract_extraction_method(native_len: int, is_table: bool, ocr_fallback: bool) -> str:
    if is_table and ocr_fallback:
        return "ocr_table"
    if is_table:
        return "native_table"
    if ocr_fallback:
        return "ocr_text"
    return "native_text"


def clean_text(text: str) -> str:
    """Basic whitespace normalisation."""
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return text.strip()


def fix_ocr_layout(text: str) -> str:
    """
    Repairs broken OCR output from slide/column layouts.
    """
    lines  = text.split("\n")
    result: list[str] = []
    buffer: list[str] = []

    for line in lines:
        stripped = line.strip()

        if not stripped:
            if buffer:
                result.append(" ".join(buffer))
                buffer = []
            result.append("")
            continue

        is_fragment = (
            len(stripped) < 40
            and not stripped.endswith((".", ":", "?", "!", ";"))
            and not re.match(r"^\d+[eè]", stripped)
        )

        if is_fragment:
            buffer.append(stripped)
        else:
            if buffer:
                buffer.append(stripped)
                result.append(" ".join(buffer))
                buffer = []
            else:
                result.append(stripped)

    if buffer:
        result.append(" ".join(buffer))

    return "\n".join(result).strip()


def table_to_markdown(raw_table: list[list[str | None]]) -> str:
    """
    Convert a pdfplumber table (list-of-rows) to a clean markdown table string.
    """
    def fmt(cell) -> str:
        if cell is None:
            return "-"
        return re.sub(r"\s+", " ", str(cell)).strip() or "-"

    rows = [[fmt(cell) for cell in row] for row in raw_table if any(c for c in row)]

    if not rows:
        return ""

    max_cols = max(len(r) for r in rows)
    rows     = [r + ["-"] * (max_cols - len(r)) for r in rows]

    header    = "| " + " | ".join(rows[0]) + " |"
    separator = "| " + " | ".join(["---"] * max_cols) + " |"
    body      = "\n".join("| " + " | ".join(r) + " |" for r in rows[1:])

    return "\n".join([header, separator, body]) if body else "\n".join([header, separator])


# ─────────────────────────────────────────────────────────────────────────────
# FIX 2 — Filtres de qualité pour les tableaux
# ─────────────────────────────────────────────────────────────────────────────

# Caractères parasites typiques du bruit OCR sur photos/infographies
_NOISE_CHARS = set("|;%*@#^~`°•·–—\\/<>{}[]()=+_'\",.!?")
_MIN_WORD_LEN = 2  # un "mot" utile fait au moins 2 caractères


def _cell_is_noise(cell: str) -> bool:
    """Retourne True si la cellule ne contient que du bruit OCR."""
    cell = cell.strip()
    if not cell:
        return True
    # Cellule = 1 seul caractère spécial
    if len(cell) == 1 and cell in _NOISE_CHARS:
        return True
    # Cellule = uniquement des caractères spéciaux
    alpha_num = sum(c.isalnum() for c in cell)
    if alpha_num == 0:
        return True
    return False


def is_ocr_table_meaningful(md_table: str) -> bool:
    """
    Filtre les faux tableaux OCR produits sur des pages photo/infographie.

    Critères de rejet :
      1. Trop de cellules vides  (> 70 % de toutes les cellules)
      2. Trop de cellules bruit  (> 50 % des cellules non-vides)
      3. Trop de colonnes        (> 15) → tableau explosé
      4. Pas assez de mots réels (< 5 mots de longueur ≥ 2)
    """
    lines = [l for l in md_table.splitlines() if l.startswith("|") and "---" not in l]
    if not lines:
        return False

    all_cells: list[str] = []
    for line in lines:
        cells = [c.strip() for c in line.strip("|").split("|")]
        all_cells.extend(cells)

    if not all_cells:
        return False

    total      = len(all_cells)
    empty      = sum(1 for c in all_cells if not c)
    noise      = sum(1 for c in all_cells if c and _cell_is_noise(c))
    non_empty  = total - empty

    # Critère 1 : trop vide
    if empty / total > 0.70:
        return False

    # Critère 2 : trop de bruit parmi les cellules non-vides
    if non_empty > 0 and noise / non_empty > 0.50:
        return False

    # Critère 3 : trop de colonnes (tableau explosé)
    max_cols = max(
        len(line.strip("|").split("|"))
        for line in lines
    )
    if max_cols > 15:
        return False

    # Critère 4 : pas assez de mots réels
    real_words = [
        w for c in all_cells if c
        for w in c.split()
        if len(w) >= _MIN_WORD_LEN and any(ch.isalnum() for ch in w)
    ]
    if len(real_words) < 5:
        return False

    return True


def is_table_meaningful(raw_table: list[list[str | None]]) -> bool:
    """
    Rejette les tableaux vides ou ceux où pdfplumber a explosé chaque mot
    en cellule séparée (ex: | Frais | de | Scolarité | avec 12 colonnes).
    """
    cells = [c for row in raw_table for c in row if c and str(c).strip()]

    if len(cells) < MIN_TABLE_CELLS:
        return False

    # Rejeter si trop de colonnes pour trop peu de contenu réel
    max_cols = max((len(row) for row in raw_table), default=0)
    if max_cols > 10 and len(cells) / max_cols < 1.5:
        return False

    return True


def enrich_structure(text: str, source_name: str, page_num: int) -> str:
    return f"[Source: {source_name} | Page {page_num}]\n{text}"


# ─────────────────────────────────────────────────────────────────────────────
# PAGE-LEVEL EXTRACTION
# ─────────────────────────────────────────────────────────────────────────────

def extract_page_text(pdf_path: Path, page, page_num: int) -> tuple[str, bool]:
    native = parse_native_text(page)
    if len(native) >= OCR_THRESHOLD:
        return native, False
    ocr = parse_ocr_text(pdf_path, page_num)
    return (ocr if len(ocr) > len(native) else native), True


def extract_page_tables(
    pdf_path: Path, page, page_num: int
) -> list[tuple[str, bool]]:
    """
    Retourne [(markdown, used_ocr), ...] pour chaque tableau trouvé sur la page.

    FIX 3 : on tente l'OCR table même si pdfplumber a trouvé des tableaux,
    mais seulement si tous les tableaux natifs ont été rejetés par is_table_meaningful.
    """
    results: list[tuple[str, bool]] = []

    # --- tableaux natifs pdfplumber ---
    native_tables = parse_native_tables(page)
    for tbl in native_tables:
        if is_table_meaningful(tbl):
            md = table_to_markdown(tbl)
            if md:
                results.append((md, False))

    # --- fallback OCR table ---
    # Déclenché si : aucun tableau natif valide ET page scannée (peu de texte natif)
    if not results:
        native_text_len    = len(parse_native_text(page))
        page_looks_scanned = native_text_len < OCR_THRESHOLD
        if page_looks_scanned:
            ocr_md = parse_ocr_table(pdf_path, page_num)
            if ocr_md:
                results.append((ocr_md, True))

    return results


# ─────────────────────────────────────────────────────────────────────────────
# LOADERS
# ─────────────────────────────────────────────────────────────────────────────

def load_pdf_documents(pdf_dir: Path) -> list[dict]:
    documents: list[dict] = []
    pdf_files = sorted(pdf_dir.glob("*.pdf"))

    for pdf_path in pdf_files:
        print(f"[loader] {pdf_path.name}")
        try:
            with pdfplumber.open(pdf_path) as pdf:
                total_pages = len(pdf.pages)

                for i, page in enumerate(pdf.pages):
                    page_num = i + 1

                    # ── 1. Text document ──────────────────────────────────────
                    raw_text, text_used_ocr = extract_page_text(pdf_path, page, page_num)
                    text = clean_text(raw_text)
                    text = fix_ocr_layout(text)

                    if len(text) >= 20:
                        text   = enrich_structure(text, pdf_path.stem, page_num)
                        method = extract_extraction_method(
                            len(raw_text), is_table=False, ocr_fallback=text_used_ocr
                        )
                        print(
                            f"[loader]    page {page_num}/{total_pages}"
                            f" — {method} ({len(text)} chars)"
                        )
                        documents.append({
                            "text": text,
                            "metadata": {
                                "source":       pdf_path.name,
                                "titre":        pdf_path.stem,
                                "section":      "pdf",
                                "type":         "pdf",
                                "content_type": extract_content_type(is_table=False),
                                "method":       method,
                                "langue":       "fr",
                                "page":         page_num,
                                "total_pages":  total_pages,
                            },
                        })
                    else:
                        print(f"[loader]    page {page_num}/{total_pages} — vide, ignorée")

                    # ── 2. Table documents ────────────────────────────────────
                    tables = extract_page_tables(pdf_path, page, page_num)
                    for t_idx, (tbl_md, tbl_ocr) in enumerate(tables):
                        tbl_text = enrich_structure(tbl_md, pdf_path.stem, page_num)
                        method_t = extract_extraction_method(
                            0, is_table=True, ocr_fallback=tbl_ocr
                        )
                        print(
                            f"[loader]    page {page_num}/{total_pages}"
                            f" — {method_t} table {t_idx + 1} ({len(tbl_text)} chars)"
                        )
                        documents.append({
                            "text": tbl_text,
                            "metadata": {
                                "source":       pdf_path.name,
                                "titre":        pdf_path.stem,
                                "section":      "pdf",
                                "type":         "pdf",
                                "content_type": extract_content_type(is_table=True),
                                "method":       method_t,
                                "table_index":  t_idx,
                                "langue":       "fr",
                                "page":         page_num,
                                "total_pages":  total_pages,
                            },
                        })

        except Exception as exc:
            print(f"[loader] Erreur {pdf_path.name} : {exc}")

    return documents


# ─────────────────────────────────────────────────────────────────────────────
# FIX 4 — load_image_documents : ajout extraction tableau
# ─────────────────────────────────────────────────────────────────────────────

def load_image_documents(pdf_dir: Path) -> list[dict]:
    documents: list[dict] = []
    image_files = sorted(
        f for f in pdf_dir.iterdir()
        if f.suffix.lower() in IMAGE_EXTENSIONS
    )

    for img_path in image_files:
        print(f"[loader] {img_path.name}")
        try:
            img = Image.open(img_path)

            # Upscale si trop petite pour un bon OCR
            if img.width < 1200:
                scale = 1200 / img.width
                img   = img.resize(
                    (int(img.width * scale), int(img.height * scale)),
                    Image.LANCZOS,
                )

            config = r"--oem 3 --psm 6"

            # ── Texte brut ────────────────────────────────────────────────────
            raw  = pytesseract.image_to_string(img, lang=OCR_LANG, config=config).strip()
            text = clean_text(fix_ocr_layout(raw))
            text = enrich_structure(text, img_path.stem, 1)

            if len(text) >= 20:
                print(f"[loader]    ocr_text ({len(text)} chars)")
                documents.append({
                    "text": text,
                    "metadata": {
                        "source":       img_path.name,
                        "titre":        img_path.stem,
                        "section":      "image",
                        "type":         "image",
                        "content_type": extract_content_type(is_table=False),
                        "method":       "ocr_text",
                        "langue":       "fr",
                        "page":         1,
                        "total_pages":  1,
                    },
                })
            else:
                print("[loader]    texte vide après OCR, ignoré")

            # ── Tableau OCR (nouveau) ─────────────────────────────────────────
            ocr_md = _ocr_table_from_image(img)
            if ocr_md:
                tbl_text = enrich_structure(ocr_md, img_path.stem, 1)
                print(f"[loader]    ocr_table ({len(tbl_text)} chars)")
                documents.append({
                    "text": tbl_text,
                    "metadata": {
                        "source":       img_path.name,
                        "titre":        img_path.stem,
                        "section":      "image",
                        "type":         "image",
                        "content_type": extract_content_type(is_table=True),
                        "method":       "ocr_table",
                        "table_index":  0,
                        "langue":       "fr",
                        "page":         1,
                        "total_pages":  1,
                    },
                })
            else:
                print("[loader]    pas de tableau détecté dans l'image")

        except Exception as exc:
            print(f"[loader] Erreur {img_path.name} : {exc}")

    return documents


def load_pdf_documents_all(pdf_dir: Path = PDF_DIR) -> list[dict]:
    if not pdf_dir.exists():
        print(f"[loader] Dossier introuvable : {pdf_dir}")
        return []

    pdf_docs   = load_pdf_documents(pdf_dir)
    image_docs = load_image_documents(pdf_dir)
    all_docs   = pdf_docs + image_docs

    text_count  = sum(1 for d in all_docs if d["metadata"]["content_type"] == "text")
    table_count = sum(1 for d in all_docs if d["metadata"]["content_type"] == "table")
    print(
        f"[loader] {len(all_docs)} documents chargés "
        f"({text_count} texte · {table_count} tableau · {len(image_docs)} image(s))"
    )
    return all_docs


if __name__ == "__main__":
    docs = load_pdf_documents_all()
    if docs:
        print(f"\nExemple :\n{docs[0]['text'][:300]}")
        print(f"Metadata : {docs[0]['metadata']}")