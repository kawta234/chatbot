# Hightech RAG — Phase 1 : Ingestion Pipeline

## Structure du projet

```
hightech-rag/
├── data/
│   ├── hightech_data_complet.json   ← TON fichier JSON (scraper)
│   └── chroma_db/                   ← Auto-généré par le pipeline
├── ingestion/
│   ├── loader.py          # Charge et normalise le JSON
│   ├── chunker.py         # Découpe en chunks (500 car, 80 overlap)
│   ├── embedder.py        # OpenAI text-embedding-3-large
│   └── store_to_chroma.py # Lance tout + stocke dans ChromaDB
├── config/
│   └── settings.py        # Configuration centrale
├── .env                   # Ta clé OpenAI (à créer)
└── requirements.txt
```

## Installation & lancement

### 1. Installer les dépendances
```bash
pip install -r requirements.txt
```

> Si tu utilises l'OCR pour des PDF scannés, installe aussi le binaire Tesseract OCR.
> Sur Windows, télécharge-le depuis https://github.com/tesseract-ocr/tesseract et ajoute-le à ton `PATH`.

### 2. Créer le fichier .env
```bash
cp .env.example .env
# Ouvre .env et colle ta clé OpenAI
```

### 3. Placer le JSON du scraper
```
Copie hightech_data_complet.json dans le dossier data/
```

### 4. Lancer la Phase 1
```bash
python -m ingestion.store_to_chroma
```

C'est tout. ChromaDB est créé localement dans `data/chroma_db/`.

---

## Ce que fait le pipeline

```
hightech_data_complet.json
        ↓  loader.py       (32 pages → ~150 documents)
        ↓  chunker.py      (~150 docs → ~400 chunks)
        ↓  embedder.py     (OpenAI text-embedding-3-large, ~$0.02)
        ↓  store_to_chroma (ChromaDB local, HNSW cosine)
        ✅  Prêt pour la Phase 2
```

## Coût estimé

| Opération                        | Coût       |
|----------------------------------|------------|
| Ingestion initiale (~150K tokens)| ~$0.02     |
| 1 000 requêtes/jour pendant 1 an | ~$2.37     |
| **Total année 1**                | **< $3**   |

# Hightech RAG — Phase 2 : API + Frontend

## Structure

```
hightech-rag/
├── api/
│   ├── main.py        # FastAPI — endpoint POST /chat/stream (SSE)
│   ├── retriever.py   # ChromaDB query → top-5 chunks
│   └── chat.py        # GPT-4.1-mini streaming
├── frontend/
│   └── index.html     # Interface HTML/JS — ouvre dans le navigateur
├── config/
│   └── settings.py
├── ingestion/         # Phase 1 (déjà fait)
├── data/
│   └── chroma_db/     # Généré par la Phase 1
├── .env
└── requirements.txt
```

## Lancement

### 1. Installer les nouvelles dépendances
```bash
pip install fastapi uvicorn
```

### 2. Démarrer l'API
```bash
uvicorn api.main:app --reload --port 8000
```

### 3. Ouvrir le frontend
Double-clique sur `frontend/index.html` dans ton explorateur de fichiers.
Ou ouvre dans le navigateur : `file:///C:/Users/KawtarChakir/school-rag/frontend/index.html`

## Endpoints

| Méthode | Route          | Description                        |
|---------|----------------|------------------------------------|
| GET     | /health        | Vérifier que l'API tourne          |
| POST    | /chat/stream   | Question → stream SSE token/token  |

## Format SSE

Chaque événement :
```
data: {"token": "Bonjour"}

data: {"token": " voici"}

data: {"done": true, "sources": [{"titre": "...", "source": "...", "score": 0.87}]}
```