import json
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config.settings import SCRAPED_JSON


def load_scraped_json(path: Path = SCRAPED_JSON) -> list[dict]:
    """
    Charge le JSON structuré et retourne une liste de documents plats.
    Chaque section thématique devient un ou plusieurs documents.
    """
    if not path.exists():
        raise FileNotFoundError(
            f"\n❌  Fichier introuvable : {path}\n"
            f"    Place ton fichier JSON dans : {path.resolve()}\n"
        )

    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    documents = []

    # ── 1. Présentation générale de l'école ───────────────────────────────────
    ecole = data.get("ecole", {})
    chiffres = ecole.get("chiffres_cles", {})
    partenaires = ecole.get("partenaires_internationaux", [])

    ecole_text = (
        f"École High-Tech\n\n"
        f"Présidente : {ecole.get('president', '')}\n"
        f"Fondée en : {ecole.get('fondee_en', '')}\n"
        f"Devise : {ecole.get('devise', '')}\n"
        f"Localisation : {ecole.get('localisation', '')}\n"
        f"Site web : {ecole.get('site_web', '')}\n\n"
        f"Chiffres clés :\n"
        + "\n".join(f"• {k.replace('_', ' ')} : {v}" for k, v in chiffres.items())
    )
    documents.append({
        "text": ecole_text,
        "metadata": {
            "source": ecole.get("site_web", ""),
            "titre": "École High-Tech — Présentation",
            "section": "ecole",
            "type": "presentation",
            "langue": "fr",
        },
    })

    # Partenaires internationaux
    if partenaires:
        partenaires_text = "Partenaires internationaux de l'École High-Tech :\n" + "\n".join(
            f"• {p['nom']} ({p.get('type', '')}) — diplômes : {', '.join(p.get('diplomes_concernes', [])) or 'non précisés'}"
            for p in partenaires
        )
        documents.append({
            "text": partenaires_text,
            "metadata": {
                "source": ecole.get("site_web", ""),
                "titre": "Partenaires internationaux",
                "section": "ecole",
                "type": "partenaires",
                "langue": "fr",
            },
        })

    # ── 2. Pédagogie ──────────────────────────────────────────────────────────
    pedagogie = data.get("pedagogie", {})
    if pedagogie:
        carac = pedagogie.get("caracteristiques", [])
        ped_text = (
            f"Pédagogie — {pedagogie.get('approche', '')}\n\n"
            f"{pedagogie.get('description', '')}\n\n"
            f"Caractéristiques :\n" + "\n".join(f"• {c}" for c in carac)
        )
        documents.append({
            "text": ped_text,
            "metadata": {
                "source": ecole.get("site_web", ""),
                "titre": "Pédagogie",
                "section": "pedagogie",
                "type": "texte",
                "langue": "fr",
            },
        })

    # ── 3. Campus ─────────────────────────────────────────────────────────────
    campus = data.get("campus", {})
    if campus:
        infras = campus.get("infrastructures", [])
        campus_text = (
            f"Campus High-Tech — {campus.get('localisation', '')}\n"
            f"Superficie : {campus.get('superficie', '')}\n\n"
            f"Infrastructures :\n" + "\n".join(f"• {i}" for i in infras)
        )
        documents.append({
            "text": campus_text,
            "metadata": {
                "source": ecole.get("site_web", ""),
                "titre": "Campus",
                "section": "campus",
                "type": "texte",
                "langue": "fr",
            },
        })

    # ── 4. Admission ──────────────────────────────────────────────────────────
   
    admission = data.get("admission", {})
    for cycle_key, cycle in admission.items():
        bacs = cycle.get("bac_requis", [])
        acces = cycle.get("acces_direct_3eme_ou_4eme_annee", {}).get("diplomes_acceptes", [])
        processus = cycle.get("processus", [])
        label = "Ingénierie" if "ingenierie" in cycle_key else "Management"

        adm_text = (
            f"Admission — Cycle {label}\n\n"
            f"Baccalauréats requis : {', '.join(bacs)}\n\n"
            f"Accès direct en 3ème ou 4ème année (intégration directe sans repasser par la 1ère année) :\n"
            f"Diplômes acceptés pour un accès direct :\n"
            + "\n".join(f"• {d}" for d in acces)
            + f"\n\nProcessus de sélection :\n"
            + "\n".join(f"{i+1}. {p}" for i, p in enumerate(processus))
        )
        documents.append({
            "text": adm_text,
            "metadata": {
                "source": cycle.get("url", ""),
                "titre": f"Admission — Cycle {label}",
                "section": "admission",
                "type": "texte",
                "langue": "fr",
            },
        })

    # ── 4b. Structure des cursus ──────────────────────────────────────────────
    
    for ecole_key, ecole_data in data.get("filieres", {}).items():
        ecole_label = ecole_data.get("label", ecole_key)
        structure   = ecole_data.get("structure", {})
        duree       = ecole_data.get("duree_totale", "5 ans")
        if not structure:
            continue

        struct_lines = [f"Structure du cursus — {ecole_label}\n"]
        struct_lines.append(f"Durée totale : {duree} après le baccalauréat\n")
        for cycle_key, cycle in structure.items():
            annees = ", ".join(cycle.get("annees", []))
            desc   = cycle.get("description", "")
            if annees:
                struct_lines.append(f"• {annees} : {desc}")

        if "ingenierie" in ecole_key:
            struct_lines.append(
                "\nRésumé : après le bac, le diplôme d'Ingénieur d'État (Bac+5) s'obtient en 5 ans :\n"
                "  - 2 ans de classes préparatoires intégrées (fondamentaux scientifiques)\n"
                "  - 3 ans de cycle ingénieur (spécialisation et stages)"
            )

        documents.append({
            "text": "\n".join(struct_lines),
            "metadata": {
                "source": ecole_data.get("url", ""),
                "titre": f"Structure cursus — {ecole_label}",
                "section": "structure",
                "type": "texte",
                "langue": "fr",
            },
        })

    # ── 5. Filières et programmes ─────────────────────────────────────────────
   
    filieres = data.get("filieres", {})
    for ecole_key, ecole_data in filieres.items():
        ecole_label = ecole_data.get("label", ecole_key)
        ecole_url   = ecole_data.get("url", "")
        programmes  = ecole_data.get("programmes", [])

        for prog in programmes:
            nom          = prog.get("nom", "")
            niveau       = prog.get("niveau", "")
            type_diplome = prog.get("type", "")
            url_prog     = prog.get("url", ecole_url)
            competences  = prog.get("competences", [])
            debouches    = prog.get("debouches", [])
            description  = prog.get("description", "")
            partenaire   = prog.get("partenaire", "") or ", ".join(prog.get("partenaires", []))
            double_dip   = prog.get("double_diplomation", False)

          
            if "Ingénieur" in type_diplome or "Ingénieur" in niveau:
                niveau_label = f"{niveau} — Diplôme d'Ingénieur d'État (équivalent Master)"
            else:
                niveau_label = niveau

            lines = [f"{ecole_label} — {nom} ({niveau_label})\n"]

           
            if type_diplome and "Ingénieur" not in type_diplome:
                lines.append(f"Type de diplôme : {type_diplome}\n")

            if description:
                lines.append(f"{description}\n")
            if double_dip and partenaire:
                lines.append(f"Double diplomation avec : {partenaire}\n")
            if competences:
                lines.append("Compétences :\n" + "\n".join(f"• {c}" for c in competences))
            if debouches:
                lines.append("\nDébouchés :\n" + "\n".join(f"• {d}" for d in debouches))

            documents.append({
                "text": "\n".join(lines),
                "metadata": {
                    "source":  url_prog,
                    "titre":   nom,
                    "niveau":  niveau,
                    "ecole":   ecole_label,
                    "section": "filiere",
                    "type":    type_diplome,
                    "langue":  "fr",
                },
            })

    # ── 5b. Index récapitulatif des filières par niveau ───────────────────────
 
    index = data.get("index_recherche", {})
    niveaux = index.get("niveaux_disponibles", {})
    if niveaux:
        index_text = (
            "Récapitulatif de toutes les filières disponibles à l'École High-Tech :\n\n"
            "Filières Bac+3 (Licences) :\n"
            + "\n".join(f"• {f}" for f in niveaux.get("bac_plus_3", []))
            + "\n\nFilières Bac+5 (Masters / Diplômes d'Ingénieur d'État) :\n"
            + "\n".join(f"• {f}" for f in niveaux.get("bac_plus_5", []))
            + "\n\nÉcole de Management — filières disponibles :\n"
            "  Licences (Bac+3) : Administration des Entreprises, Marketing, Finance & Comptabilité\n"
            "  Masters (Bac+5)  : Finance – Audit et Contrôle de Gestion (F-ACG), "
            "Marketing & E-Communication, Gestion des Ressources Humaines (GRH), Achats et Logistique\n\n"
            "École d'Ingénierie — filières disponibles :\n"
            "  Licences (Bac+3) : Procédés Industriels et Automatismes, Génie Informatique, DevOps\n"
            "  Diplômes d'Ingénieur d'État (Bac+5) : Génie Logiciel, MIAGE, "
            "Intelligence Artificielle & Big Data, Cybersécurité"
        )
        documents.append({
            "text": index_text,
            "metadata": {
                "source": ecole.get("site_web", ""),
                "titre": "Index des filières par niveau",
                "section": "index_filieres",
                "type": "index",
                "langue": "fr",
            },
        })

    # ── 5c. Double diplomation ────────────────────────────────────────────────
  
    dd = data.get("double_diplomation", {})
    if dd:
        filieres_dd = dd.get("filieres", [])
        dd_text = (
            f"Double Diplomation — École High-Tech\n\n"
            f"{dd.get('description', '')}\n\n"
            f"Filières concernées :\n"
            + "\n".join(
                f"• {f['nom']} ({f['niveau']}) : diplôme d'État français délivré par {', '.join(f['partenaires'])}"
                for f in filieres_dd
            )
            + "\n\nAvantages de la double diplomation :\n"
            "• Diplôme marocain reconnu par l'État + Diplôme d'État français\n"
            "• Reconnaissance dans l'espace européen (système LMD)\n"
            "• Accès aux ressources pédagogiques des deux établissements\n"
            "• Valorisation internationale du parcours professionnel"
        )
    else:
        
        dd_text = (
            "Double Diplomation — École High-Tech\n\n"
            "La double diplomation permet d'obtenir simultanément un diplôme marocain "
            "de l'École High-Tech et un diplôme d'État français.\n\n"
            "Filières concernées :\n"
            "• DevOps (Licence Bac+3 — Licence Professionnelle) : "
            "diplôme d'État français délivré par l'Université Claude Bernard Lyon 1\n"
            "• MIAGE (Master Bac+5 — Diplôme d'Ingénieur d'État) : "
            "diplôme d'État français délivré par l'Université Lyon 1 et Polytech Lyon\n\n"
            "Avantages de la double diplomation :\n"
            "• Diplôme marocain reconnu par l'État + Diplôme d'État français\n"
            "• Reconnaissance dans l'espace européen (système LMD)\n"
            "• Accès aux ressources pédagogiques des deux établissements\n"
            "• Valorisation internationale du parcours professionnel"
        )
    documents.append({
        "text": dd_text,
        "metadata": {
            "source": ecole.get("site_web", ""),
            "titre": "Double Diplomation",
            "section": "double_diplomation",
            "type": "texte",
            "langue": "fr",
        },
    })

     # ── 6. Stages ─────────────────────────────────────────────────────────────
   
    stages = data.get("stages", {})
    if stages:
        periodes = stages.get("periodes", [])
        nb_periodes = len(periodes)
        duree_totale = stages.get("duree_totale", "")
        stages_text = (
            f"Stages — {stages.get('description', '')}\n\n"
            f"Nombre de stages : {nb_periodes} stages sur {nb_periodes} ans (1 stage par année)\n"
            f"Durée totale cumulée : {duree_totale} sur l'ensemble du cursus de 5 ans\n\n"
            "Détail des 5 périodes de stage :\n"
            + "\n".join(
                f"• {p['annee']} — {p['type']} : {p.get('objectif', '')} {('('+p['duree']+')') if 'duree' in p else ''}"
                for p in periodes
            )
        )
        documents.append({
            "text": stages_text,
            "metadata": {
                "source": stages.get("url", ""),
                "titre": "Stages",
                "section": "stages",
                "type": "texte",
                "langue": "fr",
            },
        })

    # ── 7. Vie étudiante ──────────────────────────────────────────────────────
    vie = data.get("vie_etudiante", {})
    bde = vie.get("bureau_etudiants", {})
    alumni = vie.get("alumni", {})

    if bde:
        bde_text = (
            f"Bureau des Étudiants (BDE)\n\n"
            f"Pôles : {', '.join(bde.get('poles', []))}\n"
            f"Activités : {', '.join(bde.get('activites', []))}\n"
            f"{bde.get('etudiants_internationaux', '')}"
        )
        documents.append({
            "text": bde_text,
            "metadata": {
                "source": bde.get("url", ""),
                "titre": "Bureau des Étudiants",
                "section": "vie_etudiante",
                "type": "texte",
                "langue": "fr",
            },
        })

    if alumni:
        alumni_text = (
            f"Association Alumni — {alumni.get('association', '')}\n\n"
            + "\n".join(f"• {o}" for o in alumni.get("objectifs", []))
            + f"\n\nAvantage membre : {alumni.get('avantage_membre', '')}"
        )
        documents.append({
            "text": alumni_text,
            "metadata": {
                "source": alumni.get("url", ""),
                "titre": "Alumni High-Tech",
                "section": "vie_etudiante",
                "type": "texte",
                "langue": "fr",
            },
        })

    # ── 8. Relations école-entreprises ────────────────────────────────────────
    re = data.get("relations_entreprises", {})
    if re:
        re_text = (
            f"Relations École-Entreprises\n\n"
            f"{re.get('description', '')}\n\n"
            f"Missions :\n" + "\n".join(f"• {m}" for m in re.get("missions", []))
        )
        documents.append({
            "text": re_text,
            "metadata": {
                "source": re.get("url", ""),
                "titre": "Relations École-Entreprises",
                "section": "relations_entreprises",
                "type": "texte",
                "langue": "fr",
            },
        })

    # ── 9. Exemples de lauréats ───────────────────────────────────────────────
    laureats = data.get("exemples_laureats", [])
    if laureats:
        laureats_text = "Exemples de lauréats :\n" + "\n".join(
            f"• {l['nom']} — {l['poste']} chez {l['entreprise']}"
            for l in laureats
        )
        documents.append({
            "text": laureats_text,
            "metadata": {
                "source": ecole.get("site_web", ""),
                "titre": "Lauréats",
                "section": "laureats",
                "type": "liste",
                "langue": "fr",
            },
        })

    # ── 10. Formation continue ────────────────────────────────────────────────
    fc = data.get("formation_continue", {})
    if fc:
        fc_text = (
            f"Formation Continue — {fc.get('institut', '')}\n"
            f"Créé en {fc.get('cree_en', '')}\n\n"
            f"Formes : {', '.join(fc.get('formes', []))}\n"
            f"Cibles : {', '.join(fc.get('cibles', []))}"
        )
        documents.append({
            "text": fc_text,
            "metadata": {
                "source": fc.get("url", ""),
                "titre": "Formation Continue",
                "section": "formation_continue",
                "type": "texte",
                "langue": "fr",
            },
        })

    # ── 11. Contact École ─────────────────────────────────────────────────────
   
    contact = ecole.get("contact_ecole", {})
    if contact:
        telephones = ", ".join(contact.get("telephones", []))
        mots_cles_base  = contact.get("mots_cles", [])
        mots_cles_extra = [
            "scolarité", "frais de scolarité", "frais", "prix", "coût",
            "tarif", "combien", "inscription financière", "paiement",
        ]
        tous_mots_cles = list(dict.fromkeys(mots_cles_base + mots_cles_extra))
        mots_cles_str = ", ".join(tous_mots_cles)

        contact_text = (
            f"Contact et coordonnées de l'École High-Tech\n\n"
            f"Mots-clés : {mots_cles_str}\n\n"
            f"Campus : {contact.get('campus', '')}\n"
            f"Adresse : {contact.get('adresse_complete', '')}\n"
            f"Téléphones : {telephones}\n"
            f"WhatsApp : {contact.get('whatsapp', '')}\n"
            f"Fax : {contact.get('fax', '')}\n\n"
            f"Pour toute information non disponible ici (frais de scolarité, tarifs, "
            f"dates d'inscription, etc.), contactez directement l'école :\n"
            f"{contact.get('reponse_type', '')}"
        )
        documents.append({
            "text": contact_text,
            "metadata": {
                "source": ecole.get("contact", ""),
                "titre": "Contact École High-Tech",
                "section": "contact_ecole",
                "type": "contact",
                "langue": "fr",
            },
        })

    print(f"[loader] ✅  {len(documents)} documents chargés depuis la nouvelle structure JSON")
    return documents


if __name__ == "__main__":
    docs = load_scraped_json()
    print(f"\nExemple de document :\n{'-'*40}")
    if docs:
        print(f"text     : {docs[0]['text'][:200]}...")
        print(f"metadata : {docs[0]['metadata']}")


""""""