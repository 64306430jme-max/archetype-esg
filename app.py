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


st.set_page_config(page_title="Archétype ESG — Impact, Multi-Référentiels & Reporting", layout="wide")

NOM_SOLUTION = "Archétype ESG"
SURTITRE_SERIE = "SÉRIE ARCHÉTYPE • ÉVALUATION EXTRA-FINANCIÈRE, IMPACT & MULTI-RÉFÉRENTIELS"
SIGNATURE_SOLUTION = "Objectiver l'impact social, environnemental et territorial. Croiser Taxonomie, CSRD, ISO 26000, ODD et B-Corp."
MENTION_IDENTITE = (
    "Archétype ESG — Revue de performance extra-financière & pilotage d'impact "
    "(ESS, Formation, Entreprises & Opérateurs territoriaux) • Taxonomie UE, CSRD/VSME, ISO 26000, ODD & B-Corp."
)
SEUIL_POSITIF = 65.0

FILIERES_LOT7: Dict[str, Dict[str, Any]] = {
    "Inclusion dans l'emploi (SIAE, EA, ESAT, STPA)": {
        "poids": {"social": 0.35, "territorial": 0.20, "env": 0.15, "gouv": 0.15, "mesure": 0.15},
        "motif": "Pondération Inclusion & Emploi : priorité à l'insertion socio-professionnelle et aux sorties dynamiques (35 %), complétée par l'ancrage territorial (20 %) et la traçabilité des parcours (15 %).",
        "kpi_cle": "Taux de sorties dynamiques vers l'emploi durable / diplômant (%)",
        "kpi_cible": 62.0,
        "odd_defaut": ["ODD 8 — Travail décent & croissance inclusive", "ODD 10 — Réduction des inégalités", "ODD 4 — Éducation & formation de qualité"],
        "etalon_nom": "Étalon Réseau d'Insertion & Réemploi (réf. type Groupe Ares / Réseau Envie — ESUS)",
        "etalon_desc": "Plus de 65 % de sorties positives, accompagnement socio-professionnel renforcé, activités supports circulaires alignées DNSH et suivi longitudinal des bénéficiaires à 12 mois.",
        "etalon_scores": [92.0, 88.0, 86.0, 90.0, 90.0],
    },
    "Formation professionnelle & Compétences": {
        "poids": {"social": 0.35, "territorial": 0.20, "env": 0.10, "gouv": 0.15, "mesure": 0.20},
        "motif": "Pondération Formation Professionnelle : priorité à l'employabilité des apprenants (35 %) et à la robustesse du système d'indicateurs Qualiopi / insertion à 6 mois (20 %).",
        "kpi_cle": "Taux d'insertion professionnelle dans le métier visé à 6 mois (%)",
        "kpi_cible": 75.0,
        "odd_defaut": ["ODD 4 — Éducation & formation de qualité", "ODD 8 — Travail décent & croissance inclusive", "ODD 5 — Égalité entre les sexes"],
        "etalon_nom": "Étalon École de Production / CFA Inclusif (réf. type Simplon / Écoles de Production)",
        "etalon_desc": "Plus de 78 % de retour à l'emploi ou qualification sur métiers en tension, gratuité pour les publics fragiles, certification Qualiopi sans réserve et mesure d'impact certifiée.",
        "etalon_scores": [93.0, 86.0, 80.0, 88.0, 94.0],
    },
    "Tiers-lieux d'innovation sociale & Économie locale": {
        "poids": {"social": 0.25, "territorial": 0.30, "env": 0.20, "gouv": 0.15, "mesure": 0.10},
        "motif": "Pondération Tiers-Lieux : priorité à la revitalisation territoriale et au maillage local (30 %), combinés à la mixité des publics (25 %) et à la réhabilitation sobre du bâti (20 %).",
        "kpi_cle": "Part d'usagers issus de publics cibles / QPV / zones rurales (%)",
        "kpi_cible": 45.0,
        "odd_defaut": ["ODD 11 — Villes & communautés durables", "ODD 8 — Travail décent & croissance inclusive", "ODD 12 — Consommation & production responsables"],
        "etalon_nom": "Étalon SCIC Tiers-Lieu Territorial (réf. type Fabriques de Territoire / Villages Vivants)",
        "etalon_desc": "Gouvernance multi-parties prenantes (collectivités, citoyens, associations, artisans), réhabilitation de friche zéro artificialisation (ZAN) et mutualisation d'espaces/services.",
        "etalon_scores": [88.0, 94.0, 88.0, 92.0, 84.0],
    },
    "Petite enfance, Enfance protégée & Handicap": {
        "poids": {"social": 0.35, "territorial": 0.25, "env": 0.10, "gouv": 0.20, "mesure": 0.10},
        "motif": "Pondération Publics Fragiles & Médico-Social : priorité à la qualité d'accompagnement et bientraitance (35 %), à l'accessibilité territoriale/tarifaire (25 %) et à l'éthique de gouvernance (20 %).",
        "kpi_cle": "Part de places accessibles aux familles modestes / publics prioritaires (%)",
        "kpi_cible": 50.0,
        "odd_defaut": ["ODD 3 — Bonne santé & bien-être", "ODD 10 — Réduction des inégalités", "ODD 5 — Égalité entre les sexes"],
        "etalon_nom": "Étalon Opérateur Crèches / Médico-Social Solidaire (réf. type Crèches AVIP / Habitat Inclusif)",
        "etalon_desc": "Accueil inconditionnel (places AVIP / handicap), taux d'encadrement supérieur aux minima réglementaires, alimentation bio/locale (EGalim) et gouvernance à lucrativité encadrée.",
        "etalon_scores": [94.0, 90.0, 82.0, 91.0, 86.0],
    },
    "Habitat spécifique & Foncières solidaires": {
        "poids": {"social": 0.25, "territorial": 0.25, "env": 0.25, "gouv": 0.15, "mesure": 0.10},
        "motif": "Pondération Foncières Solidaires & Habitat : équilibre strict entre inclusion résidentielle (25 %), revitalisation territoriale (25 %) et performance environnementale/thermique du bâti (25 %).",
        "kpi_cle": "Décote locative / sociale offerte par rapport au marché libre (%)",
        "kpi_cible": 25.0,
        "odd_defaut": ["ODD 11 — Villes & communautés durables", "ODD 13 — Mesures relatives à la lutte contre les changements climatiques", "ODD 10 — Réduction des inégalités"],
        "etalon_nom": "Étalon Foncière Solidaire ESUS (réf. type Foncière Chênelet / Habitat & Humanisme)",
        "etalon_desc": "Logements ou locaux d'activité à loyers maîtrisés, réhabilitation thermique haute performance (étiquette A/B, biosourcés), zéro artificialisation nette et bail réel/solidaire.",
        "etalon_scores": [90.0, 91.0, 92.0, 90.0, 88.0],
    },
}

STATUTS_JURIDIQUES = [
    "Association loi 1901 (activité économique)",
    "SCIC / SCOP (Société coopérative)",
    "SAS / SA de l'ESS (statuts loi 2014)",
    "SAS / Structure agréée ESUS",
    "Entreprise Publique Locale (SEM / SPL / SEMOP)",
    "Société commerciale classique en transition d'impact",
]

INSTRUMENTS_CDC = [
    "Fonds propres (actions + participation à la gouvernance)",
    "Quasi-fonds propres — Titres participatifs (coopératives)",
    "Quasi-fonds propres — Titres associatifs (associations)",
    "Quasi-fonds propres — Obligations convertibles (OC)",
    "Quasi-fonds propres — Prêts subordonnés / Comptes courants d'associés",
    "Mix Fonds propres + Quasi-fonds propres (en pari-passu)",
]

LISTE_ODD = [
    "ODD 1 — Éradication de la pauvreté",
    "ODD 3 — Bonne santé & bien-être",
    "ODD 4 — Éducation & formation de qualité",
    "ODD 5 — Égalité entre les sexes",
    "ODD 7 — Énergie propre & d'un coût abordable",
    "ODD 8 — Travail décent & croissance inclusive",
    "ODD 9 — Industrie, innovation & infrastructure durables",
    "ODD 10 — Réduction des inégalités",
    "ODD 11 — Villes & communautés durables",
    "ODD 12 — Consommation & production responsables",
    "ODD 13 — Mesures relatives à la lutte contre les changements climatiques",
]

ACTIONS_IMPACT_TYPES = [
    "Structuration gouvernance, comité d'impact & reporting VSME (0 € CAPEX — organisationnel)",
    "Inclusion RH, égalité F/H, politique handicap & parcours apprenants (0 € CAPEX — organisationnel)",
    "Charte achats responsables, ancrage local & clauses sociales SPASER (0 € CAPEX — organisationnel)",
    "Déploiement d'une offre accessible aux publics fragiles / QPV / zones rurales (programmatique)",
    "Mise en conformité Taxonomie UE / DNSH & sobriété énergétique/matière (investissement)",
    "Outillage SI de suivi longitudinal des bénéficiaires & audit d'impact tiers (outillage)",
    "Autre action d'amélioration extra-financière (saisie libre)",
]

CONTROLES_GARANTIES = {
    "gar_principes_ess": {
        "label": "Principes ESS / ESUS & encadrement de la lucrativité",
        "desc": "Poursuite d'une utilité sociale explicite, réserves impartageables ou réinvestissement majoritaire des bénéfices dans l'objet social et gouvernance démocratique ou ouverte aux parties prenantes.",
        "risque_ko": "Inéligibilité aux critères d'intervention du pôle ESS de la Banque des Territoires ou remise en cause de l'agrément ESUS.",
    },
    "gar_dnsh_taxonomie": {
        "label": "Taxonomie européenne — Principe DNSH & garanties sociales minimales",
        "desc": "Absence de préjudice important sur les 6 objectifs environnementaux européens (climat, eau, circularité, pollution, biodiversité) et respect des droits fondamentaux au travail (OIT / OCDE).",
        "risque_ko": "Blocage réglementaire pour les fonds à impact / Taxonomie UE et risque réputationnel majeur pour l'investisseur public.",
    },
    "gar_egalite_diversite": {
        "label": "Égalité professionnelle F/H, non-discrimination & santé-sécurité",
        "desc": "Conformité légale sociale, prévention des risques professionnels, politique active de réduction des écarts F/H et d'inclusion du handicap (en cohérence avec les engagements Groupe CDC).",
        "risque_ko": "Exposition juridique sociale, dégradation du climat interne (turn-over) et désalignement avec la charte ESG de l'investisseur.",
    },
    "gar_gouvernance_conflits": {
        "label": "Probité, prévention des conflits d'intérêts & transparence des instances",
        "desc": "Existence d'organes de contrôle effectifs (CA, CS, comité stratégique), séparation des pouvoirs, conventions réglementées tracées et conformité LCB-FT / Sapin II.",
        "risque_ko": "Risque de gouvernance critique interdisant une prise de participation minoritaire sécurisée.",
    },
}

LEXIQUE_ESG: List[Tuple[str, str, str]] = [
    (
        "Taxonomie européenne & DNSH",
        "Classification réglementaire de l'Union européenne définissant les activités économiques durables. Exige une contribution substantielle à au moins un objectif durable, l'absence de préjudice important sur les autres (DNSH) et le respect de garanties sociales minimales.",
        "À retenir : même une structure à fort impact social doit démontrer que ses bâtiments ou activités ne dégradent pas l'environnement (DNSH).",
    ),
    (
        "CSRD & Norme volontaire VSME (EFRAG)",
        "Directive européenne sur le reporting de durabilité (CSRD) fondée sur la double matérialité (impact de l'entreprise sur la société et impact des risques ESG sur ses finances). La norme VSME en est la déclinaison officielle simplifiée pour les PME et structures de l'ESS non cotées.",
        "À retenir : le standard VSME permet de structurer un reporting extra-financier rigoureux et proportionné sans alourdir la gestion d'une PME ou association.",
    ),
    (
        "ISO 26000",
        "Norme internationale de référence sur la Responsabilité Sociétale des Organisations, structurée autour de 7 questions centrales : gouvernance, droits humains, conditions de travail, environnement, loyauté des pratiques, bénéficiaires/consommateurs et développement local.",
        "À retenir : l'ISO 26000 offre la grille de lecture la plus complète pour évaluer l'équilibre global d'une structure de l'ESS sur son territoire.",
    ),
    (
        "ODD (Objectifs de Développement Durable — ONU)",
        "17 objectifs mondiaux adoptés par l'ONU à horizon 2030. En investissement à impact, on sélectionne 2 à 4 ODD prioritaires directement reliés à des indicateurs physiques mesurables.",
        "À retenir : citer un ODD sans indicateur chiffré relève du déclaratif ; chaque ODD retenu doit être adossé à une cible opérationnelle suivie annuellement.",
    ),
    (
        "Référentiel B-Corp (BIA — B Impact Assessment)",
        "Standard international privé évaluant l'impact réel d'une organisation sur 200 points répartis en 5 domaines (Gouvernance, Collaborateurs, Communauté, Environnement, Clients/Bénéficiaires). Le seuil de labellisation est fixé à 80/200.",
        "À retenir : un score équivalent supérieur à 80/200 témoigne d'un modèle d'affaires nativement tourné vers la création de valeur sociale et environnementale.",
    ),
    (
        "Agrément ESUS (Entreprise Solidaire d'Utilité Sociale)",
        "Agrément d'État (loi ESS 2014) attestant qu'une structure poursuit une utilité sociale à titre principal, que cette recherche impacte significativement son compte de résultat et que son échelle de rémunérations est strictement encadrée.",
        "À retenir : l'agrément ESUS sécurise juridiquement la thèse d'impact social et ouvre l'accès aux financements solidaires et quasi-fonds propres dédiés.",
    ),
    (
        "Pari-passu & Quasi-fonds propres (Titres participatifs / associatifs, OC)",
        "Intervention financière où l'investisseur public (Banque des Territoires) investit aux mêmes conditions de risque qu'un co-investisseur privé (pari-passu), en fonds propres ou via des dettes long terme assimilées à des fonds propres adaptés aux statuts coopératifs ou associatifs.",
        "À retenir : l'audit extra-financier permet d'adosser le pacte d'actionnaires ou le contrat d'émission à des engagements d'impact précis.",
    ),
    (
        "Impact-washing",
        "Décalage manifeste entre l'ambition sociale ou environnementale revendiquée par une structure et la réalité des moyens, des processus et des résultats mesurés sur le terrain.",
        "À retenir : Archétype ESG détecte automatiquement tout écart supérieur à 12 points entre la cible d'impact affichée et les actions réellement mises en œuvre.",
    ),
]


# =============================================================================
# STYLE & BANDEAU BLEU INSTITUTIONNEL SÉRIE ARCHÉTYPE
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
            min-width: 240px;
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
        right_html = (
            f"<div class='arch-kpi-box'>"
            f"<div class='arch-score'>{score:.1f} <span style='font-size:15px;font-weight:600;color:#bfdbfe;'>/ 100</span></div>"
            f"<div class='arch-delta'>Équivalent B-Corp : {bcorp_eq:.0f} / 200 (seuil 80)</div>"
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
# UTILITAIRES ROBUSTES & CONNEXION SUPABASE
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


def default_suivi_esg(score_base: float, benef_base: int) -> List[Dict[str, Any]]:
    return [
        {"Exercice": "Année N (T+1)", "actif": True, "score_constate": round(min(96.0, score_base + 4.0), 1), "beneficiaires": int(benef_base * 1.10)},
        {"Exercice": "Année N+1 (T+2)", "actif": False, "score_constate": round(min(96.0, score_base + 8.0), 1), "beneficiaires": int(benef_base * 1.20)},
        {"Exercice": "Année N+2 (T+3)", "actif": False, "score_constate": round(min(96.0, score_base + 11.0), 1), "beneficiaires": int(benef_base * 1.30)},
    ]


def sanitize_dossier_esg(raw: Dict[str, Any], idx: int = 1) -> Dict[str, Any]:
    d = dict(raw) if isinstance(raw, dict) else {}
    d["id"] = str(d.get("id", f"esg-{idx}"))
    d["nom_cible"] = str(d.get("nom_cible", f"Structure ESS {idx}"))
    filieres = list(FILIERES_LOT7.keys())
    if d.get("filiere") not in filieres:
        d["filiere"] = filieres[0]
    f_meta = FILIERES_LOT7[d["filiere"]]

    if d.get("statut_juridique") not in STATUTS_JURIDIQUES:
        d["statut_juridique"] = STATUTS_JURIDIQUES[3]
    if d.get("instrument_cdc") not in INSTRUMENTS_CDC:
        d["instrument_cdc"] = INSTRUMENTS_CDC[0]

    d.setdefault("territoire", "Bretagne — Ille-et-Vilaine (35)")
    d["ticket_cdc_ke"] = s_float(d.get("ticket_cdc_ke"), 350.0)
    d["besoin_total_ke"] = s_float(d.get("besoin_total_ke"), 900.0)
    d["pari_passu_ok"] = bool(d.get("pari_passu_ok", True))
    d["preuves_validees"] = bool(d.get("preuves_validees", False))
    d.setdefault("source_donnees", "Revue documentaire & entretiens dirigeants")
    d["horizon_ans"] = max(2, min(10, s_int(d.get("horizon_ans"), 5)))

    d["etp_totaux"] = s_float(d.get("etp_totaux"), 35.0)
    d["part_emplois_inclusifs_pct"] = s_float(d.get("part_emplois_inclusifs_pct"), 45.0)
    d["beneficiaires_annuels"] = max(1, s_int(d.get("beneficiaires_annuels"), 220))
    d["kpi_sectoriel_val"] = s_float(d.get("kpi_sectoriel_val"), f_meta["kpi_cible"] - 8.0)
    d["part_femmes_codir_pct"] = s_float(d.get("part_femmes_codir_pct"), 45.0)
    d["heures_formation_sal_an"] = s_float(d.get("heures_formation_sal_an"), 21.0)
    d["ecart_salarial_ratio"] = s_float(d.get("ecart_salarial_ratio"), 4.2)

    d["implantation_prioritaire_pct"] = s_float(d.get("implantation_prioritaire_pct"), 65.0)
    d["achats_locaux_ess_pct"] = s_float(d.get("achats_locaux_ess_pct"), 55.0)
    d["accessibilite_tarifaire_pct"] = s_float(d.get("accessibilite_tarifaire_pct"), 70.0)

    d["utiliser_score_vert"] = bool(d.get("utiliser_score_vert", False))
    d["score_archetype_vert"] = s_float(d.get("score_archetype_vert"), 72.0)
    d["env_sobriete_energie_score"] = s_float(d.get("env_sobriete_energie_score"), 62.0)
    d["env_circularite_zan_score"] = s_float(d.get("env_circularite_zan_score"), 68.0)

    d["maturite_gouvernance_pct"] = s_float(d.get("maturite_gouvernance_pct"), 70.0)
    d["maturite_reporting_pct"] = s_float(d.get("maturite_reporting_pct"), 55.0)
    d["cible_score_direction"] = s_float(d.get("cible_score_direction"), 78.0)

    if not isinstance(d.get("odd_retenus"), list) or not d["odd_retenus"]:
        d["odd_retenus"] = list(f_meta["odd_defaut"])

    for k_g in CONTROLES_GARANTIES:
        if d.get(k_g) not in ("Conforme", "Partiel / À formaliser", "Non conforme"):
            d[k_g] = "Conforme"

    if not isinstance(d.get("actions_liste"), list):
        d["actions_liste"] = []

    d["suivi_actif"] = bool(d.get("suivi_actif", False))
    defs_s = default_suivi_esg(68.0, d["beneficiaires_annuels"])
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
                "beneficiaires": max(0, s_int(it.get("beneficiaires"), defs_s[j]["beneficiaires"])),
            })
        d["suivi_3ans"] = clean_s

    d.setdefault("diagnostic_editable", "")
    d.setdefault("plan_editable", "")
    d.setdefault("avis_editable", "")
    return d


def default_dossiers_esg() -> List[Dict[str, Any]]:
    fils = list(FILIERES_LOT7.keys())
    raw_list = [
        {
            "id": "esg-siae-bretagne",
            "nom_cible": "SAS ESUS Tremplin Logistique & Réemploi",
            "filiere": fils[0],
            "statut_juridique": "SAS / Structure agréée ESUS",
            "instrument_cdc": "Mix Fonds propres + Quasi-fonds propres (en pari-passu)",
            "territoire": "Bretagne — QPV Rennes & Pays de Fougères (35)",
            "ticket_cdc_ke": 350.0,
            "besoin_total_ke": 850.0,
            "pari_passu_ok": True,
            "preuves_validees": True,
            "source_donnees": "Bilans sociaux N-2/N-1, agrément ESUS & audit Archétype Vert",
            "horizon_ans": 5,
            "etp_totaux": 48.0,
            "part_emplois_inclusifs_pct": 62.0,
            "beneficiaires_annuels": 135,
            "kpi_sectoriel_val": 58.0,
            "part_femmes_codir_pct": 50.0,
            "heures_formation_sal_an": 28.0,
            "ecart_salarial_ratio": 3.8,
            "implantation_prioritaire_pct": 75.0,
            "achats_locaux_ess_pct": 64.0,
            "accessibilite_tarifaire_pct": 80.0,
            "utiliser_score_vert": True,
            "score_archetype_vert": 74.5,
            "maturite_gouvernance_pct": 75.0,
            "maturite_reporting_pct": 62.0,
            "cible_score_direction": 80.0,
            "gar_principes_ess": "Conforme",
            "gar_dnsh_taxonomie": "Conforme",
            "gar_egalite_diversite": "Conforme",
            "gar_gouvernance_conflits": "Partiel / À formaliser",
            "actions_liste": [
                {
                    "intitule": "Création d'un Comité des Parties Prenantes & reporting annuel VSME",
                    "categorie": ACTIONS_IMPACT_TYPES[0],
                    "capex_ke": 0.0,
                    "opex_ke_an": 0.0,
                    "gain_social": 2.0,
                    "gain_terr": 2.0,
                    "gain_env": 0.0,
                    "gain_gouv": 10.0,
                    "gain_mesure": 14.0,
                    "echeance": "6 mois (pré-closing / post-closing immédiat)",
                },
                {
                    "intitule": "Cellule dédiée placement entreprises partenaires (+10 pts sorties dynamiques)",
                    "categorie": ACTIONS_IMPACT_TYPES[1],
                    "capex_ke": 0.0,
                    "opex_ke_an": 18.0,
                    "gain_social": 9.0,
                    "gain_terr": 5.0,
                    "gain_env": 0.0,
                    "gain_gouv": 2.0,
                    "gain_mesure": 6.0,
                    "echeance": "12 mois",
                },
            ],
        },
        {
            "id": "esg-etalon-90",
            "nom_cible": "[ÉTALON 90+] SCIC Campus Métiers de la Transition",
            "filiere": fils[1],
            "statut_juridique": "SCIC / SCOP (Société coopérative)",
            "instrument_cdc": "Quasi-fonds propres — Titres participatifs (coopératives)",
            "territoire": "Pays de la Loire & Bretagne (multi-sites ruraux et QPV)",
            "ticket_cdc_ke": 500.0,
            "besoin_total_ke": 1400.0,
            "pari_passu_ok": True,
            "preuves_validees": True,
            "source_donnees": "Rapport d'impact audité, certification Qualiopi & B-Corp (98/200)",
            "horizon_ans": 5,
            "etp_totaux": 64.0,
            "part_emplois_inclusifs_pct": 35.0,
            "beneficiaires_annuels": 820,
            "kpi_sectoriel_val": 81.0,
            "part_femmes_codir_pct": 55.0,
            "heures_formation_sal_an": 35.0,
            "ecart_salarial_ratio": 3.2,
            "implantation_prioritaire_pct": 85.0,
            "achats_locaux_ess_pct": 78.0,
            "accessibilite_tarifaire_pct": 92.0,
            "utiliser_score_vert": True,
            "score_archetype_vert": 86.0,
            "maturite_gouvernance_pct": 92.0,
            "maturite_reporting_pct": 90.0,
            "cible_score_direction": 90.0,
            "actions_liste": [
                {
                    "intitule": "Suivi longitudinal automatisé à 12 et 24 mois & open-data impact",
                    "categorie": ACTIONS_IMPACT_TYPES[5],
                    "capex_ke": 25.0,
                    "opex_ke_an": 4.0,
                    "gain_social": 4.0,
                    "gain_terr": 4.0,
                    "gain_env": 3.0,
                    "gain_gouv": 3.0,
                    "gain_mesure": 8.0,
                    "echeance": "12 mois",
                }
            ],
        },
        {
            "id": "esg-tierslieu-rural",
            "nom_cible": "Association La Manufacture Solidaire (Tiers-Lieu & Crèche AVIP)",
            "filiere": fils[2],
            "statut_juridique": "Association loi 1901 (activité économique)",
            "instrument_cdc": "Quasi-fonds propres — Titres associatifs (associations)",
            "territoire": "Centre-Bretagne — Zone de revitalisation rurale (22)",
            "ticket_cdc_ke": 250.0,
            "besoin_total_ke": 620.0,
            "pari_passu_ok": True,
            "preuves_validees": False,
            "source_donnees": "Qualification par questionnaire terrain (sans rapport RSE formalisé)",
            "horizon_ans": 5,
            "etp_totaux": 16.0,
            "part_emplois_inclusifs_pct": 30.0,
            "beneficiaires_annuels": 450,
            "kpi_sectoriel_val": 48.0,
            "part_femmes_codir_pct": 60.0,
            "heures_formation_sal_an": 16.0,
            "ecart_salarial_ratio": 2.9,
            "implantation_prioritaire_pct": 90.0,
            "achats_locaux_ess_pct": 72.0,
            "accessibilite_tarifaire_pct": 85.0,
            "utiliser_score_vert": False,
            "env_sobriete_energie_score": 68.0,
            "env_circularite_zan_score": 88.0,
            "maturite_gouvernance_pct": 68.0,
            "maturite_reporting_pct": 42.0,
            "cible_score_direction": 74.0,
            "gar_dnsh_taxonomie": "Partiel / À formaliser",
            "actions_liste": [
                {
                    "intitule": "Mise en place du référentiel d'indicateurs VSME & registre bénéficiaires (0 € CAPEX)",
                    "categorie": ACTIONS_IMPACT_TYPES[0],
                    "capex_ke": 0.0,
                    "opex_ke_an": 0.0,
                    "gain_social": 4.0,
                    "gain_terr": 4.0,
                    "gain_env": 4.0,
                    "gain_gouv": 8.0,
                    "gain_mesure": 22.0,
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
        "filiere": dossier["filiere"],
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
# MOTEUR D'ÉVALUATION EXTRA-FINANCIÈRE & TRADUCTION MULTI-RÉFÉRENTIELS
# =============================================================================
def evaluer_dossier_esg(d: Dict[str, Any]) -> Dict[str, Any]:
    f_meta = FILIERES_LOT7[d["filiere"]]
    poids = f_meta["poids"]
    etalon_vals = f_meta["etalon_scores"]

    ratio_kpi = min(1.25, max(0.2, s_float(d["kpi_sectoriel_val"]) / max(1.0, float(f_meta["kpi_cible"]))))
    bonus_parite = 8.0 if 40.0 <= s_float(d["part_femmes_codir_pct"]) <= 60.0 else (4.0 if s_float(d["part_femmes_codir_pct"]) >= 30.0 else 0.0)
    bonus_form = min(10.0, s_float(d["heures_formation_sal_an"]) * 0.35)
    soc_t0 = min(
        94.0,
        max(
            25.0,
            22.0 + ratio_kpi * 38.0 + min(20.0, s_float(d["part_emplois_inclusifs_pct"]) * 0.30) + bonus_parite + bonus_form,
        ),
    )

    terr_t0 = min(
        95.0,
        max(
            25.0,
            0.40 * s_float(d["implantation_prioritaire_pct"])
            + 0.30 * s_float(d["achats_locaux_ess_pct"])
            + 0.30 * s_float(d["accessibilite_tarifaire_pct"]),
        ),
    )

    if bool(d.get("utiliser_score_vert", False)):
        env_t0 = min(96.0, max(20.0, s_float(d["score_archetype_vert"])))
    else:
        env_t0 = min(
            95.0,
            max(20.0, 0.50 * s_float(d["env_sobriete_energie_score"]) + 0.50 * s_float(d["env_circularite_zan_score"])),
        )

    ecart_sal = s_float(d["ecart_salarial_ratio"], 5.0)
    bonus_ecart = 12.0 if ecart_sal <= 5.0 else (6.0 if ecart_sal <= 7.0 else (-8.0 if ecart_sal > 10.0 else 0.0))
    bonus_statut = 8.0 if ("ESUS" in d["statut_juridique"] or "SCIC" in d["statut_juridique"] or "Association" in d["statut_juridique"]) else 3.0
    gouv_t0 = min(95.0, max(20.0, 0.75 * s_float(d["maturite_gouvernance_pct"]) + bonus_ecart + bonus_statut))

    preuves_ok = bool(d.get("preuves_validees", False))
    mes_t0 = min(95.0, max(20.0, 0.80 * s_float(d["maturite_reporting_pct"]) + (15.0 if preuves_ok else 0.0)))

    actions = d.get("actions_liste", [])
    capex_tot = round(sum(max(0.0, s_float(a.get("capex_ke"))) for a in actions), 1)
    opex_tot = round(sum(s_float(a.get("opex_ke_an")) for a in actions), 1)

    g_soc = min(22.0, sum(max(0.0, s_float(a.get("gain_social"))) for a in actions) * 0.85)
    g_ter = min(22.0, sum(max(0.0, s_float(a.get("gain_terr"))) for a in actions) * 0.85)
    g_env = min(22.0, sum(max(0.0, s_float(a.get("gain_env"))) for a in actions) * 0.85)
    g_gou = min(22.0, sum(max(0.0, s_float(a.get("gain_gouv"))) for a in actions) * 0.85)
    g_mes = min(28.0, sum(max(0.0, s_float(a.get("gain_mesure"))) for a in actions) * 0.85)

    soc_proj = round(min(96.0, soc_t0 + g_soc), 1)
    terr_proj = round(min(96.0, terr_t0 + g_ter), 1)
    env_proj = round(min(96.0, env_t0 + g_env), 1)
    gouv_proj = round(min(96.0, gouv_t0 + g_gou), 1)
    mes_proj = round(min(96.0, mes_t0 + g_mes), 1)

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
    nb_ko, nb_part = 0, 0
    rows_garanties: List[Dict[str, str]] = []

    for k_g, meta_g in CONTROLES_GARANTIES.items():
        st_g = str(d.get(k_g, "Conforme"))
        if st_g == "Non conforme":
            nb_ko += 1
            red_flags.append(f"Non-conformité bloquante : {meta_g['label']}.")
        elif st_g == "Partiel / À formaliser":
            nb_part += 1
            vigilances.append(f"Garantie à formaliser (clause pacte / plan d'action) : {meta_g['label']}.")
        rows_garanties.append({
            "Garantie fondamentale (Investisseur public & Taxonomie)": meta_g["label"],
            "Statut": st_g,
            "Enjeu & Risque associé": meta_g["risque_ko"] if st_g != "Conforme" else "Maîtrisé",
        })

    if s_float(d["ticket_cdc_ke"]) < 200.0:
        vigilances.append(
            f"Ticket Banque des Territoires ({d['ticket_cdc_ke']:.0f} k€) inférieur au repère habituel du pôle ESS (> 200 k€)."
        )
    if not bool(d.get("pari_passu_ok", True)):
        vigilances.append("Co-investissement pari-passu non confirmé à ce stade (effet de levier privé à sécuriser).")

    cible_dir = s_float(d.get("cible_score_direction"), 75.0)
    if cible_dir - score_proj_brut > 12.0:
        vigilances.append(
            f"Écart de crédibilité (risque d'impact-washing) : ambition affichée ({cible_dir:.0f}/100) non couverte par le plan d'actions ({score_proj_brut:.1f}/100)."
        )
    if cible_dir - score_proj_brut > 22.0 and len(actions) == 0:
        red_flags.append("Ambition extra-financière élevée affichée sans aucune action opérationnelle définie.")

    suivi_actif = bool(d.get("suivi_actif", False))
    suivi_comparatif: List[Dict[str, Any]] = []
    der_ecart_suivi = 0.0
    if suivi_actif:
        for idx_s, s_row in enumerate(d.get("suivi_3ans", []), start=1):
            if not bool(s_row.get("actif", False)):
                continue
            frac = min(1.0, idx_s / 2.0)
            sc_attendu = round(score_t0_brut + (score_proj_brut - score_t0_brut) * frac, 1)
            sc_const = round(s_float(s_row.get("score_constate"), sc_attendu), 1)
            ec_s = round(sc_const - sc_attendu, 1)
            der_ecart_suivi = ec_s
            suivi_comparatif.append({
                "Exercice": str(s_row.get("Exercice", f"N+{idx_s-1}")),
                "Score attendu (/100)": sc_attendu,
                "Score constaté (/100)": sc_const,
                "Écart (pt)": f"{ec_s:+.1f}",
                "Bénéficiaires constatés": s_int(s_row.get("beneficiaires"), d["beneficiaires_annuels"]),
            })
        if suivi_comparatif and der_ecart_suivi < -6.0:
            vigilances.append(f"Retard d'exécution d'impact constaté au suivi ({der_ecart_suivi:+.1f} pt sous la trajectoire cible).")

    ret_rf = round(len(red_flags) * 10.0, 1)
    ret_vig = round(min(10.0, len(vigilances) * 2.0), 1)
    ret_prv = 0.0 if preuves_ok else 5.0
    total_ret = round(ret_rf + ret_vig + ret_prv, 1)

    plafond_actif = nb_ko > 0
    score_avant_plafond = round(max(0.0, min(100.0, score_proj_brut - total_ret)), 1)
    score_final = min(59.0, score_avant_plafond) if plafond_actif else score_avant_plafond
    ecart_seuil = round(score_final - SEUIL_POSITIF, 1)

    bcorp_eq = round(score_final * 1.38, 0)
    taxo_statut = (
        "Aligné (Contribution substantielle & DNSH vérifié)"
        if (d["gar_dnsh_taxonomie"] == "Conforme" and env_proj >= 65.0 and nb_ko == 0)
        else ("Éligible en transition (DNSH / preuves à consolider)" if nb_ko == 0 else "Non aligné (blocage DNSH ou garanties minimales)")
    )
    csrd_vsme_niv = (
        "Conforme Standard VSME complet & prêt double matérialité CSRD"
        if mes_proj >= 75.0 and preuves_ok
        else ("Socle VSME de base opérationnel (indicateurs à fiabiliser)" if mes_proj >= 55.0 else "Émergent — structuration du reporting requise")
    )
    iso26000_niv = (
        "Maturité exemplaire / engagée (7 questions centrales couvertes)"
        if score_final >= 75.0
        else ("Maturité confirmée (progression structurée)" if score_final >= 60.0 else "Maturité initiale / partielle")
    )

    matrice_referentiels = [
        {
            "Référentiel réglementaire / normatif": "1. Taxonomie européenne & DNSH",
            "Score / Niveau atteint": taxo_statut,
            "Lecture analytique pour le comité": f"Pilier Environnement à {env_proj:.0f}/100 | Statut DNSH : {d['gar_dnsh_taxonomie']}.",
        },
        {
            "Référentiel réglementaire / normatif": "2. CSRD / Norme PME volontaire (VSME)",
            "Score / Niveau atteint": csrd_vsme_niv,
            "Lecture analytique pour le comité": f"Couverture ESRS E1/E5 ({env_proj:.0f}), S1/S3 ({soc_proj:.0f}), G1 ({gouv_proj:.0f}) | Traçabilité : {mes_proj:.0f}/100.",
        },
        {
            "Référentiel réglementaire / normatif": "3. Norme ISO 26000 (RSO)",
            "Score / Niveau atteint": iso26000_niv,
            "Lecture analytique pour le comité": f"Gouvernance ({gouv_proj:.0f}), Conditions de travail & inclusion ({soc_proj:.0f}), Développement local ({terr_proj:.0f}).",
        },
        {
            "Référentiel réglementaire / normatif": "4. Évaluation équivalente B-Corp (BIA)",
            "Score / Niveau atteint": f"{bcorp_eq:.0f} / 200 (seuil référence : 80/200)",
            "Lecture analytique pour le comité": "Modèle d'affaires à impact vérifiable (> 80 pts)" if bcorp_eq >= 80 else "En deçà du seuil de certification B-Corp (< 80 pts).",
        },
        {
            "Référentiel réglementaire / normatif": "5. Objectifs de Développement Durable (ODD)",
            "Score / Niveau atteint": f"{len(d['odd_retenus'])} ODD priorisé(s) & mesuré(s)",
            "Lecture analytique pour le comité": " ; ".join(d["odd_retenus"]) + f" — KPI central : {d['kpi_sectoriel_val']:.1f} % (cible réf. {f_meta['kpi_cible']:.0f} %).",
        },
    ]

    axes_5 = [
        {
            "Pilier": f"1. Impact Social & Inclusion ({int(poids['social']*100)} %)",
            "Indicateurs clés": f"{f_meta['kpi_cle']} ({d['kpi_sectoriel_val']:.0f}%), emplois inclusifs ({d['part_emplois_inclusifs_pct']:.0f}%)",
            "T0 (/100)": round(soc_t0, 1),
            "Projeté (/100)": soc_proj,
            "Évolution": f"{soc_proj - soc_t0:+.1f} pt",
            "Étalon 90+ (/100)": etalon_vals[0],
        },
        {
            "Pilier": f"2. Ancrage & Utilité Territoriale ({int(poids['territorial']*100)} %)",
            "Indicateurs clés": f"Zones prioritaires QPV/ZRR ({d['implantation_prioritaire_pct']:.0f}%), achats locaux/ESS ({d['achats_locaux_ess_pct']:.0f}%)",
            "T0 (/100)": round(terr_t0, 1),
            "Projeté (/100)": terr_proj,
            "Évolution": f"{terr_proj - terr_t0:+.1f} pt",
            "Étalon 90+ (/100)": etalon_vals[1],
        },
        {
            "Pilier": f"3. Environnement & Taxonomie ({int(poids['env']*100)} %)",
            "Indicateurs clés": "Passerelle Archétype Vert" if d["utiliser_score_vert"] else "Sobriété énergétique, circularité & ZAN",
            "T0 (/100)": round(env_t0, 1),
            "Projeté (/100)": env_proj,
            "Évolution": f"{env_proj - env_t0:+.1f} pt",
            "Étalon 90+ (/100)": etalon_vals[2],
        },
        {
            "Pilier": f"4. Gouvernance ESS & Partage ({int(poids['gouv']*100)} %)",
            "Indicateurs clés": f"{d['statut_juridique']}, ratio salarial 1:{d['ecart_salarial_ratio']:.1f}",
            "T0 (/100)": round(gouv_t0, 1),
            "Projeté (/100)": gouv_proj,
            "Évolution": f"{gouv_proj - gouv_t0:+.1f} pt",
            "Étalon 90+ (/100)": etalon_vals[3],
        },
        {
            "Pilier": f"5. Mesure d'Impact & Preuves ({int(poids['mesure']*100)} %)",
            "Indicateurs clés": f"Reporting VSME/CSRD ({d['maturite_reporting_pct']:.0f}%), preuves {'validées' if preuves_ok else 'à auditer'}",
            "T0 (/100)": round(mes_t0, 1),
            "Projeté (/100)": mes_proj,
            "Évolution": f"{mes_proj - mes_t0:+.1f} pt",
            "Étalon 90+ (/100)": etalon_vals[4],
        },
    ]

    conditions_liste = [
        {
            "libelle": f"Note globale extra-financière >= {SEUIL_POSITIF:.0f}/100 (équivalent B-Corp >= 80/200)",
            "validee": score_final >= SEUIL_POSITIF and bcorp_eq >= 80.0,
            "detail": f"{score_final:.1f}/100 | Équivalent B-Corp : {bcorp_eq:.0f}/200",
        },
        {
            "libelle": "Respect des garanties fondamentales ESS, DNSH & Gouvernance (0 non-conformité)",
            "validee": nb_ko == 0 and len(red_flags) == 0,
            "detail": "Garanties fondamentales respectées" if (nb_ko == 0 and len(red_flags) == 0) else f"{nb_ko} non-conformité(s) / {len(red_flags)} Red Flag(s)",
        },
        {
            "libelle": "Alignement avec la thèse d'impact sectorielle (KPI métier & ODD quantifiés)",
            "validee": soc_proj >= 65.0 and terr_proj >= 60.0,
            "detail": f"Social : {soc_proj:.0f}/100 • Territorial : {terr_proj:.0f}/100 ({d['beneficiaires_annuels']} bénéficiaires/an)",
        },
        {
            "libelle": "Traçabilité des indicateurs & pièces justificatives vérifiées",
            "validee": preuves_ok and mes_proj >= 60.0,
            "detail": f"Source : {d['source_donnees']} ({'Auditée' if preuves_ok else 'Déclarative à consolider'})",
        },
    ]

    if all(c["validee"] for c in conditions_liste) and len(vigilances) <= 1:
        statut = "Positif (Impact élevé & structuré)"
    elif score_final >= SEUIL_POSITIF and nb_ko == 0 and len(red_flags) == 0:
        statut = "Positif sous condition (clauses d'impact)"
    elif score_final >= 48.0:
        statut = "Vigilance / Plan d'impact à renforcer"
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
        benef_y = round(float(d["beneficiaires_annuels"]) * (1.0 + 0.07 * y * (1.0 if len(actions) > 0 else 0.3)), 0)
        rows_traj.append({
            "Période": per,
            "Score ESG avec plan (/100)": sc_y,
            "Seuil investisseur 65 (/100)": SEUIL_POSITIF,
            "Ambition affichée (/100)": cible_y,
            "Étalon sectoriel (/100)": 90.0,
            "Bénéficiaires annuels estimés": benef_y,
        })
    df_traj = pd.DataFrame(rows_traj)

    poids_resume = (
        f"{int(poids['social']*100)}% Social, {int(poids['territorial']*100)}% Territorial, "
        f"{int(poids['env']*100)}% Environnement, {int(poids['gouv']*100)}% Gouvernance, {int(poids['mesure']*100)}% Mesure"
    )
    explication_note = (
        f"Socle sectoriel pondéré ({poids_resume}) : départ T0 {score_t0_brut:.1f}/100 -> projeté avec plan {score_proj_brut:.1f}/100 "
        f"- abattements prudentiels ({total_ret:.1f} pt : Red Flags -{ret_rf:.1f}, Vigilances -{ret_vig:.1f}, Preuves -{ret_prv:.1f})"
        + (" -> PLAFONNÉ À 59/100 pour non-conformité sur une garantie fondamentale." if plafond_actif else f" = {score_final:.1f}/100.")
    )

    synthese_retenir = (
        f"• THÈSE D'INVESTISSEMENT & PÉRIMÈTRE : « {d['nom_cible']} » ({d['statut_juridique']} • {d['filiere']}) sollicite {d['ticket_cdc_ke']:.0f} k€ via {d['instrument_cdc']} sur un besoin total de {d['besoin_total_ke']:.0f} k€ ({d['territoire']}).\n"
        f"• PERFORMANCE MULTI-RÉFÉRENTIELS : Score extra-financier calibré de {score_final:.1f}/100 (équivalent B-Corp : {bcorp_eq:.0f}/200) | Taxonomie UE : {taxo_statut} | Reporting : {csrd_vsme_niv}.\n"
        f"• IMPACT RÉEL & PLAN D'ACTIONS : {d['beneficiaires_annuels']} bénéficiaires/an et {d['etp_totaux']:.0f} ETP (dont {d['part_emplois_inclusifs_pct']:.0f} % inclusifs) ; {f_meta['kpi_cle']} à {d['kpi_sectoriel_val']:.1f} %. Les {len(actions)} action(s) du plan d'amélioration représentent {capex_tot:.0f} k€ de CAPEX et {opex_tot:+.1f} k€/an d'OPEX.\n"
        f"• ORIENTATION COMITÉ : Avis « {statut} » ({len(red_flags)} point(s) bloquant(s), {len(vigilances)} point(s) de vigilance à intégrer aux clauses d'impact)."
    )

    diag_defaut = (
        f"- Structure & Montage : {d['nom_cible']} ({d['statut_juridique']}), filière {d['filiere']}, implantée sur {d['territoire']}. Ticket étudié : {d['ticket_cdc_ke']:.0f} k€ / {d['besoin_total_ke']:.0f} k€ ({d['instrument_cdc']}).\n"
        f"- Impact Social & Territorial : {d['etp_totaux']:.0f} ETP ({d['part_emplois_inclusifs_pct']:.0f} % en parcours inclusifs), {d['beneficiaires_annuels']} bénéficiaires/an, {f_meta['kpi_cle']} mesuré à {d['kpi_sectoriel_val']:.1f} % (repère sectoriel : {f_meta['kpi_cible']:.0f} %). Implantation prioritaire QPV/rural à {d['implantation_prioritaire_pct']:.0f} %.\n"
        f"- Lecture croisée réglementaire : Taxonomie UE = {taxo_statut} ; CSRD/VSME = {csrd_vsme_niv} ; ISO 26000 = {iso26000_niv} ; Équivalent B-Corp = {bcorp_eq:.0f}/200 ; ODD = {', '.join(d['odd_retenus'])}.\n"
        f"- Gouvernance & Traçabilité : ratio d'équité salariale 1:{d['ecart_salarial_ratio']:.1f}, parité instances dirigeantes {d['part_femmes_codir_pct']:.0f} %, source : {d['source_donnees']}."
    )

    plan_defaut = (
        f"- [Clauses d'impact pacte / contrat d'émission] Indexer le suivi annuel de la participation sur le KPI '{f_meta['kpi_cle']}' (cible >= {f_meta['kpi_cible']:.0f} %) et sur le maintien des garanties ESS/DNSH.\n"
        f"- [Structuration du reporting (sans CAPEX lourd)] Déployer une trame annuelle alignée sur la norme volontaire PME (VSME) et suivre l'exécution à N, N+1 et N+2.\n"
        f"- [Plan d'actions modélisé] Mettre en œuvre les {len(actions)} action(s) retenues (CAPEX {capex_tot:.0f} k€, OPEX {opex_tot:+.1f} k€/an) pour porter le socle extra-financier de {score_t0_brut:.1f} à {score_proj_brut:.1f}/100."
    )

    diag_ret = str(d.get("diagnostic_editable") or "").strip() or diag_defaut
    plan_ret = str(d.get("plan_editable") or "").strip() or plan_defaut
    rf_txt = " ; ".join(red_flags) if red_flags else "Aucun Red Flag bloquant."
    vig_txt = " ; ".join(vigilances) if vigilances else "Aucune vigilance majeure."

    avis_defaut = (
        f"{NOM_SOLUTION} — NOTE D'ANALYSE D'IMPACT EXTRA-FINANCIÈRE (AMONT COMITÉ)\n"
        f"Cible : {d['nom_cible']} — {d['statut_juridique']} | Filière : {d['filiere']}\n"
        f"Orientation d'avis : « {statut} » — Note globale ESG : {score_final:.1f}/100 ({ecart_seuil:+.1f} pt vs seuil 65) | Équivalent B-Corp : {bcorp_eq:.0f}/200.\n"
        f"Méthode & Pondération : {explication_note}\n\n"
        f"1. Revue de la performance extra-financière (Taxonomie, CSRD/VSME, ISO 26000, ODD, B-Corp) :\n{diag_ret}\n\n"
        f"2. Points bloquants (Red Flags) : {rf_txt}\n"
        f"3. Points de vigilance & conditions préalables : {vig_txt}\n\n"
        f"4. Plan d'actions d'impact & modalités de reporting post-investissement :\n{plan_ret}\n\n"
        f"{MENTION_IDENTITE}"
    )
    avis_ret = str(d.get("avis_editable") or "").strip() or avis_defaut

    return {
        "f_meta": f_meta,
        "poids_resume": poids_resume,
        "score_t0_brut": score_t0_brut,
        "score_proj_brut": score_proj_brut,
        "ret_rf": ret_rf,
        "ret_vig": ret_vig,
        "ret_prv": ret_prv,
        "plafond_actif": plafond_actif,
        "score_final": score_final,
        "ecart_seuil": ecart_seuil,
        "bcorp_eq": bcorp_eq,
        "taxo_statut": taxo_statut,
        "csrd_vsme_niv": csrd_vsme_niv,
        "iso26000_niv": iso26000_niv,
        "statut": statut,
        "capex_tot": capex_tot,
        "opex_tot": opex_tot,
        "explication_note": explication_note,
        "synthese_retenir": synthese_retenir,
        "axes_5": axes_5,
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
        "Structure auditée": d["nom_cible"],
        "Filière ESS & Formation": d["filiere"],
        "Statut juridique": d["statut_juridique"],
        "Instrument financier étudié": d["instrument_cdc"],
        "Ticket CDC (k€)": d["ticket_cdc_ke"],
        "Besoin total (k€)": d["besoin_total_ke"],
        "Territoire": d["territoire"],
        "Note ESG finale (/100)": b["score_final"],
        "Équivalent B-Corp (/200)": b["bcorp_eq"],
        "Statut Taxonomie UE / DNSH": b["taxo_statut"],
        "Maturité CSRD / VSME": b["csrd_vsme_niv"],
        "Avis Comité": b["statut"],
        "ETP totaux": d["etp_totaux"],
        "Emplois inclusifs (%)": d["part_emplois_inclusifs_pct"],
        "Bénéficiaires annuels": d["beneficiaires_annuels"],
        b["f_meta"]["kpi_cle"]: d["kpi_sectoriel_val"],
        "CAPEX plan d'impact (k€)": b["capex_tot"],
        "OPEX plan d'impact (k€/an)": b["opex_tot"],
    }])
    df_act = pd.DataFrame(d["actions_liste"]) if d["actions_liste"] else pd.DataFrame([{"Action": "Aucune action saisie"}])
    df_lex = pd.DataFrame([{"Concept / Référentiel": t, "Définition": dfn, "Point clé à retenir": ret} for t, dfn, ret in LEXIQUE_ESG])

    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df_synth.to_excel(writer, sheet_name="Synthese_Investisseur", index=False)
        pd.DataFrame(b["matrice_referentiels"]).to_excel(writer, sheet_name="5_Referentiels_Croises", index=False)
        pd.DataFrame(b["axes_5"]).to_excel(writer, sheet_name="5_Piliers_Impact", index=False)
        pd.DataFrame(b["rows_garanties"]).to_excel(writer, sheet_name="Garanties_DNSH_ESS", index=False)
        df_act.to_excel(writer, sheet_name="Plan_Actions_Impact", index=False)
        b["df_traj"].to_excel(writer, sheet_name="Trajectoire_Reporting", index=False)
        if b["suivi_actif"] and b["suivi_comparatif"]:
            pd.DataFrame(b["suivi_comparatif"]).to_excel(writer, sheet_name="Suivi_Post_Investissement", index=False)
        df_lex.to_excel(writer, sheet_name="Lexique_Methodologie", index=False)
    buf.seek(0)
    return buf.getvalue()


def build_tbi_esg_html(d: Dict[str, Any], b: Dict[str, Any]) -> str:
    nom = html.escape(d["nom_cible"])
    filiere = html.escape(d["filiere"])
    statut_j = html.escape(d["statut_juridique"])

    lignes_ref = []
    for r in b["matrice_referentiels"]:
        ref_nom = html.escape(r["Référentiel réglementaire / normatif"])
        ref_niv = html.escape(r["Score / Niveau atteint"])
        ref_lec = html.escape(r["Lecture analytique pour le comité"])
        lignes_ref.append(
            f"<tr><td><strong>{ref_nom}</strong></td><td><strong>{ref_niv}</strong></td><td>{ref_lec}</td></tr>"
        )
    rows_ref = "".join(lignes_ref)

    lignes_axes = []
    for ax in b["axes_5"]:
        p_nom = html.escape(ax["Pilier"])
        p_ind = html.escape(ax["Indicateurs clés"])
        p_evo = html.escape(ax["Évolution"])
        v_t0 = ax["T0 (/100)"]
        v_pr = ax["Projeté (/100)"]
        v_et = ax["Étalon 90+ (/100)"]
        lignes_axes.append(
            "<tr>"
            f"<td><strong>{p_nom}</strong><br><span class='muted'>{p_ind}</span></td>"
            f"<td>{v_t0:.1f}</td>"
            f"<td><strong>{v_pr:.1f}</strong> ({p_evo})</td>"
            f"<td>{v_et:.0f}</td>"
            "</tr>"
        )
    rows_axes = "".join(lignes_axes)

    lignes_conds = []
    for c in b["conditions_liste"]:
        tag = "[OK]" if c["validee"] else "[NON]"
        c_lib = html.escape(c["libelle"])
        c_det = html.escape(c["detail"])
        lignes_conds.append(f"<li><strong>{tag} {c_lib}</strong> — {c_det}</li>")
    conds_html = "".join(lignes_conds)

    synthese_html = html.escape(b["synthese_retenir"]).replace("\n", "<br>")
    avis_html = "<br><br>".join(html.escape(p).replace("\n", "<br>") for p in b["avis_retenu"].split("\n\n"))
    surtitre_hdr = html.escape(NOM_SOLUTION.upper())
    statut_hdr = html.escape(b["statut"])
    mention_ftr = html.escape(MENTION_IDENTITE)
    date_jour = date.today().isoformat()

    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><title>Rapport d'Impact ESG — {nom}</title>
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
      <div style="font-size:10px;color:#93c5fd;font-weight:700;text-transform:uppercase;">SÉRIE ARCHÉTYPE • {surtitre_hdr} — RAPPORT D'IMPACT MULTI-RÉFÉRENTIELS</div>
      <div style="font-size:18px;font-weight:800;margin:3px 0;">{nom}</div>
      <div style="color:#dbeafe;">{statut_j} • {filiere} • Ticket : {d['ticket_cdc_ke']:.0f} k€ / {d['besoin_total_ke']:.0f} k€</div>
    </div>
    <div style="text-align:right;">
      <div style="font-size:22px;font-weight:800;">{b['score_final']:.1f} / 100</div>
      <div>Équivalent B-Corp : {b['bcorp_eq']:.0f} / 200</div>
      <div style="font-weight:700;">Avis : {statut_hdr}</div>
    </div>
  </div>
  <div class="box" style="background:#eff6ff;border-color:#93c5fd;">
    <h2>À retenir — Synthèse exécutive d'impact</h2>
    <div>{synthese_html}</div>
  </div>
  <div class="box" style="background:#fff;">
    <h2>Lecture croisée sur les 5 référentiels (Taxonomie UE, CSRD/VSME, ISO 26000, B-Corp, ODD)</h2>
    <table><thead><tr><th>Référentiel</th><th>Niveau / Score</th><th>Analyse détaillée</th></tr></thead><tbody>{rows_ref}</tbody></table>
  </div>
  <div class="box" style="background:#fff;">
    <h2>Évaluation sur les 5 piliers pondérés (T0 vs Projeté vs Étalon 90+)</h2>
    <table><thead><tr><th>Pilier &amp; Indicateurs</th><th>T0 (/100)</th><th>Projeté (/100)</th><th>Étalon 90+</th></tr></thead><tbody>{rows_axes}</tbody></table>
  </div>
  <div class="box"><h2>4 Conditions cumulatives de validation extra-financière</h2><ul>{conds_html}</ul></div>
  <div class="box" style="background:#fff;"><h2>Note d'avis expert pour le comité</h2><div>{avis_html}</div></div>
  <div style="font-size:9.5px;color:#64748b;margin-top:10px;">{mention_ftr} — Généré le {date_jour}</div>
</body></html>"""


# =============================================================================
# INITIALISATION & BARRE LATÉRALE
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
        "Audit d'Impact & Plan d'Actions",
        "Portefeuille & Benchmark ESS",
        "Référentiel méthodologique & Lexique",
    ],
)

with st.sidebar.expander("Nouveau dossier d'impact ESG"):
    with st.form("form_new_esg"):
        new_nom = st.text_input("Nom de la structure", placeholder="Ex. SCIC Les Ateliers Solidaires")
        new_fil = st.selectbox("Filière ESS & Formation", options=list(FILIERES_LOT7.keys()))
        new_stat = st.selectbox("Statut juridique", options=STATUTS_JURIDIQUES, index=3)
        new_terr = st.text_input("Territoire d'implantation", value="Bretagne — Ille-et-Vilaine (35)")
        if st.form_submit_button("Créer le dossier") and new_nom.strip():
            nid = f"esg-{len(dossiers_all)+1}-{int(datetime.utcnow().timestamp())}"
            st.session_state.dossiers_esg.append(sanitize_dossier_esg({
                "id": nid,
                "nom_cible": new_nom.strip(),
                "filiere": new_fil,
                "statut_juridique": new_stat,
                "territoire": new_terr.strip() or "France entière",
            }, len(dossiers_all) + 1))
            st.session_state.active_esg_id = nid
            st.rerun()

with st.sidebar.expander("Lexique extra-financier & normes"):
    st.markdown(
        "- **Taxonomie UE & DNSH** : contribution durable sans nuire aux autres objectifs environnementaux.\n"
        "- **CSRD / VSME** : directive européenne de reporting durable et sa version simplifiée PME/ESS.\n"
        "- **ISO 26000** : norme internationale RSO (7 piliers incluant gouvernance, travail et ancrage local).\n"
        "- **B-Corp (/200)** : standard d'impact global (seuil de référence à **80/200**).\n"
        "- **ESUS** : agrément d'utilité sociale et d'encadrement des rémunérations.\n"
        "- **Pari-passu** : co-investissement public/privé aux mêmes conditions."
    )

st.sidebar.markdown("---")
st.sidebar.caption(MENTION_IDENTITE)


# =============================================================================
# VUE 3 : RÉFÉRENTIEL MÉTHODOLOGIQUE & LEXIQUE
# =============================================================================
if vue_active == "Référentiel méthodologique & Lexique":
    render_archetype_banner(
        "Référentiel méthodologique & Lexique extra-financier",
        "Articulation des référentiels internationaux (Taxonomie UE, CSRD/VSME, ISO 26000, ODD, B-Corp) et des critères ESS.",
    )

    st.subheader("1. Architecture d'évaluation extra-financière en 3 niveaux")
    st.markdown(
        "1. **Vérification des garanties fondamentales (Verrou à 59/100)** : respect des principes ESS/ESUS, absence de préjudice environnemental grave (*DNSH*), respect des droits sociaux fondamentaux et probité de la gouvernance.\n"
        "2. **Mesure pondérée par filière métier (Social, Territorial, Environnement, Gouvernance, Mesure)** : calibrage automatique des poids selon les 5 grandes filières d'investissement social et territorial.\n"
        "3. **Traduction multi-référentiels & Suivi post-investissement** : conversion simultanée du profil dans les grilles Taxonomie UE, CSRD/VSME, ISO 26000, ODD et B-Corp, assortie d'un suivi d'exécution pluriannuel (`N`, `N+1`, `N+2`)."
    )

    st.subheader("2. Pondération sectorielle des 5 piliers d'impact")
    rows_m = []
    for k_f, v_f in FILIERES_LOT7.items():
        pw = v_f["poids"]
        rows_m.append({
            "Filière d'investissement": k_f,
            "Social (%)": int(pw["social"] * 100),
            "Territorial (%)": int(pw["territorial"] * 100),
            "Environnement (%)": int(pw["env"] * 100),
            "Gouvernance (%)": int(pw["gouv"] * 100),
            "Mesure & Preuves (%)": int(pw["mesure"] * 100),
            "Indicateur phare contrôlé": v_f["kpi_cle"],
        })
    st.dataframe(pd.DataFrame(rows_m), use_container_width=True)

    st.subheader("3. Dictionnaire des normes et instruments financiers à impact")
    for terme, dfn, ret in LEXIQUE_ESG:
        st.markdown(f"**{terme}**  \n{dfn}  \n*{ret}*")
        st.markdown("---")


# =============================================================================
# VUE 2 : PORTEFEUILLE & BENCHMARK ESS
# =============================================================================
elif vue_active == "Portefeuille & Benchmark ESS":
    render_archetype_banner(
        f"{NOM_SOLUTION} — Portefeuille & Comparatif d'Impact",
        "Consolidation multi-dossiers : scores extra-financiers sur 100, équivalents B-Corp, alignement Taxonomie et tickets d'investissement.",
    )
    rows_pf = []
    for i, item in enumerate(st.session_state.dossiers_esg):
        ds = sanitize_dossier_esg(item, i + 1)
        ev = evaluer_dossier_esg(ds)
        rows_pf.append({
            "Structure": ds["nom_cible"],
            "Filière": ds["filiere"].split(" (")[0],
            "Statut": ds["statut_juridique"].split(" (")[0],
            "Ticket CDC (k€)": ds["ticket_cdc_ke"],
            "Bénéficiaires / an": ds["beneficiaires_annuels"],
            "Note ESG (/100)": ev["score_final"],
            "Éq. B-Corp (/200)": ev["bcorp_eq"],
            "Taxonomie / DNSH": ev["taxo_statut"].split(" (")[0],
            "Avis Comité": ev["statut"],
        })
    st.dataframe(pd.DataFrame(rows_pf), use_container_width=True)


# =============================================================================
# VUE 1 : AUDIT D'IMPACT & PLAN D'ACTIONS (4 ONGLETS)
# =============================================================================
else:
    idx_d = next((i for i, x in enumerate(st.session_state.dossiers_esg) if x["id"] == st.session_state.active_esg_id), 0)
    d = sanitize_dossier_esg(st.session_state.dossiers_esg[idx_d], idx_d + 1)
    st.session_state.dossiers_esg[idx_d] = d
    b_top = evaluer_dossier_esg(d)

    etat_prv = "Preuves vérifiées" if d["preuves_validees"] else "À auditer"
    sous_titre_d = (
        f"{d['statut_juridique']} • {d['filiere']} • {d['territoire']} • "
        f"Ticket : {d['ticket_cdc_ke']:.0f} k€ / {d['besoin_total_ke']:.0f} k€ ({etat_prv})"
    )
    render_archetype_banner(
        titre=d["nom_cible"],
        sous_titre=sous_titre_d,
        score=b_top["score_final"],
        bcorp_eq=b_top["bcorp_eq"],
        statut=b_top["statut"],
    )

    t1, t2, t3, t4 = st.tabs([
        "1. Profil ESS, Montage & Indicateurs T0",
        "2. Référentiels Croisés (Taxonomie, CSRD, ISO 26000, ODD, B-Corp)",
        "3. Plan d'Actions d'Impact (dont 0 € CAPEX)",
        "4. Synthèse Comité, Suivi Pluriannuel & Reporting",
    ])

    # -------------------------------------------------------------------------
    # ONGLET 1 : PROFIL, MONTAGE INVESTISSEUR & SOCLE D'IMPACT T0
    # -------------------------------------------------------------------------
    with t1:
        with st.expander("Note méthodologique — Qualification du montage et des indicateurs de départ", expanded=False):
            st.markdown(
                "- **À retenir sur le calibrage métier :** le choix de la filière ajuste automatiquement le poids des 5 piliers ainsi que l'indicateur d'impact sectoriel de référence.\n"
                "- **À retenir sur la passerelle environnementale :** si la structure a déjà fait l'objet d'un diagnostic sous **Archétype Vert**, vous pouvez injecter directement sa note sur 100 sans ressaisie.\n"
                "- **À retenir pour les structures sans rapport RSE :** un questionnaire de qualification terrain en bas de page permet d'estimer objectivement la maturité initiale."
            )

        c1, c2, c3 = st.columns([1.3, 1.1, 1.1])
        fils_keys = list(FILIERES_LOT7.keys())
        new_f = c1.selectbox("Filière d'intervention", fils_keys, index=fils_keys.index(d["filiere"]), key=f"e1_fil_{d['id']}")
        if new_f != d["filiere"]:
            d["filiere"] = new_f
            d["odd_retenus"] = list(FILIERES_LOT7[new_f]["odd_defaut"])
            st.rerun()

        d["statut_juridique"] = c2.selectbox("Statut juridique de la porteuse", STATUTS_JURIDIQUES, index=STATUTS_JURIDIQUES.index(d["statut_juridique"]), key=f"e1_st_{d['id']}")
        d["instrument_cdc"] = c3.selectbox("Outil d'intervention envisagé", INSTRUMENTS_CDC, index=INSTRUMENTS_CDC.index(d["instrument_cdc"]), key=f"e1_ins_{d['id']}")

        m1, m2, m3, m4 = st.columns([1.3, 0.7, 0.7, 0.9])
        d["territoire"] = m1.text_input("Territoire d'implantation (préciser QPV / ZRR / ruralité)", value=str(d["territoire"]), key=f"e1_ter_{d['id']}")
        d["ticket_cdc_ke"] = m2.number_input("Ticket envisagé (k€)", min_value=0.0, value=float(d["ticket_cdc_ke"]), step=50.0, key=f"e1_tk_{d['id']}")
        d["besoin_total_ke"] = m3.number_input("Besoin total projet (k€)", min_value=0.0, value=float(d["besoin_total_ke"]), step=50.0, key=f"e1_bt_{d['id']}")
        d["pari_passu_ok"] = m4.checkbox("Co-investissement pari-passu", value=bool(d["pari_passu_ok"]), key=f"e1_pp_{d['id']}")
        d["preuves_validees"] = m4.checkbox("Pièces & preuves vérifiées", value=bool(d["preuves_validees"]), key=f"e1_pv_{d['id']}")

        f_meta = FILIERES_LOT7[d["filiere"]]
        st.info(f"**Calibrage actif :** {f_meta['motif']}")

        st.markdown("---")
        st.markdown("#### Indicateurs quantitatifs et qualitatifs à l'état initial (T0)")
        col_s, col_t, col_eg = st.columns(3)
        with col_s:
            st.markdown("**1. Volet Social & Emploi**")
            d["etp_totaux"] = st.number_input("Effectif total actuel (ETP)", min_value=0.0, value=float(d["etp_totaux"]), step=2.0, key=f"e1_etp_{d['id']}")
            d["part_emplois_inclusifs_pct"] = st.slider("Part d'emplois en insertion / handicap / jeunes (%)", 0.0, 100.0, float(d["part_emplois_inclusifs_pct"]), 1.0, key=f"e1_inc_{d['id']}")
            d["beneficiaires_annuels"] = st.number_input("Nombre de bénéficiaires / apprenants / usagers par an", min_value=1, value=int(d["beneficiaires_annuels"]), step=20, key=f"e1_ben_{d['id']}")
            kpi_lbl = f"{f_meta['kpi_cle']} (cible réf. : {f_meta['kpi_cible']:.0f}%)"
            d["kpi_sectoriel_val"] = st.slider(kpi_lbl, 0.0, 100.0, float(d["kpi_sectoriel_val"]), 1.0, key=f"e1_kpi_{d['id']}")
            d["heures_formation_sal_an"] = st.number_input("Heures de formation / salarié / an", min_value=0.0, value=float(d["heures_formation_sal_an"]), step=2.0, key=f"e1_hf_{d['id']}")

        with col_t:
            st.markdown("**2. Volet Territorial & Gouvernance**")
            d["implantation_prioritaire_pct"] = st.slider("Activité en QPV, zone rurale fragile ou désert d'offre (%)", 0.0, 100.0, float(d["implantation_prioritaire_pct"]), 5.0, key=f"e1_qpv_{d['id']}")
            d["accessibilite_tarifaire_pct"] = st.slider("Accessibilité tarifaire / sociale pour les publics cibles (%)", 0.0, 100.0, float(d["accessibilite_tarifaire_pct"]), 5.0, key=f"e1_acc_{d['id']}")
            d["achats_locaux_ess_pct"] = st.slider("Part d'achats locaux, circuits courts ou fournisseurs ESS (%)", 0.0, 100.0, float(d["achats_locaux_ess_pct"]), 5.0, key=f"e1_ach_{d['id']}")
            d["part_femmes_codir_pct"] = st.slider("Part des femmes dans les instances dirigeantes (%)", 0.0, 100.0, float(d["part_femmes_codir_pct"]), 5.0, key=f"e1_fem_{d['id']}")
            d["ecart_salarial_ratio"] = st.number_input("Ratio d'équité salariale (salaire max / salaire min)", min_value=1.0, max_value=30.0, value=float(d["ecart_salarial_ratio"]), step=0.5, key=f"e1_rat_{d['id']}")

        with col_eg:
            st.markdown("**3. Volet Environnement, Gouvernance & Reporting**")
            d["utiliser_score_vert"] = st.checkbox("Reprendre directement le score d'Archétype Vert", value=bool(d["utiliser_score_vert"]), key=f"e1_uv_{d['id']}")
            if d["utiliser_score_vert"]:
                d["score_archetype_vert"] = st.slider("Note normative issue d'Archétype Vert (/100)", 0.0, 100.0, float(d["score_archetype_vert"]), 0.5, key=f"e1_sv_{d['id']}")
            else:
                d["env_sobriete_energie_score"] = st.slider("Maîtrise énergie & décarbonation (/100)", 0.0, 100.0, float(d["env_sobriete_energie_score"]), 2.0, key=f"e1_ene_{d['id']}")
                d["env_circularite_zan_score"] = st.slider("Économie circulaire, déchets & sobriété foncière ZAN (/100)", 0.0, 100.0, float(d["env_circularite_zan_score"]), 2.0, key=f"e1_zan_{d['id']}")
            d["maturite_gouvernance_pct"] = st.slider("Structuration des instances (CA/CS, parties prenantes) (%)", 0.0, 100.0, float(d["maturite_gouvernance_pct"]), 5.0, key=f"e1_mg_{d['id']}")
            d["maturite_reporting_pct"] = st.slider("Maturité actuelle du suivi d'indicateurs d'impact (%)", 0.0, 100.0, float(d["maturite_reporting_pct"]), 5.0, key=f"e1_mr_{d['id']}")
            d["source_donnees"] = st.text_input("Origine & traçabilité des données saisies", value=str(d["source_donnees"]), key=f"e1_src_{d['id']}")

        with st.expander("Qualification rapide par questionnaire (pour structures sans bilan RSE ou rapport d'impact formalisé)"):
            st.caption("Permet d'étalonner objectivement la gouvernance, l'ancrage et la maturité de suivi lors d'un entretien dirigeant.")
            qq1, qq2 = st.columns(2)
            with qq1:
                q_soc = st.selectbox(
                    "1. Formalisation du suivi des bénéficiaires / usagers :",
                    [
                        "Suivi empirique sans base structurée",
                        "Comptage annuel des volumes (entrées/sorties) sur tableur",
                        "Suivi qualitatif et quantitatif incluant le devenir à 6-12 mois",
                    ],
                    index=1,
                    key=f"e1_qs1_{d['id']}",
                )
                q_gou = st.selectbox(
                    "2. Association des parties prenantes (salariés, usagers, collectivités) :",
                    [
                        "Décisions concentrées sur le dirigeant uniquement",
                        "Instances statutaires régulières (CA / AG) avec information annuelle",
                        "Comité dédié ou collèges coopératifs associés aux orientations stratégiques",
                    ],
                    index=1,
                    key=f"e1_qg1_{d['id']}",
                )
            with qq2:
                q_env = st.selectbox(
                    "3. Pratiques environnementales dans l'exploitation quotidienne :",
                    [
                        "Aucune démarche formalisée à ce stade",
                        "Écogestes, tri réglementaire et vigilance sur les factures d'énergie",
                        "Politique active de réemploi, sobriété thermique et réhabilitation du bâti",
                    ],
                    index=1,
                    key=f"e1_qe1_{d['id']}",
                )
                q_terr = st.selectbox(
                    "4. Ancrage dans l'écosystème territorial :",
                    [
                        "Intervention isolée avec peu de partenariats locaux",
                        "Coopérations ponctuelles avec les acteurs publics et prescripteurs",
                        "Maillage territorial fort (collectivités, SIAE/ESS locales, achats de proximité)",
                    ],
                    index=2,
                    key=f"e1_qt1_{d['id']}",
                )

            if st.button("Appliquer la qualification issue de l'entretien aux curseurs", key=f"e1_bquest_{d['id']}"):
                d["maturite_reporting_pct"] = 30.0 if "empirique" in q_soc else (58.0 if "Comptage" in q_soc else 85.0)
                d["maturite_gouvernance_pct"] = 38.0 if "concentrées" in q_gou else (68.0 if "Instances" in q_gou else 88.0)
                if not d["utiliser_score_vert"]:
                    val_e = 40.0 if "Aucune" in q_env else (65.0 if "Écogestes" in q_env else 84.0)
                    d["env_sobriete_energie_score"] = val_e
                    d["env_circularite_zan_score"] = val_e + 4.0
                d["achats_locaux_ess_pct"] = 30.0 if "isolée" in q_terr else (55.0 if "ponctuelles" in q_terr else 78.0)
                d["source_donnees"] = "Qualification par questionnaire d'entretien dirigeant"
                d["preuves_validees"] = False
                st.rerun()

    # -------------------------------------------------------------------------
    # ONGLET 2 : GRILLE MULTI-RÉFÉRENTIELS & GARANTIES FONDAMENTALES
    # -------------------------------------------------------------------------
    with t2:
        st.subheader("1. Contrôle des 4 garanties fondamentales (Principes ESS, Taxonomie/DNSH & Éthique)")
        st.info(
            "**À retenir :** à l'image du plancher légal environnemental, toute non-conformité avérée sur l'une de ces "
            "quatre garanties fondamentales déclenche un *Red Flag* et **plafonne la note globale à 59/100**."
        )
        choix_gar = ["Conforme", "Partiel / À formaliser", "Non conforme"]
        for k_g, meta_g in CONTROLES_GARANTIES.items():
            gc1, gc2 = st.columns([2.4, 0.9])
            with gc1:
                st.markdown(f"**{meta_g['label']}**")
                st.caption(meta_g["desc"])
            with gc2:
                cur_g = str(d.get(k_g, "Conforme"))
                d[k_g] = st.selectbox("Statut vérifié", choix_gar, index=choix_gar.index(cur_g) if cur_g in choix_gar else 0, key=f"e2_g_{k_g}_{d['id']}")
            if d[k_g] != "Conforme":
                st.warning(f"**Point d'attention investisseur :** {meta_g['risque_ko']}")

        st.markdown("---")
        st.subheader("2. Sélection des Objectifs de Développement Durable (ODD) prioritaires")
        d["odd_retenus"] = st.multiselect(
            "ODD directement alimentés par l'activité principale (recommandé : 2 à 4 ODD mesurables) :",
            options=LISTE_ODD,
            default=[x for x in d["odd_retenus"] if x in LISTE_ODD],
            key=f"e2_odd_{d['id']}",
        )

        b_ref = evaluer_dossier_esg(d)
        st.markdown("---")
        st.subheader("3. Traduction automatique sur les 5 référentiels du cahier des charges")
        st.caption("Correspondance instantanée des données du dossier avec la Taxonomie européenne, la CSRD/VSME, l'ISO 26000, l'évaluation B-Corp et les ODD :")
        st.dataframe(pd.DataFrame(b_ref["matrice_referentiels"]), use_container_width=True)

    # -------------------------------------------------------------------------
    # ONGLET 3 : PLAN D'ACTIONS D'IMPACT (DONT 0 € CAPEX) & OBJECTIFS
    # -------------------------------------------------------------------------
    with t3:
        b_live = evaluer_dossier_esg(d)
        st.subheader("Progression du profil d'impact grâce au plan d'actions")
        p1, p2, p3, p4 = st.columns(4)
        p1.metric("Socle initial (T0)", f"{b_live['score_t0_brut']:.1f} / 100")
        p2.metric("Socle projeté avec actions", f"{b_live['score_proj_brut']:.1f} / 100", f"{b_live['score_proj_brut'] - b_live['score_t0_brut']:+.1f} pt")
        p3.metric("Budget CAPEX d'impact", f"{b_live['capex_tot']:.0f} k€")
        p4.metric("Coût / Économie OPEX", f"{b_live['opex_tot']:+.1f} k€/an")

        st.markdown("---")
        st.subheader("Ajouter un axe d'amélioration extra-financière au plan d'actions")
        sel_act_type = st.selectbox("Catégorie d'action :", options=ACTIONS_IMPACT_TYPES, key=f"e3_cat_{d['id']}")

        def_nom, def_cap, def_opx = "", 0.0, 0.0
        dsoc, dter, denv, dgou, dmes = 0.0, 0.0, 0.0, 0.0, 0.0
        def_ech = "6 mois"

        if "gouvernance, comité d'impact" in sel_act_type:
            def_nom = "Institution d'un Comité d'impact pluripartite & trame de reporting annuel VSME"
            dgou, dmes = 10.0, 16.0
        elif "Inclusion RH" in sel_act_type:
            def_nom = "Plan égalité F/H, accueil handicap/insertion & parcours certifiant interne"
            dsoc, dgou, dmes = 10.0, 4.0, 5.0
        elif "Charte achats responsables" in sel_act_type:
            def_nom = "Charte d'achats locaux/ESS (clauses sociales & réemploi fournisseurs)"
            dter, denv, dsoc = 9.0, 5.0, 3.0
        elif "offre accessible aux publics fragiles" in sel_act_type:
            def_nom = "Ouverture de places / tarifs solidaires dédiés aux publics fragiles (QPV / ZRR)"
            def_opx = 12.0
            dsoc, dter = 11.0, 10.0
            def_ech = "12 mois"
        elif "Taxonomie UE / DNSH" in sel_act_type:
            def_nom = "Mise en conformité énergétique & circulaire DNSH (sobriété & rénovation ciblée)"
            def_cap, def_opx = 45.0, -4.0
            denv, dmes = 14.0, 4.0
            def_ech = "12 à 18 mois"
        elif "Outillage SI" in sel_act_type:
            def_nom = "Déploiement d'un CRM de suivi longitudinal des bénéficiaires à 6 et 12 mois"
            def_cap, def_opx = 15.0, 3.0
            dsoc, dmes = 4.0, 18.0
            def_ech = "9 mois"

        with st.form(f"e3_form_{d['id']}"):
            st.caption("Valeurs pré-calibrées modifiables librement (les actions organisationnelles à 0 € de CAPEX valorisent pleinement la structuration interne) :")
            fa_nom = st.text_input("Intitulé précis de l'action", value=def_nom)
            fc1, fc2, fc3 = st.columns(3)
            fa_cap = fc1.number_input("Investissement CAPEX (k€)", min_value=0.0, value=float(def_cap), step=5.0)
            fa_opx = fc2.number_input("Variation OPEX (k€/an, '-' = économie)", value=float(def_opx), step=2.0)
            fa_ech = fc3.text_input("Échéance cible de mise en œuvre", value=def_ech)

            fg1, fg2, fg3, fg4, fg5 = st.columns(5)
            fa_gs = fg1.slider("Gain Social (pt)", 0.0, 20.0, float(dsoc), 1.0)
            fa_gt = fg2.slider("Gain Territorial (pt)", 0.0, 20.0, float(dter), 1.0)
            fa_ge = fg3.slider("Gain Environnement (pt)", 0.0, 20.0, float(denv), 1.0)
            fa_gg = fg4.slider("Gain Gouvernance (pt)", 0.0, 20.0, float(dgou), 1.0)
            fa_gm = fg5.slider("Gain Reporting (pt)", 0.0, 25.0, float(dmes), 1.0)

            if st.form_submit_button("Ajouter cette action au plan d'amélioration"):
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
            st.markdown("#### Plan d'actions d'impact retenu")
            st.dataframe(pd.DataFrame(d["actions_liste"]), use_container_width=True)
            ba1, ba2 = st.columns([1, 3])
            if ba1.button("Retirer la dernière action", key=f"e3_del1_{d['id']}"):
                d["actions_liste"].pop()
                st.rerun()
            if ba2.button("Réinitialiser le plan d'actions", key=f"e3_delall_{d['id']}"):
                d["actions_liste"] = []
                st.rerun()

        st.markdown("---")
        ca1, ca2 = st.columns(2)
        d["horizon_ans"] = ca1.number_input("Horizon du plan d'impact (années)", 2, 10, int(d["horizon_ans"]), 1, key=f"e3_hor_{d['id']}")
        d["cible_score_direction"] = ca2.slider("Score cible affiché par la direction à cet horizon (/100 — test anti impact-washing)", 40.0, 98.0, float(d["cible_score_direction"]), 1.0, key=f"e3_cib_{d['id']}")

    # -------------------------------------------------------------------------
    # ONGLET 4 : SYNTHÈSE COMITÉ, SUIVI PLURIANNUEL & LIVRABLES OUVERTS
    # -------------------------------------------------------------------------
    with t4:
        b = evaluer_dossier_esg(d)

        with st.expander("Suivi post-investissement pluriannuel (Réalisé N / N+1 / N+2 vs Trajectoire cible)", expanded=bool(d.get("suivi_actif", False))):
            d["suivi_actif"] = st.checkbox(
                "Activer le suivi annuel post-investissement (reporting comité stratégique)",
                value=bool(d.get("suivi_actif", False)),
                key=f"e4_sact_{d['id']}",
            )
            if d["suivi_actif"]:
                for j in range(3):
                    rs = d["suivi_3ans"][j]
                    ex_lbl = rs["Exercice"]
                    sc1, sc2, sc3 = st.columns([1.2, 1.2, 1.2])
                    rs["actif"] = sc1.checkbox(ex_lbl, value=bool(rs["actif"]), key=f"e4_sa_{j}_{d['id']}")
                    rs["score_constate"] = sc2.number_input(f"Score ESG constaté {ex_lbl} (/100)", 0.0, 100.0, float(rs["score_constate"]), 1.0, key=f"e4_ss_{j}_{d['id']}")
                    rs["beneficiaires"] = sc3.number_input(f"Bénéficiaires constatés {ex_lbl}", 0, 500000, int(rs["beneficiaires"]), 20, key=f"e4_sb_{j}_{d['id']}")
                b = evaluer_dossier_esg(d)
                if b["suivi_comparatif"]:
                    st.dataframe(pd.DataFrame(b["suivi_comparatif"]), use_container_width=True)

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Note globale ESG", f"{b['score_final']:.1f} / 100", f"{b['ecart_seuil']:+.1f} pt vs seuil 65")
        k2.metric("Équivalent B-Corp", f"{b['bcorp_eq']:.0f} / 200", "Seuil réf. : 80 / 200")
        k3.metric("Orientation Comité", b["statut"].split(" (")[0])
        k4.metric("Bénéficiaires / ETP inclusifs", f"{d['beneficiaires_annuels']} / an", f"{d['part_emplois_inclusifs_pct']:.0f} % ETP inclusifs")

        st.success("**À retenir — Synthèse exécutive d'impact :**\n\n" + b["synthese_retenir"])

        if b["plafond_actif"]:
            st.error("Plafonnement actif (59/100 max) : au moins une garantie fondamentale (ESS, DNSH, Égalité ou Gouvernance) est au statut 'Non conforme' dans l'onglet 2.")
        else:
            st.info(f"**Décomposition méthodologique de la note :** {b['explication_note']}")

        st.markdown("---")
        st.subheader("Profil sur les 5 piliers d'impact (État initial T0 -> Projeté face à l'Étalon 90+)")
        et_nom = b["f_meta"]["etalon_nom"]
        et_dsc = b["f_meta"]["etalon_desc"]
        st.caption(f"Référentiel Étalon de la filière : **{et_nom}** — {et_dsc}")

        ax_l, ax_r = st.columns([1.05, 1.15])
        with ax_l:
            for ax in b["axes_5"]:
                pilier_lbl = ax["Pilier"]
                v0 = ax["T0 (/100)"]
                vp = ax["Projeté (/100)"]
                ve = ax["Étalon 90+ (/100)"]
                ev_str = ax["Évolution"]
                st.markdown(
                    f"**{pilier_lbl}**  \n"
                    f"État T0 : `{v0:.0f}/100` → **Projeté : `{vp:.0f}/100`** ({ev_str}) • *Étalon : `{ve:.0f}/100`*"
                )
                st.progress(int(min(100, max(0, round(vp)))))
        with ax_r:
            st.dataframe(pd.DataFrame(b["axes_5"]), use_container_width=True)

        st.markdown("---")
        df_t_idx = b["df_traj"].set_index("Période")
        g1, g2 = st.columns(2)
        with g1:
            st.subheader("Trajectoire du Score ESG (/100)")
            st.line_chart(df_t_idx[["Score ESG avec plan (/100)", "Seuil investisseur 65 (/100)", "Ambition affichée (/100)", "Étalon sectoriel (/100)"]])
        with g2:
            st.subheader("Projection des bénéficiaires annuels accompagnés")
            st.line_chart(df_t_idx[["Bénéficiaires annuels estimés"]])

        st.markdown("---")
        st.subheader("Conditions cumulatives de validation, Red Flags & Vigilances")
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
        st.subheader("Conclusions modifiables & Livrables (Tableur ouvert Excel & Rapport A4)")
        if not str(d.get("diagnostic_editable") or "").strip():
            d["diagnostic_editable"] = b["diag_defaut"]
        if st.button("Actualiser l'analyse multi-référentiels", key=f"e4_rg_d_{d['id']}"):
            d["diagnostic_editable"] = b["diag_defaut"]
            st.rerun()
        d["diagnostic_editable"] = st.text_area("1. Revue de la performance extra-financière", value=str(d["diagnostic_editable"]), height=130, key=f"e4_ta_d_{d['id']}")

        if not str(d.get("plan_editable") or "").strip():
            d["plan_editable"] = b["plan_defaut"]
        if st.button("Actualiser les recommandations & clauses d'impact", key=f"e4_rg_p_{d['id']}"):
            d["plan_editable"] = b["plan_defaut"]
            st.rerun()
        d["plan_editable"] = st.text_area("2. Recommandations, clauses d'impact & suivi", value=str(d["plan_editable"]), height=115, key=f"e4_ta_p_{d['id']}")

        b_fin = evaluer_dossier_esg(d)
        if not str(d.get("avis_editable") or "").strip():
            d["avis_editable"] = b_fin["avis_defaut"]
        if st.button("Actualiser la note d'avis complète", key=f"e4_rg_a_{d['id']}"):
            d["avis_editable"] = b_fin["avis_defaut"]
            st.rerun()
        d["avis_editable"] = st.text_area("3. Note d'avis expert en amont du comité", value=str(d["avis_editable"]), height=190, key=f"e4_ta_a_{d['id']}")

        b_exp = evaluer_dossier_esg(d)
        slug = d["nom_cible"].lower().replace(" ", "_")
        ex1, ex2, ex3, ex4 = st.columns(4)
        ex1.download_button("Télécharger l'avis (.md)", data=b_exp["avis_retenu"].encode("utf-8"), file_name=f"avis_esg_{slug}.md", mime="text/markdown")
        ex2.download_button("Tableur ouvert Reporting (.xlsx)", data=build_excel_esg(d, b_exp), file_name=f"archetype_esg_{slug}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        ex3.download_button("Rapport imprimable A4 (.html)", data=build_tbi_esg_html(d, b_exp).encode("utf-8"), file_name=f"TBI_ESG_{slug}.html", mime="text/html")
        if ex4.button("Sauvegarder dans Supabase", key=f"e4_sb_{d['id']}"):
            if save_esg_to_supabase(sb_client, d, b_exp):
                st.success("Dossier enregistré dans Supabase (archetype_esg).")
            else:
                st.warning("Supabase non configuré ou table absente : conservé en session locale.")
