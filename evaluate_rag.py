from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import httpx

# ── Config ────────────────────────────────────────────────────────────────────

CHATBOT_URL  = "http://localhost:8000/chat/stream"
DATASET_PATH = Path(__file__).parent / "dataset_test_hightech.json"
TIMEOUT      = 36
  # secondes par requête

# Seuils de couleur pour l'affichage
SEUIL_BON        = 0.8   # >= 80% → ✅
SEUIL_ACCEPTABLE = 0.5   # >= 50% → ⚠️
                          # <  50% → ❌

# ── Couleurs terminal ─────────────────────────────────────────────────────────

GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
BLUE   = "\033[94m"
BOLD   = "\033[1m"
RESET  = "\033[0m"

def couleur(score: float) -> str:
    if score >= SEUIL_BON:
        return GREEN
    if score >= SEUIL_ACCEPTABLE:
        return YELLOW
    return RED

def emoji(score: float) -> str:
    if score >= SEUIL_BON:
        return "✅"
    if score >= SEUIL_ACCEPTABLE:
        return "⚠️ "
    return "❌"


# ── Appel chatbot ─────────────────────────────────────────────────────────────

def ask_chatbot(question: str) -> str:
    """
    Appel streaming SSE — reconstruit la réponse complète.
    Format attendu :
        data: {"token": "...""}   → morceaux de réponse
        data: {"done": true, "sources": [...]}  → fin du stream
    """
    try:
        full_response = ""
        with httpx.stream(
            "POST",
            CHATBOT_URL,
            json={"question": question, "history": []},
            timeout=TIMEOUT,
        ) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                if not line.startswith("data:"):
                    continue
                raw = line[5:].strip()
                if not raw:
                    continue
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError:
                    continue

                if "token" in data:
                    full_response += data["token"]
                elif data.get("done"):
                    break  # fin du stream

        return full_response.strip() or "[RÉPONSE VIDE]"

    except httpx.RequestError as e:
        return f"[ERREUR RÉSEAU] {e}"
    except Exception as e:
        return f"[ERREUR] {e}"


# ── Scoring ───────────────────────────────────────────────────────────────────

def score_reponse(reponse: str, mots_cles: list[str]) -> tuple[float, list[str], list[str]]:
    """
    Calcule le score d'une réponse en vérifiant la présence des mots-clés.
    Retourne : (score 0-1, mots trouvés, mots manquants)
    """
    reponse_lower = reponse.lower()
    trouves  = [m for m in mots_cles if m.lower() in reponse_lower]
    manquants = [m for m in mots_cles if m.lower() not in reponse_lower]
    score = len(trouves) / len(mots_cles) if mots_cles else 1.0
    return round(score, 2), trouves, manquants


# ── Évaluation d'un test ──────────────────────────────────────────────────────

def evaluer_test(test: dict, verbose: bool = True) -> dict:
    question      = test["question"]
    mots_cles     = test["mots_cles_attendus"]
    categorie     = test["categorie"]
    difficulte    = test["difficulte"]
    piege         = test.get("piege")

    # Appel chatbot
    t0 = time.time()
    reponse = ask_chatbot(question)
    duree   = round(time.time() - t0, 2)

    # Score
    score, trouves, manquants = score_reponse(reponse, mots_cles)

    if verbose:
        c = couleur(score)
        print(f"\n{BOLD}Q{test['id']:02d}{RESET} [{categorie}] [{difficulte}]")
        print(f"  Question  : {question}")
        print(f"  Réponse   : {reponse[:200]}{'...' if len(reponse) > 200 else ''}")
        print(f"  Score     : {c}{emoji(score)} {score:.0%}{RESET}  ({duree}s)")
        if trouves:
            print(f"  {GREEN}✓ Trouvés  : {', '.join(trouves)}{RESET}")
        if manquants:
            print(f"  {RED}✗ Manquants: {', '.join(manquants)}{RESET}")
        if piege:
            print(f"  {BLUE}⚡ Piège    : {piege}{RESET}")

    return {
        "id":         test["id"],
        "categorie":  categorie,
        "difficulte": difficulte,
        "question":   question,
        "reponse":    reponse,
        "score":      score,
        "trouves":    trouves,
        "manquants":  manquants,
        "duree_s":    duree,
    }


# ── Rapport final ─────────────────────────────────────────────────────────────

def afficher_rapport(resultats: list[dict]) -> None:
    print(f"\n{'='*60}")
    print(f"{BOLD}  RAPPORT D'ÉVALUATION — École High-Tech RAG{RESET}")
    print(f"{'='*60}")

    score_global = sum(r["score"] for r in resultats) / len(resultats)
    duree_totale = sum(r["duree_s"] for r in resultats)

    c = couleur(score_global)
    print(f"\n  Score global  : {c}{BOLD}{score_global:.0%}{RESET}  ({len(resultats)} questions)")
    print(f"  Durée totale  : {duree_totale:.1f}s  (moy. {duree_totale/len(resultats):.1f}s/question)")

    # Score par catégorie
    categories = {}
    for r in resultats:
        cat = r["categorie"]
        categories.setdefault(cat, []).append(r["score"])

    print(f"\n  {BOLD}Score par catégorie :{RESET}")
    for cat, scores in sorted(categories.items()):
        moy = sum(scores) / len(scores)
        c = couleur(moy)
        print(f"    {c}{emoji(moy)} {cat:<35} {moy:.0%}  ({len(scores)} questions){RESET}")

    # Score par difficulté
    difficultes = {}
    for r in resultats:
        d = r["difficulte"]
        difficultes.setdefault(d, []).append(r["score"])

    print(f"\n  {BOLD}Score par difficulté :{RESET}")
    for diff, scores in sorted(difficultes.items()):
        moy = sum(scores) / len(scores)
        c = couleur(moy)
        print(f"    {c}{emoji(moy)} {diff:<15} {moy:.0%}  ({len(scores)} questions){RESET}")

    # Questions échouées
    echecs = [r for r in resultats if r["score"] < SEUIL_BON]
    if echecs:
        print(f"\n  {BOLD}{RED}Questions à améliorer ({len(echecs)}) :{RESET}")
        for r in sorted(echecs, key=lambda x: x["score"]):
            c = couleur(r["score"])
            print(f"    {c}{emoji(r['score'])} Q{r['id']:02d} ({r['score']:.0%}) — {r['question'][:60]}{RESET}")
            if r["manquants"]:
                print(f"         Manquants : {', '.join(r['manquants'])}")

    print(f"\n{'='*60}\n")

    # Sauvegarde JSON
    output_path = Path("rapport_evaluation.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump({
            "score_global": round(score_global, 3),
            "nb_questions": len(resultats),
            "duree_totale_s": round(duree_totale, 2),
            "resultats": resultats,
        }, f, ensure_ascii=False, indent=2)
    print(f"  Rapport JSON sauvegardé → {output_path}")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Évaluation automatique du RAG High-Tech")
    parser.add_argument("--categorie", type=str, help="Filtrer par catégorie")
    parser.add_argument("--id", type=int, nargs="+", help="IDs de questions spécifiques")
    parser.add_argument("--silencieux", action="store_true", help="Pas de détail par question")
    args = parser.parse_args()

    # Chargement dataset
    with open(DATASET_PATH, encoding="utf-8") as f:
        dataset = json.load(f)["tests"]

    # Filtres
    if args.id:
        dataset = [t for t in dataset if t["id"] in args.id]
    elif args.categorie:
        dataset = [t for t in dataset if t["categorie"] == args.categorie]

    print(f"\n{BOLD}Évaluation de {len(dataset)} question(s)...{RESET}")
    print(f"Endpoint : {CHATBOT_URL}\n")

    resultats = []
    for test in dataset:
        r = evaluer_test(test, verbose=not args.silencieux)
        resultats.append(r)
        time.sleep(0.3)  # éviter de surcharger le serveur

    afficher_rapport(resultats)


if __name__ == "__main__":
    main()