import html
import io
import os
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

try:
    from supabase import create_client
except Exception:
    create_client = None


st.set_page_config(page_title="Archétype ESG — Audit Extra-Financier, Benchmark & Impact", layout="wide")

NOM_SOLUTION = "Archétype ESG"
SURTITRE_SERIE = "SÉRIE ARCHÉTYPE • ÉVALUATION EXTRA-FINANCIÈRE, BENCHMARK & MULTI-RÉFÉRENTIELS"
SIGNATURE_SOLUTION = "Évaluer et situer la performance extra-financière des Entreprises, Collectivités et acteurs de l'ESS sur toute la France."
MENTION_IDENTITE = (
    "Archétype ESG — Audit extra-financier, positionnement sectoriel & pilotage d'impact "
    "(Entreprises privées, Collectivités territoriales & ESS) • Taxonomie UE, CSRD/VSME, ISO 26000, ODD & B-Corp."
)
SEUIL_POSITIF = 65.0

REGIONS_FRANCE = [
    "Auvergne-Rhône-Alpes",
    "Bourgogne-Franche-Comté",
    "Bretagne",
    "Centre-Val de Loire",
    "Corse",
    "Grand Est",
    "Hauts-de-France",
    "Île-de-France",
    "Normandie",
    "Nouvelle-Aquitaine",
    "Occitanie",
    "Pays de la Loire",
    "Provence-Alpes-Côte d'Azur",
    "Guadeloupe",
    "Martinique",
    "Guyane",
    "La Réunion",
    "Mayotte",
    "Échelle nationale / Multi-régions",
]

GABARITS_TAILLE: Dict[str, Dict[str, Any]] = {
    "Petite structure (TPE < 20 sal., asso locale, commune < 3 500 hab.)": {
        "code": "petite",
        "cible_formalisme": 45.0,
        "bonus_proportionnalite": 12.0,
        "nb_kpi_attendu": 4,
        "explication": (
            "Principe de proportionnalité : hors champ CSRD/Budget Vert obligatoire. L'audit valorise les preuves concrètes "
            "de terrain et n'exige pas un système documentaire lourd (cible de formalisme ramenée à 45/100, ~4 indicateurs suivis)."
        ),
    },
    "Structure intermédiaire (PME / ETI 20-250 sal., ville moyenne / EPCI)": {
        "code": "moyenne",
        "cible_formalisme": 65.0,
        "bonus_proportionnalite": 5.0,
        "nb_kpi_attendu": 8,
        "explication": (
            "Attendu de structuration intermédiaire : suivi annuel d'environ 8 indicateurs clés recommandé (standard volontaire PME VSME, "
            "Budget Vert simplifié ou bilan d'impact ESUS) avec instances de gouvernance formalisées (cible 65/100)."
        ),
    },
    "Grande structure (> 250 sal., grande entreprise, agglomération / métropole)": {
        "code": "grande",
        "cible_formalisme": 80.0,
        "bonus_proportionnalite": 0.0,
        "nb_kpi_attendu": 12,
        "explication": (
            "Exigence réglementaire complète : assujettissement fréquent à la CSRD, au Budget Vert I4CE / SPASER ou aux "
            "obligations étendues de vigilance, avec traçabilité auditée d'au moins 12 indicateurs (cible 80/100)."
        ),
    },
}

# Intégration de repères statistiques sectoriels français (Médiane des pairs vs Top 10 % Étalon)
FAMILLES_ENTITES: Dict[str, Dict[str, Any]] = {
    "Entreprise privée (TPE, PME, ETI, Industrie & Services)": {
        "statuts": [
            "SAS / SARL / SA (société commerciale classique)",
            "Société à Mission (qualité statutaire loi PACTE)",
            "Entreprise labellisée RSE (Lucie, Engagé RSE, B-Corp…)",
            "Filiale / Société de projet (SPV)",
        ],
        "secteurs": {
            "Industrie, Production, BTP & Logistique": {
                "poids": {"social": 0.25, "territorial": 0.15, "env": 0.30, "gouv": 0.15, "mesure": 0.15},
                "kpi_label": "Taux de réduction de la sinistralité AT/MP & maintien en emploi durable (%)",
                "kpi_cible": 70.0,
                "odd_defaut": ["ODD 8 — Travail décent & croissance", "ODD 9 — Industrie & innovation durables", "ODD 12 — Production responsable"],
                "etalon_nom": "Top 10 % — PME/ETI Industrielle Société à Mission / Engagé RSE",
                "etalon_scores": [88.0, 84.0, 92.0, 88.0, 90.0],
                "mediane_nom": "Médiane PME/ETI Industrielles France (repères INSEE / Bpifrance Le Lab / ADEME)",
                "mediane_scores": [58.0, 56.0, 52.0, 54.0, 48.0],
                "bench_data": {
                    "kpi_metier_median": 55.0,
                    "emplois_cibles_median": 9.0,
                    "achats_locaux_median": 48.0,
                    "valo_matiere_median": 58.0,
                    "femmes_instances_median": 29.0,
                    "ratio_salarial_median": 6.8,
                    "bcorp_moyen": 53.0,
                    "source_stat": "Enquêtes PME Bpifrance Le Lab, DARES (sinistralité/emploi) & ADEME Déchets industriels",
                },
            },
            "Services, Conseil, Numérique & Commerce": {
                "poids": {"social": 0.30, "territorial": 0.15, "env": 0.20, "gouv": 0.20, "mesure": 0.15},
                "kpi_label": "Taux de rétention, accès à la formation qualifiante & parité (%)",
                "kpi_cible": 75.0,
                "odd_defaut": ["ODD 8 — Travail décent & croissance", "ODD 5 — Égalité entre les sexes", "ODD 13 — Action climatique"],
                "etalon_nom": "Top 10 % — Entreprise Tertiaire certifiée B-Corp (> 95/200) & VSME",
                "etalon_scores": [90.0, 82.0, 86.0, 91.0, 90.0],
                "mediane_nom": "Médiane Entreprises Tertiaires France (repères INSEE / DARES / B Lab)",
                "mediane_scores": [61.0, 52.0, 55.0, 58.0, 50.0],
                "bench_data": {
                    "kpi_metier_median": 62.0,
                    "emplois_cibles_median": 11.0,
                    "achats_locaux_median": 42.0,
                    "valo_matiere_median": 54.0,
                    "femmes_instances_median": 36.0,
                    "ratio_salarial_median": 7.5,
                    "bcorp_moyen": 55.0,
                    "source_stat": "DARES (formation/égalité F-H), INSEE Entreprises & base B Impact Assessment tertiaire",
                },
            },
        },
        "contextes_fin": [
            "Diagnostic RSE / ESG interne & feuille de route stratégique",
            "Financement bancaire / Prêt à impact (bonification taux ESG)",
            "Entrée au capital (Private Equity / Fonds à impact / Banque des Territoires)",
            "Réponse appels d'offres publics / grands donneurs d'ordres (clauses RSE)",
        ],
    },
    "Collectivité territoriale & Acteur public local": {
        "statuts": [
            "Commune / Ville",
            "EPCI (Communauté de communes, Agglomération, Métropole)",
            "Département / Région / Syndicat mixte",
            "Entreprise Publique Locale (SEM / SPL / SEMOP) ou OPH",
        ],
        "secteurs": {
            "Services publics locaux, Aménagement & Équipements": {
                "poids": {"social": 0.25, "territorial": 0.30, "env": 0.25, "gouv": 0.10, "mesure": 0.10},
                "kpi_label": "Taux d'accès aux services publics de proximité & clauses d'insertion (%)",
                "kpi_cible": 70.0,
                "odd_defaut": ["ODD 11 — Villes & communautés durables", "ODD 13 — Action climatique", "ODD 10 — Réduction des inégalités"],
                "etalon_nom": "Top 10 % — Collectivité Territoire Engagé 5 étoiles (Budget Vert + SPASER)",
                "etalon_scores": [88.0, 93.0, 90.0, 88.0, 88.0],
                "mediane_nom": "Médiane Collectivités & EPCI France (repères ADEME / OFGL / OECP)",
                "mediane_scores": [62.0, 66.0, 56.0, 62.0, 52.0],
                "bench_data": {
                    "kpi_metier_median": 56.0,
                    "emplois_cibles_median": 14.0,
                    "achats_locaux_median": 46.0,
                    "valo_matiere_median": 55.0,
                    "femmes_instances_median": 44.0,
                    "ratio_salarial_median": 4.6,
                    "bcorp_moyen": 64.0,
                    "source_stat": "Observatoire économique de la commande publique (OECP), ADEME Territoire Engagé & I4CE",
                },
            },
            "Cohésion sociale, Santé de proximité & Éducation": {
                "poids": {"social": 0.35, "territorial": 0.30, "env": 0.15, "gouv": 0.10, "mesure": 0.10},
                "kpi_label": "Taux de couverture des publics prioritaires / fragiles du territoire (%)",
                "kpi_cible": 75.0,
                "odd_defaut": ["ODD 3 — Bonne santé & bien-être", "ODD 4 — Éducation de qualité", "ODD 10 — Réduction des inégalités"],
                "etalon_nom": "Top 10 % — Collectivité / EPL à haute utilité sociale territoriale",
                "etalon_scores": [92.0, 92.0, 84.0, 88.0, 86.0],
                "mediane_nom": "Médiane Acteurs publics sociaux & EPL (repères DREES / Banque des Territoires)",
                "mediane_scores": [66.0, 68.0, 53.0, 62.0, 51.0],
                "bench_data": {
                    "kpi_metier_median": 61.0,
                    "emplois_cibles_median": 16.0,
                    "achats_locaux_median": 48.0,
                    "valo_matiere_median": 52.0,
                    "femmes_instances_median": 47.0,
                    "ratio_salarial_median": 4.4,
                    "bcorp_moyen": 66.0,
                    "source_stat": "DREES Action sociale des collectivités, DGCL (parité/RH) & Fédération des EPL",
                },
            },
        },
        "contextes_fin": [
            "Évaluation politique publique / Rapport annuel de développement durable",
            "Instruction Prêt Vert / Intracting / Fonds Vert / Banque des Territoires",
            "Investissement en SEM / SPL / Foncière territoriale",
        ],
    },
    "Structure ESS, Formation & Association (dont périmètre CDC)": {
        "statuts": [
            "Association loi 1901 (avec activité économique)",
            "SCIC / SCOP (Société coopérative)",
            "SAS / SA de l'ESS (statuts loi 2014)",
            "SAS / Structure agréée ESUS",
            "Fondation / Fonds de dotation / Mutuelle",
        ],
        "secteurs": {
            "Inclusion dans l'emploi (SIAE, EA, ESAT, STPA)": {
                "poids": {"social": 0.35, "territorial": 0.20, "env": 0.15, "gouv": 0.15, "mesure": 0.15},
                "kpi_label": "Taux de sorties dynamiques vers l'emploi durable ou qualifiant (%)",
                "kpi_cible": 62.0,
                "odd_defaut": ["ODD 8 — Travail décent & croissance", "ODD 10 — Réduction des inégalités", "ODD 4 — Éducation de qualité"],
                "etalon_nom": "Top 10 % — Réseau d'Insertion & Réemploi ESUS (> 65 % sorties positives)",
                "etalon_scores": [93.0, 88.0, 86.0, 90.0, 90.0],
                "mediane_nom": "Médiane nationale SIAE / EA (repères DARES IAE / Inclusion / ESS France)",
                "mediane_scores": [69.0, 66.0, 61.0, 68.0, 56.0],
                "bench_data": {
                    "kpi_metier_median": 53.0,
                    "emplois_cibles_median": 58.0,
                    "achats_locaux_median": 56.0,
                    "valo_matiere_median": 68.0,
                    "femmes_instances_median": 48.0,
                    "ratio_salarial_median": 3.8,
                    "bcorp_moyen": 82.0,
                    "source_stat": "DARES (bilans annuels IAE / sorties dynamiques), ASP & Observatoire national de l'ESS",
                },
            },
            "Formation professionnelle & Compétences": {
                "poids": {"social": 0.35, "territorial": 0.20, "env": 0.10, "gouv": 0.15, "mesure": 0.20},
                "kpi_label": "Taux d'insertion professionnelle ou certification à 6 mois (%)",
                "kpi_cible": 75.0,
                "odd_defaut": ["ODD 4 — Éducation de qualité", "ODD 8 — Travail décent & croissance", "ODD 5 — Égalité entre les sexes"],
                "etalon_nom": "Top 10 % — Organisme / CFA Inclusif certifié Qualiopi sans réserve",
                "etalon_scores": [93.0, 86.0, 80.0, 88.0, 94.0],
                "mediane_nom": "Médiane Organismes de Formation & CFA (repères France Compétences / DARES)",
                "mediane_scores": [65.0, 60.0, 54.0, 63.0, 62.0],
                "bench_data": {
                    "kpi_metier_median": 64.0,
                    "emplois_cibles_median": 18.0,
                    "achats_locaux_median": 50.0,
                    "valo_matiere_median": 55.0,
                    "femmes_instances_median": 46.0,
                    "ratio_salarial_median": 4.5,
                    "bcorp_moyen": 74.0,
                    "source_stat": "France Compétences, système InserJeunes / DARES & référentiel national Qualiopi",
                },
            },
            "Tiers-lieux, Petite enfance, Handicap & Foncières solidaires": {
                "poids": {"social": 0.30, "territorial": 0.25, "env": 0.20, "gouv": 0.15, "mesure": 0.10},
                "kpi_label": "Part de bénéficiaires fragiles / QPV / zones rurales accompagnés (%)",
                "kpi_cible": 55.0,
                "odd_defaut": ["ODD 11 — Villes & communautés durables", "ODD 3 — Bonne santé & bien-être", "ODD 10 — Réduction des inégalités"],
                "etalon_nom": "Top 10 % — SCIC / Foncière Solidaire ESUS à gouvernance partagée",
                "etalon_scores": [91.0, 92.0, 88.0, 91.0, 86.0],
                "mediane_nom": "Médiane Associations, Tiers-lieux & Médico-social (France Tiers-Lieux / ESS France)",
                "mediane_scores": [68.0, 70.0, 60.0, 67.0, 52.0],
                "bench_data": {
                    "kpi_metier_median": 46.0,
                    "emplois_cibles_median": 24.0,
                    "achats_locaux_median": 58.0,
                    "valo_matiere_median": 62.0,
                    "femmes_instances_median": 52.0,
                    "ratio_salarial_median": 3.6,
                    "bcorp_moyen": 80.0,
                    "source_stat": "Recensement France Tiers-Lieux, DREES (petite enfance/handicap) & ESS France",
                },
            },
        },
        "contextes_fin": [
            "Fonds propres CDC / Banque des Territoires (> 200 k€ en pari-passu)",
            "Quasi-fonds propres (Titres participatifs, Titres associatifs, OC, Prêt subordonné)",
            "Financement solidaire (France Active, Phitrust, Contrats à impact, Mécénat)",
            "Diagnostic extra-financier autonome & structuration RSE/ESUS",
        ],
    },
}

PALIERS_OBJECTIVES: Dict[str, List[Tuple[str, float]]] = {
    "social_qual": [
        ("Niveau 1 (20 pts) — Aucun suivi RH structuré ; absentéisme/turn-over subi", 20.0),
        ("Niveau 2 (40 pts) — Respect des minima légaux uniquement (DUERP de base)", 40.0),
        ("Niveau 3 (60 pts) — Politique active : plan de formation, entretiens & prévention", 60.0),
        ("Niveau 4 (80 pts) — Engagements mesurés : accords QVCT, parité, inclusion handicap/jeunes", 80.0),
        ("Niveau 5 (95 pts) — Exemplaire / labellisé : parcours qualifiants, maintien en emploi & fort impact prouvé", 95.0),
    ],
    "territorial_qual": [
        ("Niveau 1 (20 pts) — Faible lien local ; fournisseurs éloignés et accès tarifaire standard", 20.0),
        ("Niveau 2 (40 pts) — Ancrage ponctuel sans politique d'achats locaux ni ciblage territorial", 40.0),
        ("Niveau 3 (60 pts) — Partenariats locaux réguliers et attention portée à l'accessibilité", 60.0),
        ("Niveau 4 (80 pts) — Implantation utile (rural/QPV), charte achats locaux/ESS & tarifs adaptés", 80.0),
        ("Niveau 5 (95 pts) — Pôle structurant du territoire : co-construction locale, SPASER/circuits courts > 60 %", 95.0),
    ],
    "env_qual": [
        ("Niveau 1 (20 pts) — Aucune mesure des consommations ni tri structuré", 20.0),
        ("Niveau 2 (40 pts) — Tri réglementaire de base et suivi ponctuel des factures", 40.0),
        ("Niveau 3 (60 pts) — Plan de sobriété actif (consignes, LED, éco-conduite) & filières recyclage", 60.0),
        ("Niveau 4 (80 pts) — Bilan GES/audit réalisé, réduction mesurée, réemploi & sobriété foncière (ZAN)", 80.0),
        ("Niveau 5 (95 pts) — Trajectoire alignée SNBC (-4,2 %/an), bâti rénové & conformité DNSH complète", 95.0),
    ],
    "gouv_qual": [
        ("Niveau 1 (20 pts) — Décisions isolées sans organe de contrôle ni règles d'éthique écrites", 20.0),
        ("Niveau 2 (40 pts) — Instances purement formelles (AG annuelle minimale)", 40.0),
        ("Niveau 3 (60 pts) — Gouvernance active (CA/CS/Comité régulier), comptes transparents & éthique", 60.0),
        ("Niveau 4 (80 pts) — Parties prenantes associées (salariés/usagers), écarts salariaux maîtrisés & charte conflits", 80.0),
        ("Niveau 5 (95 pts) — Gouvernance exemplaire : comité d'impact dédié, administrateurs indépendants, statut Mission/ESUS", 95.0),
    ],
    "mesure_qual": [
        ("Niveau 1 (20 pts) — Aucun indicateur extra-financier suivi", 20.0),
        ("Niveau 2 (40 pts) — Quelques chiffres épars non consolidés", 40.0),
        ("Niveau 3 (60 pts) — Tableau de bord interne suivi une fois par an par la direction", 60.0),
        ("Niveau 4 (80 pts) — Reporting structuré (norme PME VSME, Budget Vert ou bilan social/impact documenté)", 80.0),
        ("Niveau 5 (95 pts) — Reporting complet audité / vérifié par un tiers (CSRD, B-Corp, évaluation externe)", 95.0),
    ],
}

MODES_EVALUATION_T1 = [
    "1. Évaluation sur données chiffrées & grilles à paliers objectifs (structures documentées)",
    "2. Diagnostic guidé par questionnaire d'entretien — 10 questions (structures sans reporting RSE)",
]

LISTE_ODD = [
    "ODD 1 — Éradication de la pauvreté",
    "ODD 3 — Bonne santé & bien-être",
    "ODD 4 — Éducation de qualité",
    "ODD 5 — Égalité entre les sexes",
    "ODD 7 — Énergie propre & abordable",
    "ODD 8 — Travail décent & croissance",
    "ODD 9 — Industrie & innovation durables",
    "ODD 10 — Réduction des inégalités",
    "ODD 11 — Villes & communautés durables",
    "ODD 12 — Production responsable",
    "ODD 13 — Action climatique",
]

CONTROLES_GARANTIES = {
    "gar_objet_lucrativite": {
        "label": "1. Cohérence de l'objet social, utilité collective & partage équilibré de la valeur",
        "desc": "Pour l'ESS : respect des principes ESS/ESUS. Pour les Entreprises : équilibre du partage de la valeur et loyauté des pratiques. Pour les Collectivités : intérêt général et équité d'accès.",
        "risque_ko": "Remise en cause de l'éligibilité aux financements dédiés (ESS, prêts à impact, dotations) ou risque d'image.",
    },
    "gar_dnsh_taxonomie": {
        "label": "2. Taxonomie européenne — Principe DNSH (« Absence de préjudice environnemental important »)",
        "desc": "Vérification que l'activité et les projets ne causent pas de dégradation grave sur le climat, l'eau, l'économie circulaire, la pollution ou la biodiversité.",
        "risque_ko": "Exclusion des fonds alignés Taxonomie UE / prêts verts et non-conformité environnementale.",
    },
    "gar_droits_sociaux": {
        "label": "3. Droits sociaux fondamentaux, santé-sécurité, égalité F/H & non-discrimination",
        "desc": "Respect strict du droit du travail, prévention des risques professionnels (DUERP), égalité professionnelle femmes-hommes et lutte contre les discriminations.",
        "risque_ko": "Risque juridique et pénal employeur, dégradation du climat social et blocage investisseur institutionnel.",
    },
    "gar_probite_gouvernance": {
        "label": "4. Probité, prévention des conflits d'intérêts, LCB-FT & transparence des comptes",
        "desc": "Lutte contre la corruption (Sapin II), déclaration des conflits d'intérêts, conformité LCB-FT et sincérité des informations financières et extra-financières.",
        "risque_ko": "Risque de gouvernance critique bloquant tout engagement financier ou partenariat public.",
    },
}

REFERENTIELS_META = [
    ("ref_taxonomie", "1. Taxonomie européenne & DNSH"),
    ("ref_csrd_vsme", "2. CSRD & Norme volontaire VSME (PME / ESS)"),
    ("ref_iso26000", "3. Norme internationale ISO 26000 (RSO)"),
    ("ref_bcorp", "4. Référentiel B-Corp (BIA sur 200 pts)"),
    ("ref_odd", "5. Objectifs de Développement Durable (ODD — ONU)"),
]

ACTIONS_IMPACT_TYPES = [
    "Structuration gouvernance, comité RSE/impact & reporting VSME (0 € CAPEX — organisationnel)",
    "Politique RH : égalité F/H, santé-sécurité, formation & inclusion (0 € CAPEX — organisationnel)",
    "Charte achats locaux/responsables & ancrage territorial (0 € CAPEX — organisationnel)",
    "Sobriété énergétique, tri/réemploi & mise en conformité DNSH (0 € CAPEX ou investissement ciblé)",
    "Déploiement d'une offre accessible aux publics fragiles / zones sous-denses (programmatique)",
    "Outillage de mesure d'impact & audit/labellisation externe (outillage)",
    "Autre action d'amélioration extra-financière (saisie libre)",
]

TABLE_SEUILS_ESG = [
    {"Tranche de note (/100)": "Moins de 48 / 100", "Avis généré": "Défavorable / Non conforme", "Signification opérationnelle": "Maturité insuffisante ou risques extra-financiers majeurs non maîtrisés."},
    {"Tranche de note (/100)": "De 48 à 64,9 / 100", "Avis généré": "Vigilance / Plan requis", "Signification opérationnelle": "Démarche engagée mais incomplète. Note plafonnée à 59/100 si une garantie fondamentale est Non conforme."},
    {"Tranche de note (/100)": "À partir de 65 / 100 (Seuil)", "Avis généré": "Positif (ou Positif sous condition)", "Signification opérationnelle": "Seuil de validation atteint : fondamentaux ESG solides (Positif ferme si preuves vérifiées)."},
    {"Tranche de note (/100)": "90 / 100 et plus", "Avis généré": "Profil Étalon (Top 10 %)", "Signification opérationnelle": "Acteurs pionniers servant de repère d'excellence sectorielle."},
]

TABLE_ECHELLE_BCORP = [
    {"Score sur 200 (BIA)": "~ 50,9 / 200", "Repère international B Lab": "Moyenne mondiale d'une entreprise classique", "Interprétation": "Impact standard / passif sans structuration spécifique."},
    {"Score sur 200 (BIA)": "80 / 200", "Repère international B Lab": "Seuil officiel d'éligibilité au label B-Corp", "Interprétation": "Modèle d'affaires engagé, structuré et vérifiable."},
    {"Score sur 200 (BIA)": "100 à 125 / 200", "Repère international B Lab": "Performance avancée / mature", "Interprétation": "Structure à fort impact natif (ESUS, SCIC, Société à Mission aboutie)."},
    {"Score sur 200 (BIA)": "130+ / 200", "Repère international B Lab": "Pionniers régénératifs mondiaux", "Interprétation": "Création de valeur sociale et écologique maximale sur les 5 domaines."},
]

LEXIQUE_ESG: List[Tuple[str, str, str]] = [
    (
        "Seuil ESG de validation (65 / 100) & Verrou de conformité (59 / 100)",
        "Dans la Série Archétype, 65/100 constitue la barre à partir de laquelle les fondamentaux extra-financiers valident un avis Positif. En revanche, si l'une des 4 garanties fondamentales (DNSH, droit social, probité, objet social) est Non conforme, le score est plafonné à 59/100.",
        "À retenir : une excellente performance sociale ne compense jamais une infraction grave au droit du travail, à l'éthique ou à l'environnement.",
    ),
    (
        "Équivalent B-Corp (/ 200 points) — Pourquoi une échelle sur 200 ?",
        "Le standard international B-Corp (B Impact Assessment) est noté sur 200 points : une entreprise ordinaire obtient en moyenne 50,9/200 et le seuil minimum de certification est fixé à 80/200. Archétype ESG convertit votre score (/100 × 1,38) sur cette échelle reconnue par les investisseurs.",
        "À retenir : le terme 'Équivalent B-Corp' situe l'exigence du modèle face au seuil de 80/200, sans prétendre délivrer la certification officielle réservée à B Lab.",
    ),
    (
        "Médiane sectorielle des pairs vs Profil Étalon (90+)",
        "Chaque dossier est comparé à deux repères issus des statistiques publiques françaises (INSEE, DARES, DREES, ADEME, ESS France, OECP) : 1) la Médiane observée sur les structures comparables du même secteur, et 2) le Top 10 % des acteurs exemplaires (Étalon 90+).",
        "À retenir : comparer une PME ou association uniquement au Top 10 % serait décourageant ; la médiane sectorielle montre immédiatement si elle fait mieux que ses pairs.",
    ),
    (
        "Effectif interne (ETP) vs Portée externe annuelle (Public touché)",
        "L'effectif en ETP mesure l'emploi direct créé par la structure, tandis que le volume annuel touché comptabilise les bénéficiaires accompagnés (ESS/formation), les habitants usagers (collectivité) ou les clients servis (entreprise).",
        "À retenir : croiser ces deux grandeurs permet d'apprécier l'effet démultiplicateur social ou territorial de l'organisation.",
    ),
    (
        "Comment sont objectivés les scores sur 100 (zéro pourcentage arbitraire) ?",
        "Chaque pilier combine 50 % d'indicateurs chiffrés vérifiables (taux métier, achats locaux, valorisation déchets, parité, ratio salarial, nombre de KPI) et 50 % d'échelle normative à 5 paliers explicites (20, 40, 60, 80 et 95 points).",
        "À retenir : passer d'un palier au suivant suppose un élément factuel vérifiable (charte appliquée, accord signé, bilan mesuré ou audit tiers).",
    ),
    (
        "Principe de proportionnalité selon la taille (TPE / PME / Grande structure)",
        "Les exigences de formalisme documentaire (pilier 5) s'adaptent automatiquement au gabarit : 4 indicateurs suivis suffisent à une TPE/association locale (cible 45/100), contre 8 en PME/EPCI (cible 65/100) et 12+ en grande structure (cible 80/100).",
        "À retenir : on évalue la sincérité de l'action proportionnellement aux moyens administratifs disponibles.",
    ),
    (
        "Taxonomie européenne & Principe DNSH",
        "Grille réglementaire de l'Union européenne exigeant qu'une activité contribue durablement à un objectif écologique ou social sans causer de préjudice important (Do No Significant Harm) sur le climat, l'eau, la circularité, la pollution ou la biodiversité.",
        "À retenir : critère incontournable des banques, de Bpifrance et de la Banque des Territoires pour accorder des financements verts ou à impact.",
    ),
    (
        "CSRD, Norme volontaire PME (VSME) & ISO 26000",
        "La CSRD impose un reporting normé aux grandes entreprises ; la norme VSME (EFRAG) en est la version légère officielle pour les PME et l'ESS ; l'ISO 26000 structure la démarche autour de 7 piliers sociétaux et territoriaux.",
        "À retenir : adopter la trame VSME permet à une PME ou structure ESS de répondre aux demandes des financeurs et grands donneurs d'ordres sans lourdeur excessive.",
    ),
]


# =============================================================================
# STYLE & BANDEAU BLEU SÉRIE ARCHÉTYPE
# =============================================================================
def inject_archetype_styles() -> None:
    st.markdown(
        """
        <style>
          .arch-banner {
            background: linear-gradient(135deg, #172554 0%, #1e3a8a 60%, #1d4ed8 100%);
            color: #ffffff;
            padding: 20px 26px;
            border-radius: 12px;
            border-left: 6px solid #38bdf8;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.12);
            margin-bottom: 18px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 18px;
            flex-wrap: wrap;
          }
          .arch-kicker {
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #93c5fd;
            margin-bottom: 4px;
          }
          .arch-title {
            font-size: 24px;
            font-weight: 800;
            color: #ffffff;
            margin: 0 0 6px 0;
            line-height: 1.2;
          }
          .arch-sub {
            font-size: 13px;
            color: #dbeafe;
            margin: 0;
            line-height: 1.45;
          }
          .arch-kpi-box {
            background: rgba(255, 255, 255, 0.10);
            border: 1px solid rgba(191, 219, 254, 0.30);
            border-radius: 10px;
            padding: 12px 18px;
            text-align: right;
            min-width: 255px;
          }
          .arch-score {
            font-size: 26px;
            font-weight: 800;
            color: #ffffff;
            line-height: 1.1;
          }
          .arch-delta {
            font-size: 12px;
            color: #bfdbfe;
            margin-top: 3px;
          }
          .arch-badge {
            display: inline-block;
            margin-top: 6px;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 11.5px;
            font-weight: 700;
            background: #ecfdf5;
            color: #065f46;
          }
          .arch-badge-warn {
            background: #fffbeb;
            color: #92400e;
          }
          .arch-badge-ko {
            background: #fef2f2;
            color: #991b1b;
          }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_archetype_banner(
    titre: str,
    sous_titre: str,
    score: Optional[float] = None,
    mediane_sect: Optional[float] = None,
    bcorp_eq: Optional[float] = None,
    statut: Optional[str] = None,
) -> None:
    t_esc = html.escape(titre)
    st_esc = html.escape(sous_titre)
    kicker_esc = html.escape(f"{SURTITRE_SERIE} — {NOM_SOLUTION.upper()}")

    right_html = ""
    if score is not None and bcorp_eq is not None and statut is not None:
        st_clean = html.escape(statut)
        badge_cls = "arch-badge"
        if "Vigilance" in statut or "condition" in statut:
            badge_cls = "arch-badge arch-badge-warn"
        elif "Défavorable" in statut or "Non conforme" in statut:
            badge_cls = "arch-badge arch-badge-ko"
        med_txt = f" • Médiane pairs : {mediane_sect:.0f}/100" if mediane_sect is not None else ""
        right_html = (
            f"<div class='arch-kpi-box'>"
            f"<div class='arch-score'>{score:.1f} <span style='font-size:15px;font-weight:600;color:#bfdbfe;'>/ 100</span></div>"
            f"<div class='arch-delta'>Seuil : 65{med_txt} • Éq. B-Corp : {bcorp_eq:.0f}/200</div>"
            f"<div class='{badge_cls}'>Avis : {st_clean}</div>"
            f"</div>"
        )

    st.markdown(
        f"<div class='arch-banner'>"
        f"<div style='flex:1;min-width:280px;'>"
        f"<div class='arch-kicker'>{kicker_esc}</div>"
        f"<div class='arch-title'>{t_esc}</div>"
        f"<div class='arch-sub'>{st_esc}</div>"
        f"</div>"
        f"{right_html}"
        f"</div>",
        unsafe_allow_html=True,
    )


# =============================================================================
# UTILITAIRES ROBUSTES & PERSISTANCE SUPABASE
# =============================================================================
def s_float(val: Any, default: float = 0.0) -> float:
    try:
        if val is None:
            return default
        f = float(val)
        return default if pd.isna(f) else f
    except Exception:
        return default


def s_int(val: Any, default: int = 1) -> int:
    try:
        if val is None:
            return default
        return int(float(val))
    except Exception:
        return default


def get_secret_or_env(key: str) -> str:
    try:
        if key in st.secrets and st.secrets[key]:
            return str(st.secrets[key]).strip()
    except Exception:
        pass
    return os.environ.get(key, "").strip()


@st.cache_resource
def init_supabase_client() -> Optional[Any]:
    url = get_secret_or_env("SUPABASE_URL")
    key = get_secret_or_env("SUPABASE_KEY")
    if not url or not key or create_client is None:
        return None
    try:
        return create_client(url, key)
    except Exception:
        return None


def palier_score_from_idx(cle: str, idx: int) -> float:
    lst = PALIERS_OBJECTIVES[cle]
    i_clean = max(0, min(len(lst) - 1, int(idx)))
    return float(lst[i_clean][1])


def default_suivi_esg(score_base: float, volume_base: int) -> List[Dict[str, Any]]:
    return [
        {"Exercice": "Année N (T+1)", "actif": True, "score_constate": round(min(96.0, score_base + 4.0), 1), "volume_impact": int(volume_base * 1.08)},
        {"Exercice": "Année N+1 (T+2)", "actif": False, "score_constate": round(min(96.0, score_base + 8.0), 1), "volume_impact": int(volume_base * 1.16)},
        {"Exercice": "Année N+2 (T+3)", "actif": False, "score_constate": round(min(96.0, score_base + 11.0), 1), "volume_impact": int(volume_base * 1.25)},
    ]


def sanitize_dossier_esg(raw: Dict[str, Any], idx: int = 1) -> Dict[str, Any]:
    d = dict(raw) if isinstance(raw, dict) else {}
    d["id"] = str(d.get("id", f"esg-{idx}"))
    d["nom_cible"] = str(d.get("nom_cible", f"Entité auditée {idx}"))

    familles = list(FAMILLES_ENTITES.keys())
    if d.get("famille_entite") not in familles:
        d["famille_entite"] = familles[2] if d.get("filiere") else familles[0]
    fam_meta = FAMILLES_ENTITES[d["famille_entite"]]

    secteurs = list(fam_meta["secteurs"].keys())
    if d.get("secteur") not in secteurs:
        d["secteur"] = secteurs[0]
    sec_meta = fam_meta["secteurs"][d["secteur"]]

    if d.get("statut_juridique") not in fam_meta["statuts"]:
        d["statut_juridique"] = fam_meta["statuts"][0]
    if d.get("contexte_intervention") not in fam_meta["contextes_fin"]:
        d["contexte_intervention"] = fam_meta["contextes_fin"][0]

    tailles = list(GABARITS_TAILLE.keys())
    if d.get("taille_structure") not in tailles:
        d["taille_structure"] = tailles[1]

    if d.get("region") not in REGIONS_FRANCE:
        d["region"] = "Auvergne-Rhône-Alpes"
    d.setdefault("localite_cp", "69000 — Lyon")

    d["montant_operation_ke"] = s_float(d.get("montant_operation_ke", d.get("ticket_cdc_ke", 350.0)), 350.0)
    d["besoin_global_ke"] = s_float(d.get("besoin_global_ke", d.get("besoin_total_ke", 900.0)), 900.0)
    d["cofinancement_valide"] = bool(d.get("cofinancement_valide", d.get("pari_passu_ok", True)))
    d["preuves_validees"] = bool(d.get("preuves_validees", False))
    d.setdefault("source_donnees", "Données sociales/RSE internes & revue documentaire")
    d["horizon_ans"] = max(2, min(10, s_int(d.get("horizon_ans"), 5)))

    if d.get("mode_evaluation") not in MODES_EVALUATION_T1:
        d["mode_evaluation"] = MODES_EVALUATION_T1[0]

    d["etp_totaux"] = s_float(d.get("etp_totaux"), 45.0)
    d["part_emplois_cibles_pct"] = s_float(d.get("part_emplois_cibles_pct", d.get("part_emplois_inclusifs_pct", 25.0)), 25.0)
    d["volume_public_annuel"] = max(1, s_int(d.get("volume_public_annuel", d.get("beneficiaires_annuels", 250)), 250))
    d["kpi_metier_pct"] = s_float(d.get("kpi_metier_pct", d.get("kpi_sectoriel_val", sec_meta["kpi_cible"] - 5.0)), 65.0)
    d["palier_social_idx"] = max(0, min(4, s_int(d.get("palier_social_idx"), 2)))

    d["part_achats_locaux_pct"] = s_float(d.get("part_achats_locaux_pct", d.get("achats_locaux_ess_pct", 50.0)), 50.0)
    d["part_activite_zone_prio_pct"] = s_float(d.get("part_activite_zone_prio_pct", d.get("implantation_prioritaire_pct", 40.0)), 40.0)
    d["palier_territorial_idx"] = max(0, min(4, s_int(d.get("palier_territorial_idx"), 2)))

    d["part_energie_sobre_enr_pct"] = s_float(d.get("part_energie_sobre_enr_pct"), 45.0)
    d["taux_valorisation_matiere_pct"] = s_float(d.get("taux_valorisation_matiere_pct"), 65.0)
    d["palier_env_idx"] = max(0, min(4, s_int(d.get("palier_env_idx"), 2)))
    d["importer_score_externe_env"] = bool(d.get("importer_score_externe_env", False))
    d["score_env_externe"] = s_float(d.get("score_env_externe", d.get("score_archetype_vert", 72.0)), 72.0)

    d["part_femmes_instances_pct"] = s_float(d.get("part_femmes_instances_pct", d.get("part_femmes_codir_pct", 45.0)), 45.0)
    d["ratio_equite_salariale"] = s_float(d.get("ratio_equite_salariale", d.get("ecart_salarial_ratio", 4.5)), 4.5)
    d["palier_gouv_idx"] = max(0, min(4, s_int(d.get("palier_gouv_idx"), 2)))

    d["nb_indicateurs_suivis"] = max(0, s_int(d.get("nb_indicateurs_suivis"), 6))
    d["palier_mesure_idx"] = max(0, min(4, s_int(d.get("palier_mesure_idx"), 2)))

    d["cible_score_direction"] = s_float(d.get("cible_score_direction"), 76.0)

    if not isinstance(d.get("odd_retenus"), list) or not d["odd_retenus"]:
        d["odd_retenus"] = list(sec_meta["odd_defaut"])

    if not isinstance(d.get("garanties_commentaires"), dict):
        d["garanties_commentaires"] = {}
    for k_g in CONTROLES_GARANTIES:
        if d.get(k_g) not in ("Conforme", "Partiel / À formaliser", "Non conforme"):
            d[k_g] = "Conforme"
        d["garanties_commentaires"].setdefault(k_g, "")

    if not isinstance(d.get("referentiels_commentaires"), dict):
        d["referentiels_commentaires"] = {}
    for k_r, _ in REFERENTIELS_META:
        d["referentiels_commentaires"].setdefault(k_r, "")

    if not isinstance(d.get("actions_liste"), list):
        d["actions_liste"] = []

    d["suivi_actif"] = bool(d.get("suivi_actif", False))
    defs_s = default_suivi_esg(68.0, d["volume_public_annuel"])
    suivi_in = d.get("suivi_3ans")
    if not isinstance(suivi_in, list) or len(suivi_in) != 3:
        d["suivi_3ans"] = defs_s
    else:
        clean_s = []
        for j in range(3):
            it = suivi_in[j] if isinstance(suivi_in[j], dict) else {}
            clean_s.append({
                "Exercice": defs_s[j]["Exercice"],
                "actif": bool(it.get("actif", j == 0)),
                "score_constate": s_float(it.get("score_constate"), defs_s[j]["score_constate"]),
                "volume_impact": max(0, s_int(it.get("volume_impact", it.get("beneficiaires")), defs_s[j]["volume_impact"])),
            })
        d["suivi_3ans"] = clean_s

    d.setdefault("diagnostic_editable", "")
    d.setdefault("plan_editable", "")
    d.setdefault("avis_editable", "")
    return d


def default_dossiers_esg() -> List[Dict[str, Any]]:
    fams = list(FAMILLES_ENTITES.keys())
    tailles = list(GABARITS_TAILLE.keys())
    raw_list = [
        {
            "id": "esg-pme-aura",
            "nom_cible": "SAS Alpes Éco-Composants (PME Industrielle)",
            "famille_entite": fams[0],
            "secteur": "Industrie, Production, BTP & Logistique",
            "statut_juridique": "Société à Mission (qualité statutaire loi PACTE)",
            "taille_structure": tailles[1],
            "region": "Auvergne-Rhône-Alpes",
            "localite_cp": "38000 — Grenoble",
            "contexte_intervention": "Financement bancaire / Prêt à impact (bonification taux ESG)",
            "montant_operation_ke": 600.0,
            "besoin_global_ke": 1800.0,
            "cofinancement_valide": True,
            "preuves_validees": True,
            "source_donnees": "Rapport de Comité de Mission, DUERP & bilan matières",
            "etp_totaux": 85.0,
            "part_emplois_cibles_pct": 18.0,
            "volume_public_annuel": 420,
            "kpi_metier_pct": 74.0,
            "palier_social_idx": 3,
            "part_achats_locaux_pct": 62.0,
            "part_activite_zone_prio_pct": 35.0,
            "palier_territorial_idx": 3,
            "part_energie_sobre_enr_pct": 58.0,
            "taux_valorisation_matiere_pct": 78.0,
            "palier_env_idx": 3,
            "part_femmes_instances_pct": 42.0,
            "ratio_equite_salariale": 4.8,
            "palier_gouv_idx": 3,
            "nb_indicateurs_suivis": 9,
            "palier_mesure_idx": 3,
            "cible_score_direction": 80.0,
            "garanties_commentaires": {
                "gar_dnsh_taxonomie": "Fiches FDS fournisseurs vérifiées ; absence de rejet aqueux critique.",
            },
            "referentiels_commentaires": {
                "ref_csrd_vsme": "Trame volontaire PME (VSME) retenue pour le dialogue bancaire.",
            },
            "actions_liste": [
                {
                    "intitule": "Déploiement de la trame complète VSME & audit tiers Comité de Mission",
                    "categorie": ACTIONS_IMPACT_TYPES[0],
                    "capex_ke": 0.0,
                    "opex_ke_an": 4.0,
                    "gain_social": 3.0,
                    "gain_terr": 2.0,
                    "gain_env": 2.0,
                    "gain_gouv": 6.0,
                    "gain_mesure": 12.0,
                    "echeance": "9 mois",
                }
            ],
        },
        {
            "id": "esg-collectivite-na",
            "nom_cible": "Communauté de Communes Val de Garonne (EPCI)",
            "famille_entite": fams[1],
            "secteur": "Services publics locaux, Aménagement & Équipements",
            "statut_juridique": "EPCI (Communauté de communes, Agglomération, Métropole)",
            "taille_structure": tailles[1],
            "region": "Nouvelle-Aquitaine",
            "localite_cp": "47200 — Marmande",
            "contexte_intervention": "Instruction Prêt Vert / Intracting / Fonds Vert / Banque des Territoires",
            "montant_operation_ke": 1200.0,
            "besoin_global_ke": 3500.0,
            "cofinancement_valide": True,
            "preuves_validees": True,
            "source_donnees": "Rapport annuel développement durable, annexe Budget Vert & SPASER",
            "etp_totaux": 210.0,
            "part_emplois_cibles_pct": 22.0,
            "volume_public_annuel": 18500,
            "kpi_metier_pct": 68.0,
            "palier_social_idx": 3,
            "part_achats_locaux_pct": 58.0,
            "part_activite_zone_prio_pct": 70.0,
            "palier_territorial_idx": 3,
            "part_energie_sobre_enr_pct": 52.0,
            "taux_valorisation_matiere_pct": 66.0,
            "palier_env_idx": 3,
            "part_femmes_instances_pct": 48.0,
            "ratio_equite_salariale": 3.9,
            "palier_gouv_idx": 3,
            "nb_indicateurs_suivis": 11,
            "palier_mesure_idx": 3,
            "cible_score_direction": 78.0,
            "actions_liste": [
                {
                    "intitule": "Généralisation des clauses sociales & environnementales (SPASER) sur les marchés",
                    "categorie": ACTIONS_IMPACT_TYPES[2],
                    "capex_ke": 0.0,
                    "opex_ke_an": 0.0,
                    "gain_social": 6.0,
                    "gain_terr": 9.0,
                    "gain_env": 5.0,
                    "gain_gouv": 4.0,
                    "gain_mesure": 6.0,
                    "echeance": "6 mois",
                }
            ],
        },
        {
            "id": "esg-ess-hdf",
            "nom_cible": "SCIC ESUS Passerelle Compétences & Insertion",
            "famille_entite": fams[2],
            "secteur": "Inclusion dans l'emploi (SIAE, EA, ESAT, STPA)",
            "statut_juridique": "SAS / Structure agréée ESUS",
            "taille_structure": tailles[0],
            "region": "Hauts-de-France",
            "localite_cp": "62300 — Lens (QPV)",
            "contexte_intervention": "Quasi-fonds propres (Titres participatifs, Titres associatifs, OC, Prêt subordonné)",
            "montant_operation_ke": 300.0,
            "besoin_global_ke": 750.0,
            "cofinancement_valide": True,
            "preuves_validees": True,
            "source_donnees": "Agrément ESUS, bilans ASP sorties dynamiques & comptes certifiés",
            "etp_totaux": 19.0,
            "part_emplois_cibles_pct": 68.0,
            "volume_public_annuel": 140,
            "kpi_metier_pct": 64.0,
            "palier_social_idx": 4,
            "part_achats_locaux_pct": 70.0,
            "part_activite_zone_prio_pct": 85.0,
            "palier_territorial_idx": 4,
            "part_energie_sobre_enr_pct": 55.0,
            "taux_valorisation_matiere_pct": 84.0,
            "palier_env_idx": 3,
            "part_femmes_instances_pct": 55.0,
            "ratio_equite_salariale": 3.4,
            "palier_gouv_idx": 3,
            "nb_indicateurs_suivis": 7,
            "palier_mesure_idx": 2,
            "cible_score_direction": 82.0,
            "actions_liste": [
                {
                    "intitule": "Suivi longitudinal des bénéficiaires à 12 mois & comité d'impact (0 € CAPEX)",
                    "categorie": ACTIONS_IMPACT_TYPES[0],
                    "capex_ke": 0.0,
                    "opex_ke_an": 0.0,
                    "gain_social": 4.0,
                    "gain_terr": 3.0,
                    "gain_env": 0.0,
                    "gain_gouv": 8.0,
                    "gain_mesure": 16.0,
                    "echeance": "6 mois",
                }
            ],
        },
    ]
    return [sanitize_dossier_esg(x, i + 1) for i, x in enumerate(raw_list)]


def load_esg_from_supabase(client: Any) -> Optional[List[Dict[str, Any]]]:
    if client is None:
        return None
    try:
        resp = client.table("archetype_esg").select("*").execute()
        rows = getattr(resp, "data", None)
        if not rows:
            return None
        dossiers: List[Dict[str, Any]] = []
        for idx, r in enumerate(rows):
            p = r.get("payload")
            if isinstance(p, dict) and p.get("nom_cible"):
                p["id"] = str(r.get("id", p.get("id", f"esg-{idx+1}")))
                dossiers.append(sanitize_dossier_esg(p, idx + 1))
        return dossiers if dossiers else None
    except Exception:
        return None


def save_esg_to_supabase(client: Any, dossier: Dict[str, Any], b: Dict[str, Any]) -> bool:
    if client is None:
        return False
    row = {
        "nom_cible": dossier["nom_cible"],
        "filiere": f"{dossier['famille_entite']} | {dossier['secteur']}",
        "statut_juridique": dossier["statut_juridique"],
        "score_pondere": b["score_final"],
        "statut_evaluation": b["statut"],
        "payload": dossier,
        "avis_retenu": b["avis_retenu"],
        "updated_at": datetime.utcnow().isoformat(),
    }
    try:
        client.table("archetype_esg").upsert(row, on_conflict="nom_cible").execute()
        return True
    except Exception:
        return False


# =============================================================================
# MOTEUR D'ÉVALUATION OBJECTIVÉ + BENCHMARK DES PAIRS FRANÇAIS
# =============================================================================
def evaluer_dossier_esg(d: Dict[str, Any]) -> Dict[str, Any]:
    fam_meta = FAMILLES_ENTITES[d["famille_entite"]]
    sec_meta = fam_meta["secteurs"][d["secteur"]]
    taille_meta = GABARITS_TAILLE[d["taille_structure"]]
    poids = sec_meta["poids"]
    etalon_vals = sec_meta["etalon_scores"]
    mediane_vals = sec_meta["mediane_scores"]
    b_data = sec_meta["bench_data"]

    # Score médian pondéré des structures comparables du secteur
    score_median_pairs = round(
        poids["social"] * mediane_vals[0]
        + poids["territorial"] * mediane_vals[1]
        + poids["env"] * mediane_vals[2]
        + poids["gouv"] * mediane_vals[3]
        + poids["mesure"] * mediane_vals[4],
        1,
    )

    # Pilier 1 : Social & Humain
    p_soc_palier = palier_score_from_idx("social_qual", d["palier_social_idx"])
    ratio_kpi = min(1.20, max(0.25, s_float(d["kpi_metier_pct"]) / max(1.0, float(sec_meta["kpi_cible"]))))
    score_soc_quant = min(96.0, ratio_kpi * 62.0 + min(28.0, s_float(d["part_emplois_cibles_pct"]) * 0.45))
    soc_t0 = round(min(95.0, max(20.0, 0.50 * p_soc_palier + 0.50 * score_soc_quant)), 1)

    # Pilier 2 : Ancrage Territorial
    p_ter_palier = palier_score_from_idx("territorial_qual", d["palier_territorial_idx"])
    score_ter_quant = min(96.0, 20.0 + 0.45 * s_float(d["part_achats_locaux_pct"]) + 0.40 * s_float(d["part_activite_zone_prio_pct"]))
    terr_t0 = round(min(95.0, max(20.0, 0.50 * p_ter_palier + 0.50 * score_ter_quant)), 1)

    # Pilier 3 : Environnement & Climat
    if bool(d.get("importer_score_externe_env", False)):
        env_t0 = round(min(96.0, max(20.0, s_float(d["score_env_externe"]))), 1)
    else:
        p_env_palier = palier_score_from_idx("env_qual", d["palier_env_idx"])
        score_env_quant = min(96.0, 18.0 + 0.42 * s_float(d["part_energie_sobre_enr_pct"]) + 0.45 * s_float(d["taux_valorisation_matiere_pct"]))
        env_t0 = round(min(95.0, max(20.0, 0.50 * p_env_palier + 0.50 * score_env_quant)), 1)

    # Pilier 4 : Gouvernance & Éthique
    p_gou_palier = palier_score_from_idx("gouv_qual", d["palier_gouv_idx"])
    parite = s_float(d["part_femmes_instances_pct"])
    pts_parite = 45.0 if 40.0 <= parite <= 60.0 else max(15.0, 45.0 - abs(parite - 50.0) * 0.8)
    ecart_sal = s_float(d["ratio_equite_salariale"], 5.0)
    pts_equite = 48.0 if ecart_sal <= 5.0 else (36.0 if ecart_sal <= 8.0 else (22.0 if ecart_sal <= 15.0 else 10.0))
    score_gou_quant = min(95.0, pts_parite + pts_equite)
    gouv_t0 = round(min(95.0, max(20.0, 0.55 * p_gou_palier + 0.45 * score_gou_quant)), 1)

    # Pilier 5 : Mesure & Traçabilité
    p_mes_palier = palier_score_from_idx("mesure_qual", d["palier_mesure_idx"])
    nb_ind = s_int(d["nb_indicateurs_suivis"], 5)
    cible_ind = int(taille_meta["nb_kpi_attendu"])
    score_mes_quant = min(92.0, 25.0 + min(55.0, (nb_ind / float(cible_ind)) * 50.0) + (12.0 if d["preuves_validees"] else 0.0))
    mes_t0 = round(min(95.0, max(20.0, 0.55 * p_mes_palier + 0.45 * score_mes_quant + float(taille_meta["bonus_proportionnalite"]) * 0.5)), 1)

    actions = d.get("actions_liste", [])
    capex_tot = round(sum(max(0.0, s_float(a.get("capex_ke"))) for a in actions), 1)
    opex_tot = round(sum(s_float(a.get("opex_ke_an")) for a in actions), 1)

    soc_proj = round(min(96.0, soc_t0 + min(22.0, sum(max(0.0, s_float(a.get("gain_social"))) for a in actions) * 0.85)), 1)
    terr_proj = round(min(96.0, terr_t0 + min(22.0, sum(max(0.0, s_float(a.get("gain_terr"))) for a in actions) * 0.85)), 1)
    env_proj = round(min(96.0, env_t0 + min(22.0, sum(max(0.0, s_float(a.get("gain_env"))) for a in actions) * 0.85)), 1)
    gouv_proj = round(min(96.0, gouv_t0 + min(22.0, sum(max(0.0, s_float(a.get("gain_gouv"))) for a in actions) * 0.85)), 1)
    mes_proj = round(min(96.0, mes_t0 + min(28.0, sum(max(0.0, s_float(a.get("gain_mesure"))) for a in actions) * 0.85)), 1)

    score_t0_brut = round(
        poids["social"] * soc_t0
        + poids["territorial"] * terr_t0
        + poids["env"] * env_t0
        + poids["gouv"] * gouv_t0
        + poids["mesure"] * mes_t0,
        1,
    )
    score_proj_brut = round(
        poids["social"] * soc_proj
        + poids["territorial"] * terr_proj
        + poids["env"] * env_proj
        + poids["gouv"] * gouv_proj
        + poids["mesure"] * mes_proj,
        1,
    )

    red_flags: List[str] = []
    vigilances: List[str] = []
    nb_ko = 0
    rows_garanties: List[Dict[str, str]] = []
    comm_gar_map = d.get("garanties_commentaires", {})

    for k_g, meta_g in CONTROLES_GARANTIES.items():
        st_g = str(d.get(k_g, "Conforme"))
        obs_g = str(comm_gar_map.get(k_g, "")).strip() or "Aucune observation particulière."
        if st_g == "Non conforme":
            nb_ko += 1
            red_flags.append(f"Non-conformité bloquante : {meta_g['label']} ({obs_g})")
        elif st_g == "Partiel / À formaliser":
            vigilances.append(f"Garantie à formaliser : {meta_g['label']} ({obs_g})")
        rows_garanties.append({
            "Garantie fondamentale": meta_g["label"],
            "Statut": st_g,
            "Commentaire auditeur": obs_g,
            "Risque en cas d'écart": meta_g["risque_ko"] if st_g != "Conforme" else "Maîtrisé",
        })

    if "CDC" in d["contexte_intervention"] or "Quasi-fonds propres" in d["contexte_intervention"]:
        if s_float(d["montant_operation_ke"]) < 200.0:
            vigilances.append(f"Ticket étudié ({d['montant_operation_ke']:.0f} k€) inférieur au seuil indicatif CDC (> 200 k€).")
        if not bool(d.get("cofinancement_valide", True)):
            vigilances.append("Co-financement / pari-passu à confirmer pour sécuriser l'effet de levier.")

    if mes_proj < float(taille_meta["cible_formalisme"]):
        tai_court = d["taille_structure"].split(" (")[0]
        vigilances.append(
            f"Système de reporting ({mes_proj:.0f}/100) inférieur au repère attendu pour le gabarit '{tai_court}' ({taille_meta['cible_formalisme']:.0f}/100)."
        )

    cible_dir = s_float(d.get("cible_score_direction"), 75.0)
    if cible_dir - score_proj_brut > 12.0:
        vigilances.append(
            f"Écart d'ambition (risque d'impact-washing) : cible affichée ({cible_dir:.0f}/100) supérieure aux actions planifiées ({score_proj_brut:.1f}/100)."
        )

    suivi_actif = bool(d.get("suivi_actif", False))
    suivi_comparatif: List[Dict[str, Any]] = []
    if suivi_actif:
        for idx_s, s_row in enumerate(d.get("suivi_3ans", []), start=1):
            if not bool(s_row.get("actif", False)):
                continue
            frac = min(1.0, idx_s / 2.0)
            sc_att = round(score_t0_brut + (score_proj_brut - score_t0_brut) * frac, 1)
            sc_con = round(s_float(s_row.get("score_constate"), sc_att), 1)
            ec_s = round(sc_con - sc_att, 1)
            suivi_comparatif.append({
                "Exercice": str(s_row.get("Exercice", f"N+{idx_s-1}")),
                "Score attendu (/100)": sc_att,
                "Score constaté (/100)": sc_con,
                "Écart (pt)": f"{ec_s:+.1f}",
                "Volume annuel constaté": s_int(s_row.get("volume_impact"), d["volume_public_annuel"]),
            })
            if ec_s < -6.0:
                vigilances.append(f"Décrochage au suivi {s_row['Exercice']} ({ec_s:+.1f} pt sous la trajectoire).")

    preuves_ok = bool(d.get("preuves_validees", False))
    ret_rf = round(len(red_flags) * 10.0, 1)
    ret_vig = round(min(10.0, len(vigilances) * 2.0), 1)
    ret_prv = 0.0 if preuves_ok else 4.0
    total_ret = round(ret_rf + ret_vig + ret_prv, 1)

    plafond_actif = nb_ko > 0
    score_avant_plafond = round(max(0.0, min(100.0, score_proj_brut - total_ret)), 1)
    score_final = min(59.0, score_avant_plafond) if plafond_actif else score_avant_plafond
    ecart_seuil = round(score_final - SEUIL_POSITIF, 1)
    ecart_mediane_pairs = round(score_final - score_median_pairs, 1)

    # Traduction multi-référentiels
    bcorp_eq = round(score_final * 1.38, 0)
    if bcorp_eq >= 110:
        bcorp_lecture = "Impact avancé / mature (largement > seuil 80/200)"
    elif bcorp_eq >= 80:
        bcorp_lecture = "Éligible au standard B-Corp (>= 80/200)"
    elif bcorp_eq >= 55:
        bcorp_lecture = "Supérieur à la moyenne mondiale (50,9) mais < seuil 80"
    else:
        bcorp_lecture = "Niveau initial (< moyenne mondiale 50,9/200)"

    taxo_statut = (
        "Aligné (Contribution durable & DNSH respecté)"
        if (d["gar_dnsh_taxonomie"] == "Conforme" and env_proj >= 65.0 and nb_ko == 0)
        else ("En transition (DNSH ou preuves environnementales à consolider)" if nb_ko == 0 else "Non aligné (écart bloquant)")
    )
    if taille_meta["code"] == "grande":
        csrd_vsme_niv = "Prêt CSRD (ESRS) & auditabilité élevée" if (mes_proj >= 78.0 and preuves_ok) else "Mise à niveau CSRD requise"
    else:
        csrd_vsme_niv = "Conforme norme volontaire VSME (proportionnée TPE/PME/ESS)" if mes_proj >= 55.0 else "Socle VSME initial à structurer"

    iso26000_niv = (
        "Maturité engagée / exemplaire (7 piliers couverts)"
        if score_final >= 75.0
        else ("Maturité confirmée & équilibrée" if score_final >= 62.0 else "Maturité partielle / émergente")
    )

    comm_ref_map = d.get("referentiels_commentaires", {})
    niveaux_auto = {
        "ref_taxonomie": (taxo_statut, f"Pilier Environnement à {env_proj:.0f}/100 | Garantie DNSH : {d['gar_dnsh_taxonomie']}."),
        "ref_csrd_vsme": (csrd_vsme_niv, f"Adapté au gabarit '{taille_meta['code']}' | Score Mesure : {mes_proj:.0f}/100 ({d['nb_indicateurs_suivis']} KPI suivis vs {cible_ind} attendus)."),
        "ref_iso26000": (iso26000_niv, f"Social ({soc_proj:.0f}), Territorial ({terr_proj:.0f}), Environnement ({env_proj:.0f}), Gouvernance ({gouv_proj:.0f})."),
        "ref_bcorp": (f"{bcorp_eq:.0f} / 200 ({bcorp_lecture})", f"Moyenne pairs secteur : ~{b_data['bcorp_moyen']:.0f}/200 | Seuil certification : 80/200."),
        "ref_odd": (f"{len(d['odd_retenus'])} ODD ciblé(s)", " ; ".join(d["odd_retenus"]) + f" — KPI métier à {d['kpi_metier_pct']:.0f} % (médiane pairs : {b_data['kpi_metier_median']:.0f} %)."),
    }

    matrice_referentiels: List[Dict[str, str]] = []
    for k_r, lbl_r in REFERENTIELS_META:
        niv_r, lec_r = niveaux_auto[k_r]
        obs_r = str(comm_ref_map.get(k_r, "")).strip() or "RAS"
        matrice_referentiels.append({
            "Référentiel évalué": lbl_r,
            "Niveau / Score calculé": niv_r,
            "Justification automatique": lec_r,
            "Commentaire auditeur": obs_r,
        })

    # Tableau de positionnement face aux structures comparables (Data Benchmark)
    comparatif_indicateurs = [
        {
            "Indicateur opérationnel": sec_meta["kpi_label"],
            "Structure auditée": f"{d['kpi_metier_pct']:.0f} %",
            "Médiane structures comparables": f"{b_data['kpi_metier_median']:.0f} %",
            "Repère Top 10 %": f"{sec_meta['kpi_cible']:.0f} %+",
            "Positionnement": "Au-dessus des pairs" if d["kpi_metier_pct"] >= b_data["kpi_metier_median"] else "Sous la médiane des pairs",
        },
        {
            "Indicateur opérationnel": "Part d'emplois inclusifs / alternants / handicap / cibles (%)",
            "Structure auditée": f"{d['part_emplois_cibles_pct']:.0f} %",
            "Médiane structures comparables": f"{b_data['emplois_cibles_median']:.0f} %",
            "Repère Top 10 %": f"{min(80.0, b_data['emplois_cibles_median'] * 1.6):.0f} %+",
            "Positionnement": "Au-dessus des pairs" if d["part_emplois_cibles_pct"] >= b_data["emplois_cibles_median"] else "Sous la médiane des pairs",
        },
        {
            "Indicateur opérationnel": "Part d'achats locaux / circuits courts / France / ESS (%)",
            "Structure auditée": f"{d['part_achats_locaux_pct']:.0f} %",
            "Médiane structures comparables": f"{b_data['achats_locaux_median']:.0f} %",
            "Repère Top 10 %": "70 %+",
            "Positionnement": "Au-dessus des pairs" if d["part_achats_locaux_pct"] >= b_data["achats_locaux_median"] else "Sous la médiane des pairs",
        },
        {
            "Indicateur opérationnel": "Valorisation matière, tri, réemploi & circularité (%)",
            "Structure auditée": "Import externe" if d["importer_score_externe_env"] else f"{d['taux_valorisation_matiere_pct']:.0f} %",
            "Médiane structures comparables": f"{b_data['valo_matiere_median']:.0f} %",
            "Repère Top 10 %": "80 %+ (Loi AGEC >= 70%)",
            "Positionnement": (
                "Score env. externe importé"
                if d["importer_score_externe_env"]
                else ("Au-dessus des pairs" if d["taux_valorisation_matiere_pct"] >= b_data["valo_matiere_median"] else "Sous la médiane des pairs")
            ),
        },
        {
            "Indicateur opérationnel": "Mixité — Part des femmes dans les instances dirigeantes (%)",
            "Structure auditée": f"{d['part_femmes_instances_pct']:.0f} %",
            "Médiane structures comparables": f"{b_data['femmes_instances_median']:.0f} %",
            "Repère Top 10 %": "40 à 60 % (équilibre)",
            "Positionnement": "Zone d'équilibre paritaire" if 40.0 <= d["part_femmes_instances_pct"] <= 60.0 else "Écart à l'équilibre 40-60 %",
        },
        {
            "Indicateur opérationnel": "Ratio d'équité salariale (rémunération max / min)",
            "Structure auditée": f"1 : {d['ratio_equite_salariale']:.1f}",
            "Médiane structures comparables": f"1 : {b_data['ratio_salarial_median']:.1f}",
            "Repère Top 10 %": "<= 1 : 5,0",
            "Positionnement": "Plus équitable que les pairs" if d["ratio_equite_salariale"] <= b_data["ratio_salarial_median"] else "Écart supérieur aux pairs",
        },
    ]

    axes_5 = [
        {
            "Pilier": f"1. Social & Humain ({int(poids['social']*100)} %)",
            "Base factuelle": f"KPI métier {d['kpi_metier_pct']:.0f}% (pairs {b_data['kpi_metier_median']:.0f}%), emplois cibles {d['part_emplois_cibles_pct']:.0f}%, Palier N{d['palier_social_idx']+1}",
            "T0 (/100)": soc_t0,
            "Projeté (/100)": soc_proj,
            "Médiane pairs (/100)": mediane_vals[0],
            "Étalon 90+ (/100)": etalon_vals[0],
            "Écart vs Pairs": f"{soc_proj - mediane_vals[0]:+.1f} pt",
        },
        {
            "Pilier": f"2. Ancrage Territorial ({int(poids['territorial']*100)} %)",
            "Base factuelle": f"Achats locaux {d['part_achats_locaux_pct']:.0f}% (pairs {b_data['achats_locaux_median']:.0f}%), zones prio. {d['part_activite_zone_prio_pct']:.0f}%, Palier N{d['palier_territorial_idx']+1}",
            "T0 (/100)": terr_t0,
            "Projeté (/100)": terr_proj,
            "Médiane pairs (/100)": mediane_vals[1],
            "Étalon 90+ (/100)": etalon_vals[1],
            "Écart vs Pairs": f"{terr_proj - mediane_vals[1]:+.1f} pt",
        },
        {
            "Pilier": f"3. Environnement & Climat ({int(poids['env']*100)} %)",
            "Base factuelle": (
                f"Score externe importé ({d['score_env_externe']:.1f}/100)"
                if d["importer_score_externe_env"]
                else f"Sobriété/EnR {d['part_energie_sobre_enr_pct']:.0f}%, valo. matière {d['taux_valorisation_matiere_pct']:.0f}% (pairs {b_data['valo_matiere_median']:.0f}%), Palier N{d['palier_env_idx']+1}"
            ),
            "T0 (/100)": env_t0,
            "Projeté (/100)": env_proj,
            "Médiane pairs (/100)": mediane_vals[2],
            "Étalon 90+ (/100)": etalon_vals[2],
            "Écart vs Pairs": f"{env_proj - mediane_vals[2]:+.1f} pt",
        },
        {
            "Pilier": f"4. Gouvernance & Éthique ({int(poids['gouv']*100)} %)",
            "Base factuelle": f"Femmes instances {d['part_femmes_instances_pct']:.0f}% (pairs {b_data['femmes_instances_median']:.0f}%), équité 1:{d['ratio_equite_salariale']:.1f}, Palier N{d['palier_gouv_idx']+1}",
            "T0 (/100)": gouv_t0,
            "Projeté (/100)": gouv_proj,
            "Médiane pairs (/100)": mediane_vals[3],
            "Étalon 90+ (/100)": etalon_vals[3],
            "Écart vs Pairs": f"{gouv_proj - mediane_vals[3]:+.1f} pt",
        },
        {
            "Pilier": f"5. Mesure & Traçabilité ({int(poids['mesure']*100)} %)",
            "Base factuelle": f"{d['nb_indicateurs_suivis']} KPI suivis ({cible_ind} attendus pour gabarit {taille_meta['code']}), Palier N{d['palier_mesure_idx']+1}",
            "T0 (/100)": mes_t0,
            "Projeté (/100)": mes_proj,
            "Médiane pairs (/100)": mediane_vals[4],
            "Étalon 90+ (/100)": etalon_vals[4],
            "Écart vs Pairs": f"{mes_proj - mediane_vals[4]:+.1f} pt",
        },
    ]

    conditions_liste = [
        {
            "libelle": f"Note globale extra-financière >= {SEUIL_POSITIF:.0f}/100 (équivalent B-Corp >= 80/200)",
            "validee": score_final >= SEUIL_POSITIF and bcorp_eq >= 80.0,
            "detail": f"{score_final:.1f}/100 (médiane pairs : {score_median_pairs:.1f}/100) | Éq. B-Corp : {bcorp_eq:.0f}/200",
        },
        {
            "libelle": "Respect des 4 garanties fondamentales (0 statut 'Non conforme' & 0 Red Flag)",
            "validee": nb_ko == 0 and len(red_flags) == 0,
            "detail": "Garanties respectées" if (nb_ko == 0 and len(red_flags) == 0) else f"{nb_ko} non-conformité(s) bloquante(s)",
        },
        {
            "libelle": "Performance supérieure ou égale à la médiane sectorielle sur le cœur de métier",
            "validee": soc_proj >= mediane_vals[0] and env_proj >= 55.0,
            "detail": f"Social : {soc_proj:.0f}/100 (pairs {mediane_vals[0]:.0f}) • Territorial : {terr_proj:.0f}/100 • Env. : {env_proj:.0f}/100",
        },
        {
            "libelle": f"Dispositif de suivi adapté au gabarit (>= {taille_meta['cible_formalisme']:.0f}/100) & preuves vérifiées",
            "validee": mes_proj >= float(taille_meta["cible_formalisme"]) and preuves_ok,
            "detail": f"Mesure : {mes_proj:.0f}/100 | Source : {d['source_donnees']} ({'Vérifiée' if preuves_ok else 'À auditer'})",
        },
    ]

    if all(c["validee"] for c in conditions_liste) and len(vigilances) <= 1:
        statut = "Positif (Performance solide & vérifiée)"
    elif score_final >= SEUIL_POSITIF and nb_ko == 0 and len(red_flags) == 0:
        statut = "Positif sous condition (engagements de suivi)"
    elif score_final >= 48.0:
        statut = "Vigilance / Plan d'amélioration requis"
    else:
        statut = "Défavorable / Non conforme"

    horizon = max(2, s_int(d["horizon_ans"], 5))
    rows_traj = []
    for y in range(0, horizon + 1):
        per = "T0" if y == 0 else f"T+{y}"
        frac = 0.0 if y == 0 else min(1.0, y / max(2.0, float(horizon) * 0.6))
        sc_y = round(score_t0_brut + (score_proj_brut - score_t0_brut) * frac - total_ret * (1.0 - 0.3 * frac), 1)
        sc_y = max(0.0, min(59.0 if plafond_actif else 98.0, sc_y))
        cible_y = round(score_t0_brut + (cible_dir - score_t0_brut) * (y / float(horizon)), 1)
        vol_y = round(float(d["volume_public_annuel"]) * (1.0 + 0.06 * y * (1.0 if len(actions) > 0 else 0.25)), 0)
        rows_traj.append({
            "Période": per,
            "Score ESG avec plan (/100)": sc_y,
            "Médiane structures comparables (/100)": score_median_pairs,
            "Seuil de validation 65 (/100)": SEUIL_POSITIF,
            "Étalon Top 10% (/100)": 90.0,
            "Volume annuel impacté (usagers/clients/bénéficiaires)": vol_y,
        })
    df_traj = pd.DataFrame(rows_traj)

    poids_resume = (
        f"{int(poids['social']*100)}% Social, {int(poids['territorial']*100)}% Territorial, "
        f"{int(poids['env']*100)}% Environnement, {int(poids['gouv']*100)}% Gouvernance, {int(poids['mesure']*100)}% Mesure"
    )
    explication_note = (
        f"Socle pondéré ({poids_resume}) : départ T0 {score_t0_brut:.1f}/100 -> projeté avec plan {score_proj_brut:.1f}/100 "
        f"- abattements ({total_ret:.1f} pt : Red Flags -{ret_rf:.1f}, Vigilances -{ret_vig:.1f}, Preuves -{ret_prv:.1f})"
        + (" -> PLAFONNÉ À 59/100 pour non-conformité sur une garantie fondamentale." if plafond_actif else f" = {score_final:.1f}/100.")
    )

    fam_court = d["famille_entite"].split(" (")[0]
    tai_court_s = d["taille_structure"].split(" (")[0]
    synthese_retenir = (
        f"• PÉRIMÈTRE & GABARIT : « {d['nom_cible']} » ({fam_court} • {d['statut_juridique']} • {tai_court_s}) située en {d['region']} ({d['localite_cp']}). Contexte : {d['contexte_intervention']} ({d['montant_operation_ke']:.0f} k€ / {d['besoin_global_ke']:.0f} k€).\n"
        f"• POSITIONNEMENT FACE AUX PAIRS : Note calibrée de {score_final:.1f}/100, soit {ecart_mediane_pairs:+.1f} pt par rapport à la médiane des structures comparables ({score_median_pairs:.1f}/100 — {sec_meta['mediane_nom']}).\n"
        f"• LECTURE MULTI-RÉFÉRENTIELS : Équivalent B-Corp {bcorp_eq:.0f}/200 ({bcorp_lecture}) | Taxonomie UE : {taxo_statut} | Reporting : {csrd_vsme_niv} | ISO 26000 : {iso26000_niv}.\n"
        f"• EMPLOI, PORTÉE & PLAN : Effectif interne de {d['etp_totaux']:.0f} ETP rayonnant auprès de {d['volume_public_annuel']} personnes/usagers/clients par an. Plan de {len(actions)} action(s) ({capex_tot:.0f} k€ CAPEX, {opex_tot:+.1f} k€/an OPEX) -> Avis « {statut} »."
    )

    obs_gar_lignes = []
    for r in rows_garanties:
        g_lbl = r["Garantie fondamentale"]
        g_sta = r["Statut"]
        g_com = r["Commentaire auditeur"]
        if g_com != "Aucune observation particulière." or g_sta != "Conforme":
            obs_gar_lignes.append(f"  • {g_lbl} [{g_sta}] : {g_com}")
    bloc_obs_gar = "\n".join(obs_gar_lignes) if obs_gar_lignes else "  • Garanties fondamentales conformes sans réserve particulière."

    obs_ref_lignes = []
    for r in matrice_referentiels:
        r_lbl = r["Référentiel évalué"]
        r_niv = r["Niveau / Score calculé"]
        r_com = r["Commentaire auditeur"]
        obs_ref_lignes.append(f"  • {r_lbl} -> {r_niv} | Note auditeur : {r_com}")
    bloc_obs_ref = "\n".join(obs_ref_lignes)

    diag_defaut = (
        f"- Identité & Calibrage : {d['nom_cible']} ({d['statut_juridique']}), {d['secteur']}, {d['region']} ({d['localite_cp']}), gabarit {d['taille_structure']}.\n"
        f"- Benchmark sectoriel ({b_data['source_stat']}) : score de {score_final:.1f}/100 contre {score_median_pairs:.1f}/100 pour la médiane des pairs ({ecart_mediane_pairs:+.1f} pt).\n"
        f"- Synthèse des 5 référentiels & observations :\n{bloc_obs_ref}\n"
        f"- Contrôle des 4 garanties fondamentales :\n{bloc_obs_gar}"
    )

    plan_defaut = (
        f"- [Engagements & Gouvernance] Suivre annuellement l'indicateur '{sec_meta['kpi_label']}' (médiane pairs : {b_data['kpi_metier_median']:.0f} %, cible Top 10 % : {sec_meta['kpi_cible']:.0f} %).\n"
        f"- [Reporting proportionné] Consolider les {d['nb_indicateurs_suivis']} indicateurs clés selon un format adapté à la taille ({csrd_vsme_niv}).\n"
        f"- [Déploiement opérationnel] Exécuter les {len(actions)} action(s) retenues (CAPEX {capex_tot:.0f} k€, OPEX {opex_tot:+.1f} k€/an) faisant progresser le socle de {score_t0_brut:.1f} à {score_proj_brut:.1f}/100."
    )

    diag_ret = str(d.get("diagnostic_editable") or "").strip() or diag_defaut
    plan_ret = str(d.get("plan_editable") or "").strip() or plan_defaut
    rf_txt = " ; ".join(red_flags) if red_flags else "Aucun Red Flag bloquant."
    vig_txt = " ; ".join(vigilances) if vigilances else "Aucune vigilance majeure."

    avis_defaut = (
        f"{NOM_SOLUTION} — NOTE D'ÉVALUATION EXTRA-FINANCIÈRE & BENCHMARK SECTORIEL\n"
        f"Entité : {d['nom_cible']} — {d['statut_juridique']} | {d['region']} ({d['localite_cp']})\n"
        f"Orientation d'avis : « {statut} » — Note ESG : {score_final:.1f}/100 ({ecart_seuil:+.1f} pt vs seuil 65 ; {ecart_mediane_pairs:+.1f} pt vs médiane pairs) | Éq. B-Corp : {bcorp_eq:.0f}/200.\n"
        f"Règle de calcul : {explication_note}\n\n"
        f"1. Positionnement sectoriel, référentiels & constats d'audit :\n{diag_ret}\n\n"
        f"2. Points bloquants (Red Flags) : {rf_txt}\n"
        f"3. Points de vigilance : {vig_txt}\n\n"
        f"4. Plan d'actions & recommandations de suivi :\n{plan_ret}\n\n"
        f"{MENTION_IDENTITE}"
    )
    avis_ret = str(d.get("avis_editable") or "").strip() or avis_defaut

    return {
        "sec_meta": sec_meta,
        "taille_meta": taille_meta,
        "b_data": b_data,
        "poids_resume": poids_resume,
        "score_median_pairs": score_median_pairs,
        "ecart_mediane_pairs": ecart_mediane_pairs,
        "score_t0_brut": score_t0_brut,
        "score_proj_brut": score_proj_brut,
        "ret_rf": ret_rf,
        "ret_vig": ret_vig,
        "ret_prv": ret_prv,
        "plafond_actif": plafond_actif,
        "score_final": score_final,
        "ecart_seuil": ecart_seuil,
        "bcorp_eq": bcorp_eq,
        "bcorp_lecture": bcorp_lecture,
        "taxo_statut": taxo_statut,
        "csrd_vsme_niv": csrd_vsme_niv,
        "iso26000_niv": iso26000_niv,
        "statut": statut,
        "capex_tot": capex_tot,
        "opex_tot": opex_tot,
        "explication_note": explication_note,
        "synthese_retenir": synthese_retenir,
        "axes_5": axes_5,
        "comparatif_indicateurs": comparatif_indicateurs,
        "matrice_referentiels": matrice_referentiels,
        "rows_garanties": rows_garanties,
        "conditions_liste": conditions_liste,
        "red_flags": red_flags,
        "vigilances": vigilances,
        "suivi_actif": suivi_actif,
        "suivi_comparatif": suivi_comparatif,
        "df_traj": df_traj,
        "diag_defaut": diag_defaut,
        "plan_defaut": plan_defaut,
        "avis_defaut": avis_defaut,
        "avis_retenu": avis_ret,
    }


def build_excel_esg(d: Dict[str, Any], b: Dict[str, Any]) -> bytes:
    buf = io.BytesIO()
    df_synth = pd.DataFrame([{
        "Entité auditée": d["nom_cible"],
        "Famille d'entité": d["famille_entite"],
        "Secteur / Filière": d["secteur"],
        "Statut juridique": d["statut_juridique"],
        "Gabarit / Taille": d["taille_structure"],
        "Région": d["region"],
        "Localité / CP": d["localite_cp"],
        "Contexte d'intervention": d["contexte_intervention"],
        "Effectif interne (ETP)": d["etp_totaux"],
        "Portée externe annuelle (personnes/an)": d["volume_public_annuel"],
        "Note ESG finale (/100)": b["score_final"],
        "Médiane structures comparables (/100)": b["score_median_pairs"],
        "Écart vs Médiane pairs (pt)": b["ecart_mediane_pairs"],
        "Équivalent B-Corp (/200)": b["bcorp_eq"],
        "Taxonomie UE / DNSH": b["taxo_statut"],
        "Reporting CSRD / VSME": b["csrd_vsme_niv"],
        "Avis Comité": b["statut"],
    }])
    df_act = pd.DataFrame(d["actions_liste"]) if d["actions_liste"] else pd.DataFrame([{"Action": "Aucune action saisie"}])
    df_lex = pd.DataFrame([{"Notion": t, "Définition": dfn, "À retenir": ret} for t, dfn, ret in LEXIQUE_ESG])

    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df_synth.to_excel(writer, sheet_name="Synthese_Generale", index=False)
        pd.DataFrame(b["axes_5"]).to_excel(writer, sheet_name="5_Piliers_vs_Pairs", index=False)
        pd.DataFrame(b["comparatif_indicateurs"]).to_excel(writer, sheet_name="Benchmark_Structures_Pairs", index=False)
        pd.DataFrame(b["matrice_referentiels"]).to_excel(writer, sheet_name="5_Referentiels_Commentes", index=False)
        pd.DataFrame(b["rows_garanties"]).to_excel(writer, sheet_name="4_Garanties_Commentees", index=False)
        df_act.to_excel(writer, sheet_name="Plan_Actions", index=False)
        b["df_traj"].to_excel(writer, sheet_name="Trajectoire_Pluriannuelle", index=False)
        df_lex.to_excel(writer, sheet_name="Methodologie_Lexique", index=False)
    buf.seek(0)
    return buf.getvalue()


def build_tbi_esg_html(d: Dict[str, Any], b: Dict[str, Any]) -> str:
    nom = html.escape(d["nom_cible"])
    secteur_h = html.escape(d["secteur"])
    statut_j = html.escape(d["statut_juridique"])
    reg_h = html.escape(f"{d['region']} ({d['localite_cp']})")

    lignes_gar = []
    for g in b["rows_garanties"]:
        g_nom = html.escape(g["Garantie fondamentale"])
        g_st = html.escape(g["Statut"])
        g_com = html.escape(g["Commentaire auditeur"])
        lignes_gar.append(f"<tr><td><strong>{g_nom}</strong></td><td><strong>{g_st}</strong></td><td>{g_com}</td></tr>")
    rows_gar_html = "".join(lignes_gar)

    lignes_ref = []
    for r in b["matrice_referentiels"]:
        ref_nom = html.escape(r["Référentiel évalué"])
        ref_niv = html.escape(r["Niveau / Score calculé"])
        ref_lec = html.escape(r["Justification automatique"])
        ref_obs = html.escape(r["Commentaire auditeur"])
        lignes_ref.append(
            f"<tr><td><strong>{ref_nom}</strong></td><td><strong>{ref_niv}</strong></td><td>{ref_lec}</td><td>{ref_obs}</td></tr>"
        )
    rows_ref = "".join(lignes_ref)

    lignes_axes = []
    for ax in b["axes_5"]:
        p_nom = html.escape(ax["Pilier"])
        p_ind = html.escape(ax["Base factuelle"])
        p_ecp = html.escape(ax["Écart vs Pairs"])
        v_t0 = ax["T0 (/100)"]
        v_pr = ax["Projeté (/100)"]
        v_md = ax["Médiane pairs (/100)"]
        v_et = ax["Étalon 90+ (/100)"]
        lignes_axes.append(
            "<tr>"
            f"<td><strong>{p_nom}</strong><br><span class='muted'>{p_ind}</span></td>"
            f"<td>{v_t0:.1f}</td>"
            f"<td><strong>{v_pr:.1f}</strong></td>"
            f"<td>{v_md:.0f} ({p_ecp})</td>"
            f"<td>{v_et:.0f}</td>"
            "</tr>"
        )
    rows_axes = "".join(lignes_axes)

    lignes_bench = []
    for cb in b["comparatif_indicateurs"]:
        i_op = html.escape(cb["Indicateur opérationnel"])
        i_st = html.escape(cb["Structure auditée"])
        i_md = html.escape(cb["Médiane structures comparables"])
        i_tp = html.escape(cb["Repère Top 10 %"])
        i_po = html.escape(cb["Positionnement"])
        lignes_bench.append(
            f"<tr><td>{i_op}</td><td><strong>{i_st}</strong></td><td>{i_md}</td><td>{i_tp}</td><td>{i_po}</td></tr>"
        )
    rows_bench = "".join(lignes_bench)

    synthese_html = html.escape(b["synthese_retenir"]).replace("\n", "<br>")
    avis_html = "<br><br>".join(html.escape(p).replace("\n", "<br>") for p in b["avis_retenu"].split("\n\n"))
    surtitre_hdr = html.escape(NOM_SOLUTION.upper())
    statut_hdr = html.escape(b["statut"])
    mention_ftr = html.escape(MENTION_IDENTITE)
    src_stat_h = html.escape(b["b_data"]["source_stat"])
    date_jour = date.today().isoformat()

    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><title>Rapport ESG — {nom}</title>
<style>
  @page {{ size: A4; margin: 12mm; }}
  body {{ font-family: 'Segoe UI', Arial, sans-serif; color: #0f172a; margin: 0; padding: 18px; font-size: 11px; line-height: 1.4; }}
  .hdr {{ display: flex; justify-content: space-between; align-items: center; background: #1e3a8a; border-left: 6px solid #38bdf8; color: #fff; padding: 14px 18px; border-radius: 8px; margin-bottom: 12px; }}
  .box {{ border: 1px solid #cbd5e1; border-radius: 8px; padding: 10px 12px; background: #f8fafc; margin-bottom: 10px; }}
  .muted {{ color: #64748b; font-size: 9.5px; }}
  h2 {{ margin: 0 0 6px 0; font-size: 12px; color: #1e3a8a; text-transform: uppercase; border-bottom: 1px solid #e2e8f0; padding-bottom: 4px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 10px; background: #fff; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 5px; text-align: left; vertical-align: top; }}
  th {{ background: #e2e8f0; }}
</style></head><body>
  <div class="hdr">
    <div>
      <div style="font-size:10px;color:#93c5fd;font-weight:700;text-transform:uppercase;">SÉRIE ARCHÉTYPE • {surtitre_hdr} — RAPPORT D'AUDIT &amp; BENCHMARK SECTORIEL</div>
      <div style="font-size:18px;font-weight:800;margin:3px 0;">{nom}</div>
      <div style="color:#dbeafe;">{statut_j} • {secteur_h} • {reg_h}</div>
    </div>
    <div style="text-align:right;">
      <div style="font-size:22px;font-weight:800;">{b['score_final']:.1f} / 100</div>
      <div>Médiane pairs : {b['score_median_pairs']:.1f} ({b['ecart_mediane_pairs']:+.1f} pt) • Éq. B-Corp : {b['bcorp_eq']:.0f}/200</div>
      <div style="font-weight:700;">Avis : {statut_hdr}</div>
    </div>
  </div>
  <div class="box" style="background:#eff6ff;border-color:#93c5fd;">
    <h2>À retenir — Synthèse exécutive</h2>
    <div>{synthese_html}</div>
  </div>
  <div class="box" style="background:#fff;">
    <h2>Évaluation sur les 5 piliers (T0 vs Projeté vs Médiane des pairs vs Top 10 %)</h2>
    <table><thead><tr><th>Pilier &amp; Base factuelle</th><th>T0</th><th>Projeté</th><th>Médiane pairs</th><th>Top 10%</th></tr></thead><tbody>{rows_axes}</tbody></table>
  </div>
  <div class="box" style="background:#fff;">
    <h2>Positionnement opérationnel face aux structures comparables ({src_stat_h})</h2>
    <table><thead><tr><th>Indicateur</th><th>Structure</th><th>Médiane pairs</th><th>Top 10 %</th><th>Lecture</th></tr></thead><tbody>{rows_bench}</tbody></table>
  </div>
  <div class="box" style="background:#fff;">
    <h2>Lecture croisée sur les 5 référentiels &amp; commentaires d'audit</h2>
    <table><thead><tr><th>Référentiel</th><th>Niveau / Score</th><th>Analyse</th><th>Commentaire auditeur</th></tr></thead><tbody>{rows_ref}</tbody></table>
  </div>
  <div class="box" style="background:#fff;">
    <h2>Contrôle des 4 garanties fondamentales</h2>
    <table><thead><tr><th>Garantie</th><th>Statut</th><th>Constat / Commentaire de l'auditeur</th></tr></thead><tbody>{rows_gar_html}</tbody></table>
  </div>
  <div class="box" style="background:#fff;"><h2>Note d'avis complet</h2><div>{avis_html}</div></div>
  <div style="font-size:9.5px;color:#64748b;margin-top:10px;">{mention_ftr} — Généré le {date_jour}</div>
</body></html>"""


# =============================================================================
# INITIALISATION & BARRE LATÉRALE ENRICHIE
# =============================================================================
inject_archetype_styles()

if "dossiers_esg" not in st.session_state:
    sb_init = init_supabase_client()
    loaded = load_esg_from_supabase(sb_init)
    st.session_state.dossiers_esg = loaded if loaded else default_dossiers_esg()

if "active_esg_id" not in st.session_state:
    st.session_state.active_esg_id = st.session_state.dossiers_esg[0]["id"]

sb_client = init_supabase_client()
nom_sb = html.escape(NOM_SOLUTION)
sig_sb = html.escape(SIGNATURE_SOLUTION)
st.sidebar.markdown(
    "<div style='background:#1e3a8a;color:#fff;padding:12px 14px;border-radius:8px;border-left:4px solid #38bdf8;margin-bottom:10px;'>"
    "<div style='font-size:10px;color:#93c5fd;font-weight:700;letter-spacing:0.06em;'>SÉRIE ARCHÉTYPE</div>"
    f"<div style='font-size:18px;font-weight:800;'>{nom_sb}</div>"
    f"<div style='font-size:11.5px;color:#dbeafe;margin-top:3px;'>{sig_sb}</div>"
    "</div>",
    unsafe_allow_html=True,
)
if sb_client is not None:
    st.sidebar.success("Connecté à Supabase Cloud")
else:
    st.sidebar.info("Mode Démo Local actif")

dossiers_all = st.session_state.dossiers_esg
labels_map = {x["id"]: x["nom_cible"] for x in dossiers_all}
cur_idx = next((i for i, x in enumerate(dossiers_all) if x["id"] == st.session_state.active_esg_id), 0)
sel_id = st.sidebar.selectbox("Dossier actif", options=[x["id"] for x in dossiers_all], format_func=lambda x: labels_map.get(x, x), index=cur_idx)
st.session_state.active_esg_id = sel_id

vue_active = st.sidebar.radio(
    "Navigation",
    options=[
        "Audit d'Impact & Benchmark Pairs",
        "Vue Portefeuille (Comparatif multi-dossiers)",
        "Barèmes, Données Sectorielles & Lexique",
    ],
)

with st.sidebar.expander("Créer un nouveau dossier (France entière)"):
    with st.form("form_new_esg"):
        new_nom = st.text_input("Nom de l'entreprise / collectivité / asso", placeholder="Ex. SAS Menuiserie Durable")
        new_fam = st.selectbox("Type d'organisation", options=list(FAMILLES_ENTITES.keys()))
        new_tai = st.selectbox("Gabarit / Taille", options=list(GABARITS_TAILLE.keys()), index=1)
        new_reg = st.selectbox("Région", options=REGIONS_FRANCE, index=0)
        new_loc = st.text_input("Code postal & Ville", value="69000 — Lyon")
        if st.form_submit_button("Créer le dossier") and new_nom.strip():
            nid = f"esg-{len(dossiers_all)+1}-{int(datetime.utcnow().timestamp())}"
            st.session_state.dossiers_esg.append(sanitize_dossier_esg({
                "id": nid,
                "nom_cible": new_nom.strip(),
                "famille_entite": new_fam,
                "taille_structure": new_tai,
                "region": new_reg,
                "localite_cp": new_loc.strip() or "France",
            }, len(dossiers_all) + 1))
            st.session_state.active_esg_id = nid
            st.rerun()

with st.sidebar.expander("Guide express des seuils & scores"):
    st.markdown(
        "**1. Seuil ESG (/100) :**\n"
        "- `< 48` : Défavorable\n"
        "- `48 à 64,9` : Vigilance *(plafond à `59` si garantie Non conforme)*\n"
        "- **`>= 65` : Avis Positif**\n"
        "- `90+` : Top 10 % (Étalon)\n\n"
        "**2. Équivalent B-Corp (/200) :**\n"
        "- `~50,9` : Moyenne entreprise classique\n"
        "- **`80` : Seuil officiel B-Corp**\n"
        "- `110+` : Impact avancé / mature\n\n"
        "**3. Barème des paliers :** `20` • `40` • `60` • `80` • `95` pts."
    )

st.sidebar.markdown("---")
st.sidebar.caption(MENTION_IDENTITE)


# =============================================================================
# VUE 3 : BARÈMES, DONNÉES SECTORIELLES COMPARABLES & LEXIQUE COMPLET
# =============================================================================
if vue_active == "Barèmes, Données Sectorielles & Lexique":
    render_archetype_banner(
        "Barèmes objectivés, Données Sectorielles & Lexique",
        "Grilles d'interprétation (Seuils ESG & B-Corp), base statistique des médianes sectorielles françaises et dictionnaire méthodologique.",
    )

    col_g1, col_g2 = st.columns(2)
    with col_g1:
        st.subheader("1. Échelle de décision du Score ESG (/ 100)")
        st.dataframe(pd.DataFrame(TABLE_SEUILS_ESG), use_container_width=True)
    with col_g2:
        st.subheader("2. Échelle internationale Équivalent B-Corp (/ 200)")
        st.dataframe(pd.DataFrame(TABLE_ECHELLE_BCORP), use_container_width=True)

    st.markdown("---")
    st.subheader("3. Base de données de référence — Médianes des structures comparables en France")
    st.caption("Ces repères issus des statistiques publiques françaises (INSEE, DARES, DREES, ADEME, ESS France, OECP, France Compétences) servent à situer objectivement chaque structure auditée face à ses pairs :")
    rows_bench_ref = []
    for fam_k, fam_v in FAMILLES_ENTITES.items():
        for sec_k, sec_v in fam_v["secteurs"].items():
            bd = sec_v["bench_data"]
            ms = sec_v["mediane_scores"]
            pw = sec_v["poids"]
            sc_med = round(pw["social"]*ms[0] + pw["territorial"]*ms[1] + pw["env"]*ms[2] + pw["gouv"]*ms[3] + pw["mesure"]*ms[4], 1)
            rows_bench_ref.append({
                "Famille": fam_k.split(" (")[0],
                "Secteur / Filière": sec_k,
                "Score ESG Médian (/100)": sc_med,
                "Éq. B-Corp Moyen (/200)": bd["bcorp_moyen"],
                "KPI Métier Médian (%)": bd["kpi_metier_median"],
                "Achats locaux Médians (%)": bd["achats_locaux_median"],
                "Valo. Déchets Médiane (%)": bd["valo_matiere_median"],
                "Femmes Instances (%)": bd["femmes_instances_median"],
                "Ratio Salarial Médian": f"1:{bd['ratio_salarial_median']:.1f}",
                "Sources statistiques": bd["source_stat"],
            })
    st.dataframe(pd.DataFrame(rows_bench_ref), use_container_width=True)

    st.markdown("---")
    st.subheader("4. Détail des 5 paliers objectifs par pilier (20 à 95 points)")
    noms_piliers_bar = {
        "social_qual": "Pilier 1 — Social & Humain",
        "territorial_qual": "Pilier 2 — Ancrage Territorial",
        "env_qual": "Pilier 3 — Environnement & Climat",
        "gouv_qual": "Pilier 4 — Gouvernance & Éthique",
        "mesure_qual": "Pilier 5 — Mesure & Traçabilité",
    }
    rows_b = []
    for k_p, titre_p in noms_piliers_bar.items():
        for desc_p, pts_p in PALIERS_OBJECTIVES[k_p]:
            rows_b.append({"Pilier": titre_p, "Description objective du palier": desc_p, "Score attribué (/100)": pts_p})
    st.dataframe(pd.DataFrame(rows_b), use_container_width=True)

    st.markdown("---")
    st.subheader("5. Lexique méthodologique & réglementaire complet")
    for terme, dfn, ret in LEXIQUE_ESG:
        st.markdown(f"**{terme}**  \n{dfn}  \n*{ret}*")
        st.markdown("---")


# =============================================================================
# VUE 2 : VUE PORTEFEUILLE (COMPARATIF MULTI-DOSSIERS)
# =============================================================================
elif vue_active == "Vue Portefeuille (Comparatif multi-dossiers)":
    render_archetype_banner(
        f"{NOM_SOLUTION} — Vue Portefeuille & Comparatif multi-dossiers",
        "Comparez côte à côte toutes les organisations auditées, avec leur écart par rapport à la médiane de leur secteur.",
    )
    st.info(
        "**À quoi sert cette vue ?** Elle consolide tous vos dossiers actifs pour les hiérarchiser d'un coup d'œil : "
        "vous visualisez à la fois la note absolue (/100), l'écart par rapport à la **médiane française du secteur** et l'équivalent B-Corp (/200)."
    )

    rows_pf = []
    for i, item in enumerate(st.session_state.dossiers_esg):
        ds = sanitize_dossier_esg(item, i + 1)
        ev = evaluer_dossier_esg(ds)
        rows_pf.append({
            "Entité": ds["nom_cible"],
            "Type": ds["famille_entite"].split(" (")[0],
            "Secteur": ds["secteur"],
            "Région": ds["region"],
            "Note ESG (/100)": ev["score_final"],
            "Médiane Pairs (/100)": ev["score_median_pairs"],
            "Écart vs Pairs": f"{ev['ecart_mediane_pairs']:+.1f} pt",
            "Éq. B-Corp (/200)": ev["bcorp_eq"],
            "Avis": ev["statut"],
        })
    df_pf = pd.DataFrame(rows_pf)
    st.dataframe(df_pf, use_container_width=True)

    if not df_pf.empty:
        st.subheader("Comparaison visuelle : Note du dossier vs Médiane sectorielle (/100)")
        st.bar_chart(df_pf.set_index("Entité")[["Note ESG (/100)", "Médiane Pairs (/100)"]])


# =============================================================================
# VUE 1 : AUDIT D'IMPACT, BENCHMARK DES PAIRS & PLAN D'ACTIONS
# =============================================================================
else:
    idx_d = next((i for i, x in enumerate(st.session_state.dossiers_esg) if x["id"] == st.session_state.active_esg_id), 0)
    d = sanitize_dossier_esg(st.session_state.dossiers_esg[idx_d], idx_d + 1)
    st.session_state.dossiers_esg[idx_d] = d
    b_top = evaluer_dossier_esg(d)

    etat_prv = "Preuves vérifiées" if d["preuves_validees"] else "Déclaratif à auditer"
    fam_b = d["famille_entite"].split(" (")[0]
    tai_b = d["taille_structure"].split(" (")[0]
    sous_titre_d = f"{fam_b} • {tai_b} • {d['region']} ({d['localite_cp']}) • {etat_prv}"
    render_archetype_banner(
        titre=d["nom_cible"],
        sous_titre=sous_titre_d,
        score=b_top["score_final"],
        mediane_sect=b_top["score_median_pairs"],
        bcorp_eq=b_top["bcorp_eq"],
        statut=b_top["statut"],
    )

    t1, t2, t3, t4 = st.tabs([
        "1. Cadrage & 5 Piliers (avec Repères Pairs)",
        "2. Garanties & 5 Référentiels (Commentés)",
        "3. Plan d'Actions d'Amélioration",
        "4. Synthèse, Benchmark Sectoriel & Livrables",
    ])

    # -------------------------------------------------------------------------
    # ONGLET 1 : CADRAGE + REPÈRES STATISTIQUES DES PAIRS SUR CHAQUE INDICATEUR
    # -------------------------------------------------------------------------
    with t1:
        with st.expander(" Aide interactive — Comment fonctionne l'évaluation de cet onglet ? (Cliquez pour dérouler)", expanded=False):
            st.markdown(
                "- **1. Adaptation automatique au profil et à la taille :** le choix de la famille (*Entreprise*, *Collectivité*, *ESS*), du secteur et de la taille ajuste les pondérations et l'exigence de reporting (principe de proportionnalité).\n"
                "- **2. Repères de comparaison intégrés :** sur chaque indicateur chiffré, la **médiane observée en France sur les structures comparables** est rappelée entre parenthèses pour situer immédiatement votre saisie.\n"
                "- **3. Deux modes au choix :** utilisez le **Mode 1** si vous connaissez les chiffres de l'organisation (combinés à un palier objectif de 1 à 5), ou basculez sur le **Mode 2 (Questionnaire 10 questions)** lors d'un premier diagnostic oral sans document RSE."
            )

        st.subheader("Étape A — Profil de l'organisation, Taille & Implantation (France entière)")

        fam_keys = list(FAMILLES_ENTITES.keys())
        r1c1, r1c2, r1c3 = st.columns([1.2, 1.2, 1.2])
        new_fam = r1c1.selectbox("1. Famille d'organisation", fam_keys, index=fam_keys.index(d["famille_entite"]), key=f"t1_fam_{d['id']}")
        if new_fam != d["famille_entite"]:
            d["famille_entite"] = new_fam
            fam_m_new = FAMILLES_ENTITES[new_fam]
            sec0 = list(fam_m_new["secteurs"].keys())[0]
            d["secteur"] = sec0
            d["statut_juridique"] = fam_m_new["statuts"][0]
            d["contexte_intervention"] = fam_m_new["contextes_fin"][0]
            d["odd_retenus"] = list(fam_m_new["secteurs"][sec0]["odd_defaut"])
            st.rerun()

        fam_meta = FAMILLES_ENTITES[d["famille_entite"]]
        sec_keys = list(fam_meta["secteurs"].keys())
        new_sec = r1c2.selectbox("2. Secteur / Filière métier", sec_keys, index=sec_keys.index(d["secteur"]), key=f"t1_sec_{d['id']}")
        if new_sec != d["secteur"]:
            d["secteur"] = new_sec
            d["odd_retenus"] = list(fam_meta["secteurs"][new_sec]["odd_defaut"])
            st.rerun()

        d["statut_juridique"] = r1c3.selectbox(
            "3. Statut juridique",
            fam_meta["statuts"],
            index=fam_meta["statuts"].index(d["statut_juridique"]) if d["statut_juridique"] in fam_meta["statuts"] else 0,
            key=f"t1_st_{d['id']}",
        )

        tai_keys = list(GABARITS_TAILLE.keys())
        r2c1, r2c2, r2c3 = st.columns([1.3, 1.0, 1.0])
        d["taille_structure"] = r2c1.selectbox("4. Gabarit / Taille de la structure", tai_keys, index=tai_keys.index(d["taille_structure"]), key=f"t1_tai_{d['id']}")
        d["region"] = r2c2.selectbox("5. Région (Métropole & Outre-mer)", REGIONS_FRANCE, index=REGIONS_FRANCE.index(d["region"]), key=f"t1_reg_{d['id']}")
        d["localite_cp"] = r2c3.text_input("6. Code postal & Commune / Territoire", value=str(d["localite_cp"]), key=f"t1_loc_{d['id']}")

        r3c1, r3c2, r3c3, r3c4 = st.columns([1.5, 0.7, 0.7, 0.9])
        d["contexte_intervention"] = r3c1.selectbox(
            "7. Finalité de l'audit / Outil de financement",
            fam_meta["contextes_fin"],
            index=fam_meta["contextes_fin"].index(d["contexte_intervention"]) if d["contexte_intervention"] in fam_meta["contextes_fin"] else 0,
            key=f"t1_ctx_{d['id']}",
        )
        d["montant_operation_ke"] = r3c2.number_input("Montant étudié / Ticket (k€)", min_value=0.0, value=float(d["montant_operation_ke"]), step=50.0, key=f"t1_mt_{d['id']}")
        d["besoin_global_ke"] = r3c3.number_input("Budget global projet (k€)", min_value=0.0, value=float(d["besoin_global_ke"]), step=50.0, key=f"t1_bg_{d['id']}")
        d["cofinancement_valide"] = r3c4.checkbox("Co-financement / Pari-passu", value=bool(d["cofinancement_valide"]), key=f"t1_cf_{d['id']}")
        d["preuves_validees"] = r3c4.checkbox("Pièces justificatives vérifiées", value=bool(d["preuves_validees"]), key=f"t1_pv_{d['id']}")

        sec_meta = fam_meta["secteurs"][d["secteur"]]
        b_data = sec_meta["bench_data"]
        expl_tai = GABARITS_TAILLE[d["taille_structure"]]["explication"]
        pw_s = int(sec_meta["poids"]["social"] * 100)
        pw_t = int(sec_meta["poids"]["territorial"] * 100)
        pw_e = int(sec_meta["poids"]["env"] * 100)
        pw_g = int(sec_meta["poids"]["gouv"] * 100)
        pw_m = int(sec_meta["poids"]["mesure"] * 100)
        st.info(
            f"**Calibrage taille :** {expl_tai}  \n"
            f"**Pondération sectorielle :** Social {pw_s} % • Territorial {pw_t} % • Environnement {pw_e} % • Gouvernance {pw_g} % • Mesure {pw_m} %.  \n"
            f"**Référentiel de comparaison activé :** *{sec_meta['mediane_nom']}* ({b_data['source_stat']})."
        )

        st.markdown("---")
        st.subheader("Étape B — Évaluation des 5 piliers à l'état initial (T0)")

        d["mode_evaluation"] = st.radio(
            "Choisissez votre mode de saisie :",
            MODES_EVALUATION_T1,
            index=MODES_EVALUATION_T1.index(d["mode_evaluation"]),
            horizontal=True,
            key=f"t1_mode_{d['id']}",
        )

        # MODE 2 : QUESTIONNAIRE D'ENTRETIEN GUIDÉ
        if d["mode_evaluation"] == MODES_EVALUATION_T1[1]:
            st.markdown("#### Questionnaire d'entretien structuré (2 questions factuelles par pilier)")
            qc1, qc2 = st.columns(2)
            with qc1:
                st.markdown("**Pilier 1 — Social & Humain**")
                d["etp_totaux"] = st.number_input("Effectif salarié interne (ETP)", min_value=0.0, value=float(d["etp_totaux"]), step=1.0, key=f"q_etp_{d['id']}")
                d["volume_public_annuel"] = st.number_input("Portée externe : nb annuel de clients / usagers / bénéficiaires", min_value=1, value=int(d["volume_public_annuel"]), step=20, key=f"q_vol_{d['id']}")
                qs_a = st.selectbox("Q1. Conditions de travail, formation & inclusion :", [x[0] for x in PALIERS_OBJECTIVES["social_qual"]], index=int(d["palier_social_idx"]), key=f"q_s1_{d['id']}")
                qs_b = st.selectbox(
                    "Q2. Résultats concrets sur le cœur de métier social / qualité de service :",
                    ["Faibles ou non suivis (~40 %)", "Conformes à la médiane des pairs (~60 %)", "Solides et supérieurs aux pairs (~75 %)", "Très élevés — Top 10 % (~88 %)"],
                    index=2,
                    key=f"q_s2_{d['id']}",
                )

                st.markdown("**Pilier 2 — Ancrage Territorial**")
                qt_a = st.selectbox("Q3. Implantation locale & accessibilité de l'offre :", [x[0] for x in PALIERS_OBJECTIVES["territorial_qual"]], index=int(d["palier_territorial_idx"]), key=f"q_t1_{d['id']}")
                qt_b = st.selectbox(
                    f"Q4. Part des fournisseurs locaux / France / ESS (médiane pairs : {b_data['achats_locaux_median']:.0f} %) :",
                    ["Moins de 20 %", "Entre 20 % et 45 %", "Entre 45 % et 70 %", "Plus de 70 %"],
                    index=2,
                    key=f"q_t2_{d['id']}",
                )

                st.markdown("**Pilier 3 — Environnement & Climat**")
                qe_a = st.selectbox("Q5. Maîtrise de l'énergie et plan de sobriété :", [x[0] for x in PALIERS_OBJECTIVES["env_qual"]], index=int(d["palier_env_idx"]), key=f"q_e1_{d['id']}")
                qe_b = st.selectbox(
                    f"Q6. Tri, recyclage, réemploi & sobriété foncière (médiane pairs : {b_data['valo_matiere_median']:.0f} %) :",
                    ["Collecte mixte sans tri dédié (~30 %)", "Tri de base réglementaire (~55 %)", "Filières recyclage/réemploi actives & bâti optimisé (~75 %)", "Modèle circulaire exemplaire (~90 %)"],
                    index=2,
                    key=f"q_e2_{d['id']}",
                )

            with qc2:
                st.markdown("**Pilier 4 — Gouvernance & Éthique**")
                qg_a = st.selectbox("Q7. Fonctionnement de la gouvernance & transparence :", [x[0] for x in PALIERS_OBJECTIVES["gouv_qual"]], index=int(d["palier_gouv_idx"]), key=f"q_g1_{d['id']}")
                qg_b = st.selectbox(
                    f"Q8. Mixité dirigeante & écart salarial (médiane pairs : {b_data['femmes_instances_median']:.0f} % femmes, ratio 1:{b_data['ratio_salarial_median']:.1f}) :",
                    ["Aucune mixité et écarts élevés (> 1:12)", "Mixité partielle (~30 %) et écart modéré (~1:7)", "Parité équilibrée (40-60 %) et écart maîtrisé (<= 1:5)"],
                    index=2,
                    key=f"q_g2_{d['id']}",
                )

                st.markdown("**Pilier 5 — Mesure & Traçabilité**")
                qm_a = st.selectbox("Q9. Formalisation actuelle du suivi d'indicateurs :", [x[0] for x in PALIERS_OBJECTIVES["mesure_qual"]], index=int(d["palier_mesure_idx"]), key=f"q_m1_{d['id']}")
                qm_b = st.selectbox(
                    "Q10. Nombre d'indicateurs suivis au moins une fois par an :",
                    ["Aucun indicateur (0)", "1 à 3 indicateurs simples", "4 à 8 indicateurs structurés", "Plus de 8 indicateurs consolidés"],
                    index=2,
                    key=f"q_m2_{d['id']}",
                )

            if st.button("Valider ce questionnaire et calculer les 5 piliers", key=f"btn_apply_q_{d['id']}"):
                d["palier_social_idx"] = [x[0] for x in PALIERS_OBJECTIVES["social_qual"]].index(qs_a)
                d["kpi_metier_pct"] = 40.0 if "40" in qs_b else (60.0 if "60" in qs_b else (75.0 if "75" in qs_b else 88.0))
                d["part_emplois_cibles_pct"] = 15.0 + d["palier_social_idx"] * 12.0

                d["palier_territorial_idx"] = [x[0] for x in PALIERS_OBJECTIVES["territorial_qual"]].index(qt_a)
                d["part_achats_locaux_pct"] = 15.0 if "Moins" in qt_b else (35.0 if "20 %" in qt_b else (58.0 if "45 %" in qt_b else 80.0))
                d["part_activite_zone_prio_pct"] = 20.0 + d["palier_territorial_idx"] * 18.0

                d["importer_score_externe_env"] = False
                d["palier_env_idx"] = [x[0] for x in PALIERS_OBJECTIVES["env_qual"]].index(qe_a)
                d["taux_valorisation_matiere_pct"] = 30.0 if "30" in qe_b else (55.0 if "55" in qe_b else (75.0 if "75" in qe_b else 90.0))
                d["part_energie_sobre_enr_pct"] = 25.0 + d["palier_env_idx"] * 16.0

                d["palier_gouv_idx"] = [x[0] for x in PALIERS_OBJECTIVES["gouv_qual"]].index(qg_a)
                if "Aucune" in qg_b:
                    d["part_femmes_instances_pct"], d["ratio_equite_salariale"] = 15.0, 14.0
                elif "partielle" in qg_b:
                    d["part_femmes_instances_pct"], d["ratio_equite_salariale"] = 32.0, 7.0
                else:
                    d["part_femmes_instances_pct"], d["ratio_equite_salariale"] = 50.0, 4.2

                d["palier_mesure_idx"] = [x[0] for x in PALIERS_OBJECTIVES["mesure_qual"]].index(qm_a)
                d["nb_indicateurs_suivis"] = 0 if "Aucun" in qm_b else (2 if "1 à 3" in qm_b else (6 if "4 à 8" in qm_b else 11))
                d["source_donnees"] = "Diagnostic guidé par questionnaire d'entretien (10 questions)"
                st.success("Les 5 piliers ont été calculés et situés face à la médiane sectorielle.")
                st.rerun()

        # MODE 1 : SAISIE SUR LES 5 PILIERS AVEC REPÈRES STATISTIQUES DES PAIRS
        else:
            st.markdown("#### Saisie directe des 5 piliers (les repères médians des structures comparables sont indiqués sur chaque critère)")

            st.markdown("##### Pilier 1 — Social & Humain")
            p1a, p1b, p1c, p1d = st.columns([0.8, 0.9, 1.1, 1.3])
            d["etp_totaux"] = p1a.number_input(
                "Effectif salarié interne (ETP)",
                min_value=0.0,
                value=float(d["etp_totaux"]),
                step=1.0,
                help="Nombre d'équivalents temps plein travaillant au sein de la structure.",
                key=f"p1_etp_{d['id']}",
            )
            d["volume_public_annuel"] = p1b.number_input(
                "Portée externe (personnes/clients par an)",
                min_value=1,
                value=int(d["volume_public_annuel"]),
                step=20,
                help="Rayonnement externe annuel : nombre de bénéficiaires accompagnés, d'habitants usagers ou de clients servis par an.",
                key=f"p1_vol_{d['id']}",
            )
            lbl_emp_cib = f"Emplois inclusifs / alternants / handicap (pairs : {b_data['emplois_cibles_median']:.0f}%)"
            d["part_emplois_cibles_pct"] = p1c.slider(lbl_emp_cib, 0.0, 100.0, float(d["part_emplois_cibles_pct"]), 1.0, key=f"p1_inc_{d['id']}")
            kpi_lbl_m = f"{sec_meta['kpi_label']} (pairs : {b_data['kpi_metier_median']:.0f}% | Top 10% : {sec_meta['kpi_cible']:.0f}%)"
            d["kpi_metier_pct"] = p1d.slider(kpi_lbl_m, 0.0, 100.0, float(d["kpi_metier_pct"]), 1.0, key=f"p1_kpi_{d['id']}")
            opts_soc = [x[0] for x in PALIERS_OBJECTIVES["social_qual"]]
            sel_psoc = st.selectbox("Palier objectif RH & Conditions de travail constaté :", opts_soc, index=int(d["palier_social_idx"]), key=f"p1_pal_{d['id']}")
            d["palier_social_idx"] = opts_soc.index(sel_psoc)

            st.markdown("---")
            st.markdown("##### Pilier 2 — Ancrage & Utilité Territoriale")
            p2a, p2b = st.columns(2)
            lbl_ach = f"Part des achats locaux / France / circuits courts / ESS (médiane pairs : {b_data['achats_locaux_median']:.0f}%)"
            d["part_achats_locaux_pct"] = p2a.slider(lbl_ach, 0.0, 100.0, float(d["part_achats_locaux_pct"]), 2.0, key=f"p2_ach_{d['id']}")
            d["part_activite_zone_prio_pct"] = p2b.slider("Part d'activité bénéficiant à des zones prioritaires — ruralité, QPV, revitalisation (%)", 0.0, 100.0, float(d["part_activite_zone_prio_pct"]), 2.0, key=f"p2_zpr_{d['id']}")
            opts_ter = [x[0] for x in PALIERS_OBJECTIVES["territorial_qual"]]
            sel_pter = st.selectbox("Palier objectif d'ancrage territorial constaté :", opts_ter, index=int(d["palier_territorial_idx"]), key=f"p2_pal_{d['id']}")
            d["palier_territorial_idx"] = opts_ter.index(sel_pter)

            st.markdown("---")
            st.markdown("##### Pilier 3 — Environnement, Climat & Ressources")
            if not d["importer_score_externe_env"]:
                p3a, p3b = st.columns(2)
                d["part_energie_sobre_enr_pct"] = p3a.slider("Maîtrise énergétique : part d'énergie décarbonée ou couverte par plan de sobriété (%)", 0.0, 100.0, float(d["part_energie_sobre_enr_pct"]), 2.0, key=f"p3_enr_{d['id']}")
                lbl_val = f"Valorisation matière : tri, recyclage, réemploi & sobriété foncière (médiane pairs : {b_data['valo_matiere_median']:.0f}%)"
                d["taux_valorisation_matiere_pct"] = p3b.slider(lbl_val, 0.0, 100.0, float(d["taux_valorisation_matiere_pct"]), 2.0, key=f"p3_val_{d['id']}")
                opts_env = [x[0] for x in PALIERS_OBJECTIVES["env_qual"]]
                sel_penv = st.selectbox("Palier objectif environnemental constaté :", opts_env, index=int(d["palier_env_idx"]), key=f"p3_pal_{d['id']}")
                d["palier_env_idx"] = opts_env.index(sel_penv)

            with st.expander("Option facultative : reprendre un score d'audit environnemental externe déjà validé"):
                d["importer_score_externe_env"] = st.checkbox(
                    "Remplacer le calcul ci-dessus par une note environnementale externe déjà établie",
                    value=bool(d["importer_score_externe_env"]),
                    key=f"p3_imp_{d['id']}",
                )
                if d["importer_score_externe_env"]:
                    d["score_env_externe"] = st.slider("Note environnementale externe retenue (/100)", 0.0, 100.0, float(d["score_env_externe"]), 0.5, key=f"p3_scext_{d['id']}")

            st.markdown("---")
            st.markdown("##### Pilier 4 — Gouvernance, Partage de la Valeur & Éthique")
            p4a, p4b = st.columns(2)
            lbl_fem = f"Part des femmes dans la direction / conseil / exécutif (médiane pairs : {b_data['femmes_instances_median']:.0f}%)"
            d["part_femmes_instances_pct"] = p4a.slider(lbl_fem, 0.0, 100.0, float(d["part_femmes_instances_pct"]), 2.0, key=f"p4_fem_{d['id']}")
            lbl_rat = f"Ratio d'équité salariale max/min temps plein (médiane pairs : 1:{b_data['ratio_salarial_median']:.1f})"
            d["ratio_equite_salariale"] = p4b.number_input(lbl_rat, min_value=1.0, max_value=50.0, value=float(d["ratio_equite_salariale"]), step=0.5, key=f"p4_eqs_{d['id']}")
            opts_gou = [x[0] for x in PALIERS_OBJECTIVES["gouv_qual"]]
            sel_pgou = st.selectbox("Palier objectif de gouvernance constaté :", opts_gou, index=int(d["palier_gouv_idx"]), key=f"p4_pal_{d['id']}")
            d["palier_gouv_idx"] = opts_gou.index(sel_pgou)

            st.markdown("---")
            st.markdown("##### Pilier 5 — Mesure d'Impact, Reporting & Traçabilité")
            nb_att = GABARITS_TAILLE[d["taille_structure"]]["nb_kpi_attendu"]
            p5a, p5b = st.columns([1.1, 1.9])
            d["nb_indicateurs_suivis"] = p5a.number_input(
                f"Nombre de KPI extra-financiers suivis/an (attendu taille : ~{nb_att})",
                min_value=0,
                max_value=50,
                value=int(d["nb_indicateurs_suivis"]),
                step=1,
                key=f"p5_nbi_{d['id']}",
            )
            d["source_donnees"] = p5b.text_input("Documents sources vérifiés (ex. DPEF, bilan social, rapport annuel, entretien)", value=str(d["source_donnees"]), key=f"p5_src_{d['id']}")
            opts_mes = [x[0] for x in PALIERS_OBJECTIVES["mesure_qual"]]
            sel_pmes = st.selectbox("Palier objectif de reporting constaté :", opts_mes, index=int(d["palier_mesure_idx"]), key=f"p5_pal_{d['id']}")
            d["palier_mesure_idx"] = opts_mes.index(sel_pmes)

        b_t1 = evaluer_dossier_esg(d)
        st.markdown("---")
        st.markdown("#### Positionnement initial (T0) sur les 5 piliers face à la médiane des structures comparables")
        m_cols = st.columns(5)
        for idx_m, ax_m in enumerate(b_t1["axes_5"]):
            lbl_m = ax_m["Pilier"].split(" (")[0]
            val_m = ax_m["T0 (/100)"]
            med_m = ax_m["Médiane pairs (/100)"]
            ec_m = round(val_m - med_m, 1)
            m_cols[idx_m].metric(lbl_m, f"{val_m:.1f} / 100", f"{ec_m:+.1f} pt vs pairs ({med_m:.0f})")

    # -------------------------------------------------------------------------
    # ONGLET 2 : 4 GARANTIES COMMENTÉES + 5 RÉFÉRENTIELS COMMENTÉS
    # -------------------------------------------------------------------------
    with t2:
        st.subheader("1. Les 4 garanties fondamentales (avec zone de commentaire par garantie)")
        st.info(
            "**Règle du verrou réglementaire & éthique :** tout statut **'Non conforme'** plafonne la note globale à **59/100** "
            "(sous le seuil positif de 65/100). Saisissez vos constats ou réserves sous chaque garantie."
        )
        choix_gar = ["Conforme", "Partiel / À formaliser", "Non conforme"]
        for k_g, meta_g in CONTROLES_GARANTIES.items():
            st.markdown(f"**{meta_g['label']}**")
            st.caption(meta_g["desc"])
            gc1, gc2 = st.columns([0.9, 2.3])
            cur_g = str(d.get(k_g, "Conforme"))
            d[k_g] = gc1.selectbox("Statut retenu", choix_gar, index=choix_gar.index(cur_g) if cur_g in choix_gar else 0, key=f"e2_g_{k_g}_{d['id']}")
            d["garanties_commentaires"][k_g] = gc2.text_input(
                "Commentaire / constat / pièce justificative :",
                value=str(d["garanties_commentaires"].get(k_g, "")),
                placeholder="Ex. Charte signée, accord égalité F/H vérifié, réserve à lever avant comité…",
                key=f"e2_gc_{k_g}_{d['id']}",
            )
            if d[k_g] != "Conforme":
                st.warning(f"**Risque identifié :** {meta_g['risque_ko']}")
            st.markdown("---")

        st.subheader("2. Sélection des Objectifs de Développement Durable (ODD)")
        d["odd_retenus"] = st.multiselect(
            "ODD directement contribués par l'organisation (2 à 4 recommandés) :",
            options=LISTE_ODD,
            default=[x for x in d["odd_retenus"] if x in LISTE_ODD],
            key=f"e2_odd_{d['id']}",
        )

        st.markdown("---")
        st.subheader("3. Traduction sur les 5 référentiels & commentaires analytiques")
        with st.expander(" Aide interactive — Comprendre la correspondance entre ces 5 référentiels", expanded=False):
            st.markdown(
                "- **Taxonomie UE & DNSH** : vérifie la compatibilité écologique européenne pour l'octroi de prêts/fonds verts.\n"
                "- **CSRD / Norme PME VSME** : évalue si le système d'indicateurs répond aux standards européens de reporting durable (proportionné selon la taille).\n"
                "- **ISO 26000** : apprécie l'équilibre global de la responsabilité sociétale et territoriale.\n"
                "- **Équivalent B-Corp (/200)** : situe la création de valeur globale face à la moyenne mondiale (`50,9/200`) et au seuil d'éligibilité B-Corp (`80/200`).\n"
                "- **ODD (ONU)** : relie la mission de l'entité aux cibles mondiales 2030 avec un indicateur métier chiffré."
            )

        b_ref = evaluer_dossier_esg(d)
        for idx_r, (k_r, lbl_r) in enumerate(REFERENTIELS_META):
            row_info = b_ref["matrice_referentiels"][idx_r]
            niv_calc = row_info["Niveau / Score calculé"]
            just_calc = row_info["Justification automatique"]
            titre_court = lbl_r.split(". ")[1]
            rc1, rc2 = st.columns([1.35, 1.85])
            with rc1:
                st.markdown(f"**{lbl_r}**")
                st.write(f"Positionnement : **{niv_calc}**")
                st.caption(just_calc)
            with rc2:
                d["referentiels_commentaires"][k_r] = st.text_area(
                    f"Commentaire / analyse spécifique ({titre_court})",
                    value=str(d["referentiels_commentaires"].get(k_r, "")),
                    height=78,
                    placeholder="Inscrivez ici vos précisions méthodologiques, périmètre retenu ou attentes spécifiques du financeur…",
                    key=f"e2_rc_{k_r}_{d['id']}",
                )

        st.markdown("#### Vue consolidée des 5 référentiels")
        st.dataframe(pd.DataFrame(evaluer_dossier_esg(d)["matrice_referentiels"]), use_container_width=True)

    # -------------------------------------------------------------------------
    # ONGLET 3 : PLAN D'ACTIONS D'AMÉLIORATION (DONT 0 € CAPEX)
    # -------------------------------------------------------------------------
    with t3:
        b_live = evaluer_dossier_esg(d)
        st.subheader("Effet du plan d'actions sur la trajectoire extra-financière")
        p1, p2, p3, p4 = st.columns(4)
        p1.metric("Socle initial (T0)", f"{b_live['score_t0_brut']:.1f} / 100", f"Médiane pairs : {b_live['score_median_pairs']:.1f}", delta_color="off")
        p2.metric("Socle projeté avec actions", f"{b_live['score_proj_brut']:.1f} / 100", f"{b_live['score_proj_brut'] - b_live['score_t0_brut']:+.1f} pt vs T0")
        p3.metric("CAPEX dédié au plan", f"{b_live['capex_tot']:.0f} k€", "Investissements matériels", delta_color="off")
        p4.metric("Impact OPEX annuel", f"{b_live['opex_tot']:+.1f} k€/an", "Coût (+) ou économie (-)", delta_color="off")

        st.markdown("---")
        st.subheader("Ajouter une action d'amélioration (organisationnelle à 0 € CAPEX ou investissement)")
        sel_act_type = st.selectbox("Famille d'action :", options=ACTIONS_IMPACT_TYPES, key=f"e3_cat_{d['id']}")

        def_nom, def_cap, def_opx = "", 0.0, 0.0
        dsoc, dter, denv, dgou, dmes = 0.0, 0.0, 0.0, 0.0, 0.0
        def_ech = "6 mois"

        if "gouvernance" in sel_act_type:
            def_nom = "Création d'un comité RSE/impact & déploiement de la trame annuelle VSME"
            dgou, dmes = 10.0, 16.0
        elif "Politique RH" in sel_act_type:
            def_nom = "Plan égalité F/H, prévention santé-sécurité & accueil alternants/insertion"
            dsoc, dgou, dmes = 10.0, 4.0, 5.0
        elif "Charte achats" in sel_act_type:
            def_nom = "Charte d'achats locaux/responsables & intégration de clauses sociales/ESS"
            dter, denv, dsoc = 10.0, 5.0, 3.0
        elif "Sobriété énergétique" in sel_act_type:
            def_nom = "Plan de sobriété énergétique, filières réemploi & revue DNSH"
            denv, dmes = 13.0, 4.0
        elif "offre accessible" in sel_act_type:
            def_nom = "Ouverture de services / tarifs adaptés aux publics ou territoires sous-dotés"
            def_opx = 10.0
            dsoc, dter = 10.0, 10.0
            def_ech = "12 mois"
        elif "Outillage" in sel_act_type:
            def_nom = "Outil de suivi longitudinal des indicateurs & vérification externe"
            def_cap, def_opx = 12.0, 3.0
            dsoc, dmes = 4.0, 16.0
            def_ech = "9 mois"

        with st.form(f"e3_form_{d['id']}"):
            fa_nom = st.text_input("Intitulé de l'action", value=def_nom)
            fc1, fc2, fc3 = st.columns(3)
            fa_cap = fc1.number_input("CAPEX (k€)", min_value=0.0, value=float(def_cap), step=5.0)
            fa_opx = fc2.number_input("Variation OPEX (k€/an, '-' = économie)", value=float(def_opx), step=2.0)
            fa_ech = fc3.text_input("Échéance de réalisation", value=def_ech)

            fg1, fg2, fg3, fg4, fg5 = st.columns(5)
            fa_gs = fg1.slider("Gain 1. Social (pt)", 0.0, 20.0, float(dsoc), 1.0)
            fa_gt = fg2.slider("Gain 2. Territorial (pt)", 0.0, 20.0, float(dter), 1.0)
            fa_ge = fg3.slider("Gain 3. Environnement (pt)", 0.0, 20.0, float(denv), 1.0)
            fa_gg = fg4.slider("Gain 4. Gouvernance (pt)", 0.0, 20.0, float(dgou), 1.0)
            fa_gm = fg5.slider("Gain 5. Mesure (pt)", 0.0, 25.0, float(dmes), 1.0)

            if st.form_submit_button("Ajouter au plan d'actions"):
                d["actions_liste"].append({
                    "intitule": fa_nom.strip() or sel_act_type,
                    "categorie": sel_act_type,
                    "capex_ke": fa_cap,
                    "opex_ke_an": fa_opx,
                    "gain_social": fa_gs,
                    "gain_terr": fa_gt,
                    "gain_env": fa_ge,
                    "gain_gouv": fa_gg,
                    "gain_mesure": fa_gm,
                    "echeance": fa_ech.strip() or "12 mois",
                })
                st.rerun()

        if d["actions_liste"]:
            st.markdown("#### Actions retenues")
            st.dataframe(pd.DataFrame(d["actions_liste"]), use_container_width=True)
            ba1, ba2 = st.columns([1, 3])
            if ba1.button("Retirer la dernière action", key=f"e3_del1_{d['id']}"):
                d["actions_liste"].pop()
                st.rerun()
            if ba2.button("Vider le plan d'actions", key=f"e3_delall_{d['id']}"):
                d["actions_liste"] = []
                st.rerun()

        st.markdown("---")
        ca1, ca2 = st.columns(2)
        d["horizon_ans"] = ca1.number_input("Horizon de projection (années)", 2, 10, int(d["horizon_ans"]), 1, key=f"e3_hor_{d['id']}")
        d["cible_score_direction"] = ca2.slider("Ambition de score affichée par la direction (/100 — contrôle anti impact-washing)", 40.0, 98.0, float(d["cible_score_direction"]), 1.0, key=f"e3_cib_{d['id']}")

    # -------------------------------------------------------------------------
    # ONGLET 4 : SYNTHÈSE, FENÊTRES INTERACTIVES, BENCHMARK PAIRS & LIVRABLES
    # -------------------------------------------------------------------------
    with t4:
        b = evaluer_dossier_esg(d)

        with st.expander("Suivi pluriannuel d'exécution (Réalisé N / N+1 / N+2 vs Trajectoire cible)", expanded=bool(d.get("suivi_actif", False))):
            d["suivi_actif"] = st.checkbox("Activer le suivi annuel constaté", value=bool(d.get("suivi_actif", False)), key=f"e4_sact_{d['id']}")
            if d["suivi_actif"]:
                for j in range(3):
                    rs = d["suivi_3ans"][j]
                    ex_lbl = rs["Exercice"]
                    sc1, sc2, sc3 = st.columns([1.2, 1.2, 1.2])
                    rs["actif"] = sc1.checkbox(ex_lbl, value=bool(rs["actif"]), key=f"e4_sa_{j}_{d['id']}")
                    rs["score_constate"] = sc2.number_input(f"Score ESG constaté {ex_lbl} (/100)", 0.0, 100.0, float(rs["score_constate"]), 1.0, key=f"e4_ss_{j}_{d['id']}")
                    rs["volume_impact"] = sc3.number_input(f"Portée annuelle constatée {ex_lbl}", 0, 2000000, int(rs["volume_impact"]), 50, key=f"e4_sb_{j}_{d['id']}")
                b = evaluer_dossier_esg(d)
                if b["suivi_comparatif"]:
                    st.dataframe(pd.DataFrame(b["suivi_comparatif"]), use_container_width=True)

        # 4 KPIs principaux avec infobulles interactives et delta_color maîtrisé
        k1, k2, k3, k4 = st.columns(4)
        k1.metric(
            "Note globale ESG",
            f"{b['score_final']:.1f} / 100",
            f"{b['ecart_seuil']:+.1f} pt vs seuil 65",
            help="Seuil d'avis Positif fixé à 65/100. Plafonné à 59/100 si une garantie fondamentale est Non conforme.",
        )
        k2.metric(
            "Position vs Structures comparables",
            f"{b['ecart_mediane_pairs']:+.1f} pt",
            f"Médiane pairs : {b['score_median_pairs']:.1f} / 100",
            delta_color="off",
            help=f"Comparaison directe avec la médiane française du secteur ({b['sec_meta']['mediane_nom']}).",
        )
        k3.metric(
            "Équivalent B-Corp (BIA)",
            f"{b['bcorp_eq']:.0f} / 200",
            f"Seuil B-Corp : 80 | Pairs : ~{b['b_data']['bcorp_moyen']:.0f}",
            delta_color="off",
            help="Traduction sur 200 pts : ~50,9 = entreprise classique, 80 = seuil officiel B-Corp, 110+ = modèle à impact mature.",
        )
        k4.metric(
            "Effectif interne & Portée",
            f"{d['etp_totaux']:.0f} ETP",
            f"Public touché : {d['volume_public_annuel']}/an",
            delta_color="off",
            help="Distinction entre l'emploi salarié interne (ETP) et le nombre annuel de bénéficiaires, usagers ou clients touchés.",
        )

        # Fenêtre interactive d'aide à la lecture des indicateurs et de la méthodologie
        with st.expander(" Guide interactif d'interprétation — Que signifient exactement ces scores et seuils ?", expanded=False):
            gi1, gi2 = st.columns(2)
            with gi1:
                st.markdown("**Lecture des 4 tranches du Score ESG (/100)**")
                st.dataframe(pd.DataFrame(TABLE_SEUILS_ESG), use_container_width=True)
            with gi2:
                st.markdown("**Lecture de l'Équivalent B-Corp (/200)**")
                st.dataframe(pd.DataFrame(TABLE_ECHELLE_BCORP), use_container_width=True)
            st.caption(f"**Formule appliquée à ce dossier :** {b['explication_note']}")

        st.success("**À retenir — Synthèse exécutive :**\n\n" + b["synthese_retenir"])

        if b["plafond_actif"]:
            st.error("Plafonnement actif (59/100 max) : au moins une garantie fondamentale est au statut 'Non conforme' dans l'onglet 2.")

        st.markdown("---")
        st.subheader("1. Positionnement de l'organisation face aux structures comparables françaises")
        st.caption(
            f"Référentiel médian utilisé : **{b['sec_meta']['mediane_nom']}** • Sources : *{b['b_data']['source_stat']}* • "
            f"Référentiel Top 10 % : **{b['sec_meta']['etalon_nom']}**."
        )
        st.dataframe(pd.DataFrame(b["comparatif_indicateurs"]), use_container_width=True)

        st.markdown("---")
        st.subheader("2. Profil sur les 5 piliers (État T0 -> Projeté face à la Médiane des pairs et au Top 10 %)")
        ax_l, ax_r = st.columns([1.05, 1.15])
        with ax_l:
            for ax in b["axes_5"]:
                pilier_lbl = ax["Pilier"]
                v0 = ax["T0 (/100)"]
                vp = ax["Projeté (/100)"]
                vm = ax["Médiane pairs (/100)"]
                ve = ax["Étalon 90+ (/100)"]
                ec_p = ax["Écart vs Pairs"]
                st.markdown(
                    f"**{pilier_lbl}**  \n"
                    f"T0 : `{v0:.0f}` → **Projeté : `{vp:.0f}/100`** • *Médiane pairs : `{vm:.0f}` ({ec_p})* • *Top 10% : `{ve:.0f}`*"
                )
                st.progress(int(min(100, max(0, round(vp)))))
        with ax_r:
            st.dataframe(pd.DataFrame(b["axes_5"]), use_container_width=True)

        st.markdown("---")
        df_t_idx = b["df_traj"].set_index("Période")
        g1, g2 = st.columns(2)
        with g1:
            st.subheader("Trajectoire du Score ESG face aux Pairs (/100)")
            st.line_chart(
                df_t_idx[
                    [
                        "Score ESG avec plan (/100)",
                        "Médiane structures comparables (/100)",
                        "Seuil de validation 65 (/100)",
                        "Étalon Top 10% (/100)",
                    ]
                ]
            )
        with g2:
            st.subheader("Évolution projetée de la portée externe annuelle")
            st.line_chart(df_t_idx[["Volume annuel impacté (usagers/clients/bénéficiaires)"]])

        st.markdown("---")
        st.subheader("3. Conditions cumulatives de validation, Red Flags & Vigilances")
        cc1, cc2 = st.columns(2)
        with cc1:
            for c in b["conditions_liste"]:
                ico = "✅" if c["validee"] else "❌"
                c_lib = c["libelle"]
                c_det = c["detail"]
                st.markdown(f"- {ico} **{c_lib}** — {c_det}")
        with cc2:
            if b["red_flags"]:
                for rf in b["red_flags"]:
                    st.error(f"Red Flag : {rf}")
            else:
                st.success("Aucun Red Flag bloquant identifié.")
            for vg in b["vigilances"]:
                st.warning(f"Point de vigilance : {vg}")

        st.markdown("---")
        st.subheader("4. Conclusions modifiables & Exports (incluant le Benchmark des pairs)")
        if not str(d.get("diagnostic_editable") or "").strip():
            d["diagnostic_editable"] = b["diag_defaut"]
        if st.button("Actualiser le diagnostic avec les derniers chiffres et commentaires", key=f"e4_rg_d_{d['id']}"):
            d["diagnostic_editable"] = b["diag_defaut"]
            st.rerun()
        d["diagnostic_editable"] = st.text_area("1. Diagnostic multi-référentiels, benchmark & constats", value=str(d["diagnostic_editable"]), height=160, key=f"e4_ta_d_{d['id']}")

        if not str(d.get("plan_editable") or "").strip():
            d["plan_editable"] = b["plan_defaut"]
        if st.button("Actualiser les recommandations de suivi", key=f"e4_rg_p_{d['id']}"):
            d["plan_editable"] = b["plan_defaut"]
            st.rerun()
        d["plan_editable"] = st.text_area("2. Plan d'actions & recommandations", value=str(d["plan_editable"]), height=115, key=f"e4_ta_p_{d['id']}")

        b_fin = evaluer_dossier_esg(d)
        if not str(d.get("avis_editable") or "").strip():
            d["avis_editable"] = b_fin["avis_defaut"]
        if st.button("Actualiser la note d'avis globale", key=f"e4_rg_a_{d['id']}"):
            d["avis_editable"] = b_fin["avis_defaut"]
            st.rerun()
        d["avis_editable"] = st.text_area("3. Note d'avis complète", value=str(d["avis_editable"]), height=200, key=f"e4_ta_a_{d['id']}")

        b_exp = evaluer_dossier_esg(d)
        slug = d["nom_cible"].lower().replace(" ", "_")
        ex1, ex2, ex3, ex4 = st.columns(4)
        ex1.download_button("Télécharger l'avis (.md)", data=b_exp["avis_retenu"].encode("utf-8"), file_name=f"avis_esg_{slug}.md", mime="text/markdown")
        ex2.download_button("Tableur ouvert + Benchmark (.xlsx)", data=build_excel_esg(d, b_exp), file_name=f"archetype_esg_{slug}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        ex3.download_button("Rapport imprimable A4 (.html)", data=build_tbi_esg_html(d, b_exp).encode("utf-8"), file_name=f"TBI_ESG_{slug}.html", mime="text/html")
        if ex4.button("Sauvegarder dans Supabase", key=f"e4_sb_{d['id']}"):
            if save_esg_to_supabase(sb_client, d, b_exp):
                st.success("Dossier enregistré dans Supabase (archetype_esg).")
            else:
                st.warning("Supabase non configuré ou table absente : conservé en session locale.")
