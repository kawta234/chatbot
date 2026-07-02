import requests
from bs4 import BeautifulSoup
import json
import time

# Headers qui imitent un vrai navigateur Chrome
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Referer": "https://www.google.com/",
}

PAGES = [
    {"titre": "MOT DU PRÉSIDENT",                   "url": "https://www.hightech.edu/mot-du-president/"},
    {"titre": "NOTRE HISTOIRE",                      "url": "https://www.hightech.edu/notre-histoire/"},
    {"titre": "NOTRE PÉDAGOGIE",                     "url": "https://www.hightech.edu/notre-pedagogie/"},
    {"titre": "École d'Ingénierie",                  "url": "https://www.hightech.edu/cursus-ingenierie/"},
    {"titre": "École de management",                 "url": "https://www.hightech.edu/cursus-management/"},
    {"titre": "Formation Continue",                  "url": "https://www.hightech.edu/formation-continue/"},
    {"titre": "Certifications",                      "url": "https://www.hightech.edu/certifications/"},
    {"titre": "Stages",                              "url": "https://www.hightech.edu/stage/"},
    {"titre": "Admission Ingénierie",                "url": "https://www.hightech.edu/admission-en-cycle-dingenierie/"},
    {"titre": "Admission Management",                "url": "https://www.hightech.edu/admission-en-cycle-de-management/"},
    {"titre": "Master MIAGE",                        "url": "https://www.hightech.edu/admission-en-miage/"},
    {"titre": "Licence DevOps",                      "url": "https://www.hightech.edu/devops/"},
    {"titre": "Relations Ecole-entreprises",         "url": "https://www.hightech.edu/relations-ecole-entreprises/"},
    {"titre": "Partenaires",                         "url": "https://www.hightech.edu/partenaires/"},
    {"titre": "Où sont nos lauréats",                "url": "https://www.hightech.edu/ou-sont-nos-laureats-2/"},
    {"titre": "High-Tech Alumni",                    "url": "https://www.hightech.edu/high-tech-alumni/"},
    {"titre": "Bureau des étudiants",                "url": "https://www.hightech.edu/bureau-des-etudiants-2/"},
    {"titre": "Le Campus",                           "url": "https://www.hightech.edu/le-campus/"},
    {"titre": "Contact",                             "url": "https://www.hightech.edu/contact/"},
    {"titre": "Procédés Industriels et Automatismes","url": "https://www.hightech.edu/procedes-industriels-et-automatismes/"},
    {"titre": "Administration des Entreprises",      "url": "https://www.hightech.edu/admin-entreprises/"},
    {"titre": "Marketing",                           "url": "https://www.hightech.edu/marketing/"},
    {"titre": "Finance & Comptabilité",              "url": "https://www.hightech.edu/finance-comptabilite/"},
    {"titre": "Génie Informatique",                  "url": "https://www.hightech.edu/devops-2/"},
    {"titre": "Marketing & E-Communication",         "url": "https://www.hightech.edu/marketing-e-communication/"},
    {"titre": "Finance – Audit et Contrôle de Gestion", "url": "https://www.hightech.edu/finance-audit-et-controle-de-gestion/"},
    {"titre": "Gestion des Ressources Humaines",     "url": "https://www.hightech.edu/gestion-des-ressources-humaines/"},
    {"titre": "Achats et Logistique",                "url": "https://www.hightech.edu/achats-et-logistique/"},
    {"titre": "Génie Logiciel",                      "url": "https://www.hightech.edu/genie-logiciel/"},
    {"titre": "MIAGE",                               "url": "https://www.hightech.edu/miage-methodes-informatiques-appliquees-a-la-gestion-des-entreprises/"},
    {"titre": "Intelligence Artificielle & Big Data","url": "https://www.hightech.edu/ia-big-data/"},
    {"titre": "Cybersécurité",                       "url": "https://www.hightech.edu/cyber-securite/"},
]

session = requests.Session()
session.headers.update(HEADERS)

def scraper_page(url):
    try:
        response = session.get(url, timeout=15)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        # Supprimer menu, footer, scripts
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()

        contenu = {}

        # Titre h1
        h1 = soup.find("h1")
        contenu["titre_page"] = h1.get_text(strip=True) if h1 else ""

        # Titres h2 / h3
        contenu["sections"] = [h.get_text(strip=True) for h in soup.find_all(["h2", "h3"])]

        # Paragraphes
        contenu["texte"] = " ".join(
            p.get_text(strip=True) for p in soup.find_all("p") if p.get_text(strip=True)
        )

        # Listes
        listes = []
        for ul in soup.find_all("ul"):
            items = [li.get_text(strip=True) for li in ul.find_all("li") if li.get_text(strip=True)]
            if items:
                listes.append(items)
        contenu["listes"] = listes

        return contenu

    except Exception as e:
        print(f"  ❌ Erreur : {e}")
        return None


# ── Lancement ─────────────────────────────────────────────────────────────────
resultats = []
total = len(PAGES)
print(f"🚀 Début du scraping — {total} pages\n")

for i, page in enumerate(PAGES, 1):
    print(f"[{i}/{total}] {page['titre']}...", end=" ")
    data = scraper_page(page["url"])

    if data:
        resultats.append({
            "titre": page["titre"],
            "url":   page["url"],
            "contenu": data
        })
        print("✅")
    
    time.sleep(1)  # pause polie entre chaque requête

# ── Sauvegarde ────────────────────────────────────────────────────────────────
output_file = "hightech_data_complet.json"
with open(output_file, "w", encoding="utf-8") as f:
    json.dump(resultats, f, ensure_ascii=False, indent=2)

print(f"\n✅ Terminé ! {len(resultats)}/{total} pages récupérées")
print(f"📁 Sauvegardé dans : {output_file}")