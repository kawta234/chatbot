

from __future__ import annotations

import re
from typing import Any


# ─────────────────────────────────────────────────────────────────────────────
# 1. HEADING DETECTION (inchangé)
# ─────────────────────────────────────────────────────────────────────────────

_NUMBERED_SECTION = re.compile(
    r"^(?:"
    r"(?:article|chapitre|section|titre|partie|annexe)\s+[\dIVXivxA-Z]+"
    r"|[IVXivx]{1,5}\."
    r"|[A-Z]\."
    r"|\d{1,2}(?:\.\d{1,2})*\.?"
    r")\s+\S",
    re.IGNORECASE,
)
_ALL_CAPS_HEADING = re.compile(r"^[A-ZÀ-Ÿ0-9 ,'\-:/()\[\]]{6,80}$")
_COLON_HEADING    = re.compile(r"^.{4,60}:\s*$")


def detect_heading(text: str) -> str | None:
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or len(stripped) < 4:
            continue
        if _NUMBERED_SECTION.match(stripped):
            return _normalise_heading(stripped)
        if _ALL_CAPS_HEADING.match(stripped):
            words     = stripped.split()
            cap_words = [w for w in words if w.isupper() or (len(w) > 2 and w[0].isupper())]
            if len(cap_words) >= 2:
                return _normalise_heading(stripped)
        if _COLON_HEADING.match(stripped):
            return _normalise_heading(stripped.rstrip(": "))
    return None


def _normalise_heading(raw: str) -> str:
    return re.sub(r"\s+", " ", raw).strip()


# ─────────────────────────────────────────────────────────────────────────────
# 2. CATÉGORIE DOCUMENT  (étendue pour l'école)
# ─────────────────────────────────────────────────────────────────────────────

_CATEGORY_RULES: list[tuple[str, list[str]]] = [
    ("frais_scolarite", [
        "frais de scolarité", "frais de scolarite", "frais d'inscription",
        "frais de dossier", "scolarité:", "scolarite:", "par mois", "par trimestre",
        "par année", "par an", "frais double diplôme", "frais double diplome",
        "réduction de", "reduction de", "bourse", "paiement annuel",
        "financement bancaire",
    ]),
    ("facture", [
        "facture", "bon de commande", "devis", "avoir", "montant ttc",
        "montant ht", "tva", "total à payer", "échéance", "iban", "rib",
    ]),
    ("formulaire", [
        "formulaire", "demande de", "fiche d'inscription", "bulletin d'inscription",
        "à compléter", "à remplir", "cocher", "case à",
    ]),
    ("document_officiel", [
        "arrêté", "décision", "délibération", "attestation", "certificat",
        "journal officiel", "ministère", "préfecture",
    ]),
    ("rapport", [
        "rapport", "compte rendu", "procès-verbal", "bilan", "synthèse",
    ]),
    ("presentation", [
    "présentation de l'école", "cursus ingénierie", "cursus management",
    "débouchés", "dates clés", "en chiffres", "rejoignez-nous",
    "partenariats", "infrastructures",
]),
]


def detect_doc_category(text: str) -> str:
    lower = text.lower()
    for category, keywords in _CATEGORY_RULES:
        if any(kw in lower for kw in keywords):
            return category
    return "autre"


# ─────────────────────────────────────────────────────────────────────────────
# 3. TYPE DE FORMATION  (Formation Initiale vs Horaires Aménagés)
# ─────────────────────────────────────────────────────────────────────────────

def detect_formation_type(text: str) -> str | None:
    """
    Retourne "formation_initiale" ou "horaires_amenages" selon le contenu/titre.
    Cherche aussi dans le nom de fichier source si disponible dans le texte.
    """
    lower = text.lower()
    if any(kw in lower for kw in [
        "horaires aménagés", "horaires amenages", "horaire aménagé",
        "horaire amenage", "ha_frais",
    ]):
        return "horaires_amenages"
    if any(kw in lower for kw in [
        "formation initiale", "formation_initiale", "fi_frais",
    ]):
        return "formation_initiale"
    return None


# ─────────────────────────────────────────────────────────────────────────────
# 4. ÉCOLE (Ingénierie / Management)
# ─────────────────────────────────────────────────────────────────────────────

# Mots-clés de chaque école — on détecte la présence des deux pour "ingenierie_et_management"
_KW_INGENIERIE = [
    "ingénierie", "ingenierie", "génie informatique", "genie informatique",
    "génie logiciel", "genie logiciel", "cybersécurité", "cybersecurite",
    "ai & data", "ai&data", "data science", "procédés industriels",
    "procedes industriels", "automatisation", "devops",
]
_KW_MANAGEMENT = [
    "management", "marketing", "finance", "comptabilité", "comptabilite",
    "administration des entreprises", "ressources humaines", "rh",
    "achats", "logistique", "audit", "contrôle de gestion",
    "controle de gestion", "e-communications",
]


def detect_ecole(text: str) -> str | None:
    lower = text.lower()
    has_ing = any(kw in lower for kw in _KW_INGENIERIE)
    has_mgt = any(kw in lower for kw in _KW_MANAGEMENT)

    # La mention "Ecole d'Ingénierie et Ecole de Management" est présente dans les deux docs
    if "ecole d'ingénierie et ecole de management" in lower \
       or "ecole d'ingenierie et ecole de management" in lower:
        return "ingenierie_et_management"

    if has_ing and has_mgt:
        return "ingenierie_et_management"
    if has_ing:
        return "ingenierie"
    if has_mgt:
        return "management"
    return None


# ─────────────────────────────────────────────────────────────────────────────
# 5. FILIÈRE / SPÉCIALITÉ
# ─────────────────────────────────────────────────────────────────────────────

# (label_normalise, [synonymes/mots-clés])
_FILIERES: list[tuple[str, list[str]]] = [
    # ── Ingénierie ────────────────────────────────────────────────────────────
    ("genie_informatique", [
        "génie informatique", "genie informatique",
    ]),
    ("procedes_industriels_automatisation", [
        "procédés industriels", "procedes industriels", "automatisation",
    ]),
    ("genie_logiciel", [
        "génie logiciel", "genie logiciel",
    ]),
    ("cybersecurite", [
        "cybersécurité", "cybersecurite", "cyber sécurité",
    ]),
    ("ai_data", [
        "ai & data", "ai&data", "data science", "intelligence artificielle",
    ]),
    ("devops", [
        "devops", "dev ops",
    ]),
    # ── Management ────────────────────────────────────────────────────────────
    ("marketing", [
        "marketing", "e-communications", "e communications",
    ]),
    ("finance_comptabilite", [
        "finance & comptabilité", "finance et comptabilite", "finance & comptabilite",
        "comptabilité",
    ]),
    ("administration_entreprises", [
        "administration des entreprises",
    ]),
    ("finance_audit_controle_gestion", [
        "finance-audit", "audit et contrôle de gestion", "audit et controle de gestion",
        "f-acg", "facg",
    ]),
    ("gestion_ressources_humaines", [
        "ressources humaines", "gestion des ressources", "grh",
    ]),
    ("achats_logistique", [
        "achats et logistique", "achats & logistique",
    ]),
    ("miage", [
        "miage",
    ]),
]


def detect_filiere(text: str) -> str | None:
    lower = text.lower()
    
    # DevOps = double diplôme seulement, pas filière principale
    # sauf si explicitement mentionné comme filière
    for label, keywords in _FILIERES:
        if label == "devops":
            if "filière devops" in lower or "cursus devops" in lower:
                return "devops"
            continue  # ignorer DevOps sinon
        if any(kw in lower for kw in keywords):
            return label
    return None


# ─────────────────────────────────────────────────────────────────────────────
# 6. NIVEAU (Licence bac+3 / Master bac+5)
# ─────────────────────────────────────────────────────────────────────────────

# Mapping filière → niveau réel
_PRESENTATION_PAGE_MAP = {
    "Présentation Ecole": {
        8: {
            "ecole": "ingenierie",
            "doc_category": "presentation",
            "description": (
                "Cursus ingénierie — Licence (Bac+3): Génie Informatique, "
                "Procédés Industriels et Automatisation. "
                "Licence Pro en double diplomation: DevOps (diplôme français). "
                "Master Bac+5 diplôme ingénieur d'état: Génie Logiciel, "
                "Cybersécurité, AI & Data. "
                "Master MIAGE en double diplomation (diplôme français universitaire)."
            ),
        },
        9: {
            "ecole": "ingenierie",
            "doc_category": "presentation",
            "description": (
                "Débouchés école d'ingénierie: Data Scientist, Ingénieur Développeur, "
                "Ingénieur Logiciel, Ingénieur Génie Industriel, "
                "Auditeur des Systèmes d'Information, Ingénieur Automatisme."
            ),
        },
        10: {
            "ecole": "management",
            "doc_category": "presentation",
            "description": (
                "Cursus management — Licence (Bac+3): Marketing, "
                "Finance & Comptabilité, Administration des entreprises. "
                "Master Bac+5: Finance-Audit et Contrôle de Gestion (F-ACG), "
                "Gestion des Ressources Humaines, "
                "Marketing Et E-Communications, Achats Et Logistique."
            ),
        },
        11: {
            "ecole": "management",
            "doc_category": "presentation",
            "description": (
                "Débouchés école de management: Risk Manager, Supply Chain Manager, "
                "Responsable Talent Acquisition, Auditeur Contrôleur Interne, "
                "Spécialiste e-commerce, Responsable Marketing Digital, "
                "Consultant décisionnel, Chargé d'Affaire."
            ),
        },
    }
}

# Mapping filière → niveau correct
_FILIERE_NIVEAU = {
    # Ingénierie Licence Bac+3
    "genie_informatique":                    "licence",
    "procedes_industriels_automatisation":   "licence",
    "devops":                                "licence",   # Licence Pro double diplôme FR

    # Ingénierie Master Bac+5
    "genie_logiciel":                        "master",
    "cybersecurite":                         "master",
    "ai_data":                               "master",
    "miage":                                 "master",   # Master double diplôme FR

    # Management Licence Bac+3
    "marketing":                             "licence",
    "finance_comptabilite":                  "licence",
    "administration_entreprises":            "licence",

    # Management Master Bac+5
    "finance_audit_controle_gestion":        "master",
    "gestion_ressources_humaines":           "master",
    "achats_logistique":                     "master",
}

def detect_niveau(text: str) -> str | None:
    lower = text.lower()

    # 1. Essaie d'abord via la filière détectée (plus précis)
    for filiere, niveau in _FILIERE_NIVEAU.items():
        # Cherche les mots-clés de cette filière dans le texte
        for label, keywords in _FILIERES:
            if label == filiere:
                if any(kw in lower for kw in keywords):
                    return niveau

    # 2. Fallback : détection par mots-clés génériques
    has_master  = any(kw in lower for kw in [
        "4ème année", "5ème année", "bac+5", "diplôme d'ingénieur",
        "ingénieur d'état", "miage m1", "miage m2",
    ])
    has_licence = any(kw in lower for kw in [
        "3ème année", "bac+3", "licence pro",
    ])

    if has_master and has_licence:
        return "licence_et_master"
    if has_master:
        return "master"
    if has_licence:
        return "licence"
    return None


# ─────────────────────────────────────────────────────────────────────────────
# 7. ANNÉES DE CYCLE CONCERNÉES
# ─────────────────────────────────────────────────────────────────────────────

def detect_annee_cycle(text: str) -> str | None:
    """
    Détecte les années du cycle citées dans le chunk.
    Ex: "1ère, 2ème et 3ème année" → "1-3"
        "4ème et 5ème année"       → "4-5"
        "3ème année"               → "3"
    """
    lower = text.lower()
    found = set()

    # Patterns "Xème année" ou "Xeme année"
    for m in re.finditer(r"(\d)\s*[eè][rm][em][e]?\s*ann[ée]e", lower):
        found.add(int(m.group(1)))

    # Patterns "Xème année" dans un titre de colonne (ex: "3ème année  | 4ème et 5ème année")
    # On IGNORE les lignes de tarifs (par mois / par année + un montant)
    for line in text.splitlines():
        l = line.strip().lower()
        # Exclure les lignes de tarifs qui contiennent "par mois/trimestre/année + montant"
        if re.search(r"par\s+(mois|trimestre|ann[ée]e)", l):
            continue
        for m in re.finditer(r"ann[ée]e\s+(\d)", l):
            found.add(int(m.group(1)))

    if not found:
        return None

    mn, mx = min(found), max(found)
    return f"{mn}-{mx}" if mn != mx else str(mn)


# ─────────────────────────────────────────────────────────────────────────────
# 8. DOUBLE DIPLÔME
# ─────────────────────────────────────────────────────────────────────────────

def detect_double_diplome(text: str) -> list[str]:
    """
    Retourne la liste des doubles diplômes mentionnés parmi:
    ["devops", "miage_m1", "miage_m2"]
    """
    lower   = text.lower()
    results = []
    if "devops" in lower:
        results.append("devops")
    if "miage m1" in lower or "miage_m1" in lower:
        results.append("miage_m1")
    if "miage m2" in lower or "miage_m2" in lower:
        results.append("miage_m2")
    # Cas où "miage" seul apparaît sans précision M1/M2
    if "miage" in lower and "miage_m1" not in results and "miage_m2" not in results:
        results.append("miage")
    return results


# ─────────────────────────────────────────────────────────────────────────────
# 9. EXTRACTION DES MONTANTS DE FRAIS
# ─────────────────────────────────────────────────────────────────────────────

# Montant générique : chiffres avec espaces optionnels, suivi de Dhs/DH/€
_AMOUNT = re.compile(r"[\d\s]{3,10}(?:,\d{2})?")


def _clean_amount(raw: str) -> str:
    """Normalise un montant brut → supprime espaces internes."""
    return re.sub(r"\s+", "", raw).strip(" ,")


def extract_frais_inscription(text: str) -> str | None:
    """Ex: 'Frais d'inscription : 3000,00 Dhs' → '3000,00 Dhs'"""
    m = re.search(
        r"frais\s+d[\'']inscription\s*[:\-]?\s*([\d\s]{3,8}(?:,\d{2})?)\s*(dhs?|€)",
        text, re.IGNORECASE,
    )
    if m:
        return f"{_clean_amount(m.group(1))} {m.group(2).upper()}"
    return None


def extract_frais_dossier(text: str) -> str | None:
    """Ex: 'Frais de dossier : 200 Dhs' → '200 Dhs'"""
    m = re.search(
        r"frais\s+de\s+dossier\s*[:\-]?\s*([\d\s]{2,8}(?:,\d{2})?)\s*(dhs?|€)",
        text, re.IGNORECASE,
    )
    if m:
        return f"{_clean_amount(m.group(1))} {m.group(2).upper()}"
    return None


# ─── Détection des clés de colonnes selon les en-têtes du document ───────────

def detect_column_keys(text: str) -> list[str]:
    """
    Lit les en-têtes de colonnes présents dans le texte et retourne
    les clés à utiliser pour le mapping des tarifs.

    Formation Initiale  : ["1ère, 2ème et 3ème année" | "4ème et 5ème année"]
                          → ["1-3", "4-5"]

    Horaires Aménagés   : ["3ème année" | "4ème et 5ème année"]
                          → ["3", "4-5"]
    """
    lower = text.lower()

    # En-tête FI : contient explicitement "1ère" ou "1ere" + "2ème" + "3ème"
    if re.search(r"1[eè]re?\s*[,.]?\s*2[eè]me?", lower):
        return ["1-3", "4-5"]

    # En-tête HA : "3ème année" seul en première colonne (sans "1ère" avant)
    if re.search(r"3[eè]me?\s*ann[eé]e", lower):
        return ["3", "4-5"]

    # Fallback générique : deux colonnes inconnues
    return ["3éme année", "col2"]


# ─── extract_tarifs mise à jour ───────────────────────────────────────────────

def extract_tarifs(text: str) -> tuple[dict, dict, dict]:
    mensuel    : dict[str, str] = {}
    trimestriel: dict[str, str] = {}
    annuel     : dict[str, str] = {}

    # Clés de colonnes déduites des en-têtes réels du document
    col_keys = detect_column_keys(text)   # ex: ["1-3","4-5"] ou ["3","4-5"]

    def extract_num_after(pattern: str, src: str) -> list[str]:
        m = re.search(pattern, src, re.IGNORECASE)
        if not m:
            return []
        rest = src[m.end():]
        nums = re.findall(r"\b(\d{1,2}\s\d{3}|\d{3,6})\b", rest[:40])
        nums = [n.replace(" ", "") for n in nums if len(n.replace(" ", "")) >= 3]
        return nums[:2]

    def assign(d: dict, nums: list[str]) -> None:
        """Assigne les montants aux bonnes clés de colonnes."""
        for i, val in enumerate(nums):
            key = col_keys[i] if i < len(col_keys) else f"col{i+1}"
            d[key] = val

    # Normalisation : pipes OCR + sauts de ligne + espaces multiples
    full = text.replace("\n", " ")
    full = re.sub(r"\|\s*", " ", full)
    full = re.sub(r"\s+", " ", full)

    assign(mensuel,     extract_num_after(r"par\s+mois", full))
    assign(trimestriel, extract_num_after(r"par\s+trimestre", full))
    # "par ann[eé]e\b" évite le match sur "payables par an à l'inscription"
    assign(annuel,      extract_num_after(r"par\s+ann[eé]e\b", full))

    return mensuel, trimestriel, annuel
   
# ─────────────────────────────────────────────────────────────────────────────
# 10. RÉDUCTIONS
# ─────────────────────────────────────────────────────────────────────────────

# Patterns de réduction courants dans les documents High-Tech
_REDUCTION_PATTERNS = [
    re.compile(r"(\d+\s*%\s+pour\s+[^\n\r.]{5,80})", re.IGNORECASE),
    re.compile(r"(réduction\s+de\s+\d+\s*%[^\n\r.]{0,80})", re.IGNORECASE),
    re.compile(r"(bourse\s+[^\n\r.]{5,60})", re.IGNORECASE),
]


def extract_reductions(text: str) -> list[str]:
    """Retourne la liste des clauses de réduction trouvées dans le texte."""
    found = []
    seen  = set()
    for pat in _REDUCTION_PATTERNS:
        for m in pat.finditer(text):
            val = re.sub(r"\s+", " ", m.group(1)).strip(" •-")
            key = val.lower()
            if key not in seen:
                seen.add(key)
                found.append(val)
    return found


# ─────────────────────────────────────────────────────────────────────────────
# 11. RÉFÉRENCE DOCUMENT
# ─────────────────────────────────────────────────────────────────────────────

_REFERENCE_PATTERNS = [
    re.compile(
        r"(?:n[°o]|num[eé]ro|r[eé]f[eé]rence|r[eé]f\.?|dossier|contrat)"
        r"\s*[:\-]?\s*([A-Z0-9][-A-Z0-9/_]{2,20})",
        re.IGNORECASE,
    ),
    re.compile(r"\b([A-Z]{2,6}[-/][0-9]{4}[-/][0-9]{2,6})\b"),
]


def extract_reference(text: str) -> str | None:
    for pattern in _REFERENCE_PATTERNS:
        m = pattern.search(text)
        if m:
            candidate     = m.group(1).strip()
            has_digit     = any(c.isdigit() for c in candidate)
            has_separator = any(c in "-/_" for c in candidate)
            is_all_lower  = candidate == candidate.lower()
            if is_all_lower and not has_digit and not has_separator:
                continue
            return candidate
    return None


# ─────────────────────────────────────────────────────────────────────────────
# 12. DATE
# ─────────────────────────────────────────────────────────────────────────────

_FR_MONTHS = {
    "janvier": "01", "février": "02", "mars": "03", "avril": "04",
    "mai": "05", "juin": "06", "juillet": "07", "août": "08",
    "septembre": "09", "octobre": "10", "novembre": "11", "décembre": "12",
}
_DATE_NUMERIC = re.compile(r"\b(\d{1,2})[/\-\.](\d{1,2})[/\-\.](\d{4})\b")
_DATE_LITERAL = re.compile(
    r"\b(\d{1,2})\s+(" + "|".join(_FR_MONTHS) + r")\s+(\d{4})\b",
    re.IGNORECASE,
)


def extract_date(text: str) -> str | None:
    m = _DATE_LITERAL.search(text)
    if m:
        day   = m.group(1).zfill(2)
        month = _FR_MONTHS[m.group(2).lower()]
        year  = m.group(3)
        return f"{day}/{month}/{year}"
    m = _DATE_NUMERIC.search(text)
    if m:
        day, month, year = m.group(1).zfill(2), m.group(2).zfill(2), m.group(3)
        if 1 <= int(day) <= 31 and 1 <= int(month) <= 12:
            return f"{day}/{month}/{year}"
    return None


# ─────────────────────────────────────────────────────────────────────────────
# 13. POSITION PAGE
# ─────────────────────────────────────────────────────────────────────────────

def compute_page_position(page: int, total_pages: int) -> str:
    if total_pages <= 1 or page == 1:
        return "first"
    if page == total_pages:
        return "last"
    return "middle"


# ─────────────────────────────────────────────────────────────────────────────
# 14. API PUBLIQUE
# ─────────────────────────────────────────────────────────────────────────────

def enrich_metadata(doc: dict[str, Any]) -> dict[str, Any]:
    text  = doc.get("text", "")
    meta  = doc.setdefault("metadata", {})
    page  = meta.get("page", 1)
    total = meta.get("total_pages", 1)

    # — Champs génériques ———————————————————————————————————————————————————
    meta["heading"]        = detect_heading(text)
    meta["doc_category"]   = detect_doc_category(text)
    meta["reference"]      = extract_reference(text)
    meta["date_detected"]  = extract_date(text)
    meta["page_position"]  = compute_page_position(page, total)

    # — Champs spécifiques High-Tech ————————————————————————————————————————
    meta["formation_type"]  = detect_formation_type(text)
    meta["ecole"]           = detect_ecole(text)
    meta["filiere"]         = detect_filiere(text)
    meta["niveau"]          = detect_niveau(text)
    meta["annee_cycle"]     = detect_annee_cycle(text)
    meta["double_diplome"]  = detect_double_diplome(text)
    meta["frais_inscription"] = extract_frais_inscription(text)
    meta["frais_dossier"]   = extract_frais_dossier(text)

    mensuel, trimestriel, annuel = extract_tarifs(text)
    meta["tarif_mensuel"]     = mensuel
    meta["tarif_trimestriel"] = trimestriel
    meta["tarif_annuel"]      = annuel
    meta["reductions"]        = extract_reductions(text)

    # Heuristique formation_type via nom de fichier
    if not meta["formation_type"]:
        source = str(meta.get("source", "")).lower()
        if "ha_" in source or "horaires" in source:
            meta["formation_type"] = "horaires_amenages"
        elif "fi_" in source or "initiale" in source:
            meta["formation_type"] = "formation_initiale"

    # — Override manuel pour pages de présentation connues ──────────────────
    source = str(meta.get("source", ""))
    page   = meta.get("page", 0)

    for src_key, pages in _PRESENTATION_PAGE_MAP.items():
        if src_key in source and page in pages:
            overrides = pages[page]
            for k, v in overrides.items():
                meta[k] = v
            # Injecter la description dans le texte du chunk
            if "description" in overrides:
                doc["text"] = doc["text"] + "\n" + overrides["description"]
            break

    return doc

def enrich_documents(documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Enrichit tous les chunks et affiche un résumé statistique.
    Retourne la même liste (mutée en place).
    """
    for doc in documents:
        enrich_metadata(doc)

    # ── résumé ──────────────────────────────────────────────────────────────
    cats      = {}
    formations = {}
    filieres  = {}
    niveaux   = {}
    for doc in documents:
        m = doc["metadata"]
        cats[m["doc_category"]] = cats.get(m["doc_category"], 0) + 1
        ft = m.get("formation_type") or "inconnu"
        formations[ft] = formations.get(ft, 0) + 1
        fl = m.get("filiere") or "inconnu"
        filieres[fl]   = filieres.get(fl, 0) + 1
        nv = m.get("niveau") or "inconnu"
        niveaux[nv]    = niveaux.get(nv, 0) + 1

    print(
        f"[enricher] {len(documents)} chunks enrichis\n"
        f"  catégories  : {cats}\n"
        f"  formations  : {formations}\n"
        f"  filières    : {filieres}\n"
        f"  niveaux     : {niveaux}"
    )
    return documents


# ─────────────────────────────────────────────────────────────────────────────
# SMOKE-TEST  —  simule les deux documents High-Tech
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    _SAMPLE_DOCS = [
        # ── Formation Initiale ──────────────────────────────────────────────
        {
            "text": (
                "Frais de Scolarité\n"
                "Ecole d'Ingénierie et Ecole de Management\n\n"
                "Frais d'inscription : 3000,00 Dhs payables par an à l'inscription\n"
                "Frais de dossier : 200 Dhs payables une fois à l'inscription\n\n"
                "                    1ère, 2ème et 3ème année   4ème et 5ème année\n"
                "Scolarité:\n"
                "  par mois             3 950                    4 400\n"
                "  par trimestre       11 850                   13 200\n"
                "  par année           35 550                   39 600\n\n"
                "Frais de double diplôme :\n"
                "  DevOps: 950 €   MIAGE M1: 690 €   MIAGE M2: 490 €\n\n"
                "Réduction de:\n"
                "  5% pour les parents dans l'enseignement\n"
                "  10% pour fratrie accordée au 2ème enfant\n"
                "  10% pour la mention bien au baccalauréat\n"
                "  20% pour la mention très bien au baccalauréat\n"
                "  20% bourse octroyée aux majorants de tous les niveaux\n\n"
                "Une réduction de 5% est accordée en cas de paiement annuel avant fin octobre\n"
                "NB: Possibilité de financement bancaire"
            ),
            "metadata": {
                "source": "frais_de_scolarité_-_Formation_initiale.jpeg",
                "page": 1, "total_pages": 1,
            },
        },
        # ── Horaires Aménagés ───────────────────────────────────────────────
        {
            "text": (
                "Frais de Scolarité\n"
                "Horaires Aménagés\n"
                "Ecole d'Ingénierie et Ecole de Management\n\n"
                "Frais d'inscription : 2000,00 Dhs payables par an à l'inscription\n"
                "Frais de dossier : 200 Dhs payables une fois à l'inscription\n\n"
                "                  3ème année   4ème et 5ème année\n"
                "Scolarité:\n"
                "  par mois          2 600         2 900\n"
                "  par année        26 000        29 000\n\n"
                "Frais de double diplôme :\n"
                "  DevOps: 950 €   MIAGE M1: 690 €   MIAGE M2: 490 €\n\n"
                "Réduction de:\n"
                "  10% pour les étudiants de la même entreprise\n"
                "  Une réduction de 5% est accordée en cas de paiement annuel avant fin octobre\n\n"
                "NB: Possibilité de financement bancaire"
            ),
            "metadata": {
                "source": "HA_Frais_de_scolarité.pdf",
                "page": 1, "total_pages": 1,
            },
        },
    ]

    enriched = enrich_documents(_SAMPLE_DOCS)
    for d in enriched:
        print("\n── chunk ──────────────────────────────────────────────────────")
        print(f"  source           : {d['metadata'].get('source')}")
        for k, v in d["metadata"].items():
            if k == "source":
                continue
            print(f"  {k:<22} : {v}")