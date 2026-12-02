"""
NAMI - Script d'import des données dans la base PostgreSQL/PostGIS (C4).

Alimente les tables du modèle physique (sql/init_schema.sql) à partir des
fichiers produits par la collecte (C1) et l'agrégation (C3) :

    cyclones     data/raw/cyclones_cleaned.csv             -> cyclone, position_cyclone
    previsions   data/aggregated/nami_dataset_run*.parquet -> run_prevision, echeance_prevision,
                                                              prevision_commune
    communiques  data/raw/prefecture_communiques_raw_*.json -> communique, mentionner

Le référentiel (communes, refuges, routes, organismes) est chargé par sql/seed_data.sql.

Principes :
- idempotence : chaque ligne est insérée avec ON CONFLICT ... DO UPDATE, le script
  peut être relancé sans créer de doublons ;
- une transaction par domaine (un run de prévision est inséré en entier ou pas du
  tout : cardinalités minimales 1 de CONTENIR et PREVOIR, voir docs/merise/MLD.md) ;
- les lignes invalides sont écartées avant insertion et comptées dans le journal.

Usage :
    uv run python -m src.database.nami_importer                  # les 3 domaines
    uv run python -m src.database.nami_importer --only cyclones
    uv run python -m src.database.nami_importer --only previsions --run 2026113000
"""

import argparse
import json
import logging
import os
import re
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine

from src.aggregation.nami_aggregator import MOTS_CLES_METEO, normaliser_texte

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - [%(levelname)s] - %(name)s - %(message)s",
)
logger = logging.getLogger("NamiImporter")

RAW_DIR = Path("data/raw")
AGGREGATED_DIR = Path("data/aggregated")
DOMAINES = ("cyclones", "previsions", "communiques")

# Tailles maximales des colonnes VARCHAR du MPD
TAILLE_TITRE = 300
TAILLE_URL = 500

# Écart d'arrondi toléré sur les pourcentages avant écrêtage dans [0, 100]
COLONNES_POURCENTAGE = ["humidite_moy_pct", "nebulosite_moy_pct"]
TOLERANCE_POURCENTAGE = 0.5


# --- Requêtes d'insertion (upsert) ---------------------------------------------
SQL_CYCLONE = text("""
    INSERT INTO cyclone (cyclone_id, nom_cyclone)
    VALUES (:cyclone_id, :nom_cyclone)
    ON CONFLICT (cyclone_id) DO UPDATE SET nom_cyclone = EXCLUDED.nom_cyclone
""")

SQL_POSITION = text("""
    INSERT INTO position_cyclone (cyclone_id, date_observation, type_systeme, latitude,
                                  longitude, vent_max_kt, rafales_kt, pression_hpa)
    VALUES (:cyclone_id, :date_observation, :type_systeme, :latitude,
            :longitude, :vent_max_kt, :rafales_kt, :pression_hpa)
    ON CONFLICT (cyclone_id, date_observation) DO UPDATE SET
        type_systeme = EXCLUDED.type_systeme,
        latitude     = EXCLUDED.latitude,
        longitude    = EXCLUDED.longitude,
        vent_max_kt  = EXCLUDED.vent_max_kt,
        rafales_kt   = EXCLUDED.rafales_kt,
        pression_hpa = EXCLUDED.pression_hpa
""")

SQL_RUN = text("""
    INSERT INTO run_prevision (run_id, date_run_utc)
    VALUES (:run_id, :date_run_utc)
    ON CONFLICT (run_id) DO UPDATE SET date_run_utc = EXCLUDED.date_run_utc,
                                       date_collecte = now()
""")

COLONNES_ECHEANCE = [
    "ile_temperature_moy_c", "ile_rafale_max_kmh", "ile_pluie_cumul_max_mm",
    "ile_pression_min_hpa", "depression_latitude", "depression_longitude",
    "depression_pression_hpa",
]
SQL_ECHEANCE = text(f"""
    INSERT INTO echeance_prevision (run_id, echeance_h, prevision_utc, {", ".join(COLONNES_ECHEANCE)})
    VALUES (:run_id, :echeance_h, :prevision_utc, {", ".join(":" + c for c in COLONNES_ECHEANCE)})
    ON CONFLICT (run_id, echeance_h) DO UPDATE SET
        prevision_utc = EXCLUDED.prevision_utc,
        {", ".join(f"{c} = EXCLUDED.{c}" for c in COLONNES_ECHEANCE)}
""")

COLONNES_PREVISION = [
    "nb_points_grille", "temperature_moy_c", "humidite_moy_pct", "vent_moy_kmh",
    "vent_direction_deg", "rafale_max_kmh", "pression_min_hpa", "nebulosite_moy_pct",
    "pluie_cumul_mm", "pluie_intervalle_mm",
]
SQL_PREVISION = text(f"""
    INSERT INTO prevision_commune (run_id, echeance_h, insee_code, {", ".join(COLONNES_PREVISION)})
    VALUES (:run_id, :echeance_h, :insee_code, {", ".join(":" + c for c in COLONNES_PREVISION)})
    ON CONFLICT (run_id, echeance_h, insee_code) DO UPDATE SET
        {", ".join(f"{c} = EXCLUDED.{c}" for c in COLONNES_PREVISION)}
""")

SQL_COMMUNIQUE = text("""
    INSERT INTO communique (url, titre, date_publication, contenu, est_meteo)
    VALUES (:url, :titre, :date_publication, :contenu, :est_meteo)
    ON CONFLICT (url) DO UPDATE SET
        titre            = EXCLUDED.titre,
        date_publication = EXCLUDED.date_publication,
        contenu          = COALESCE(EXCLUDED.contenu, communique.contenu),
        est_meteo        = EXCLUDED.est_meteo,
        date_collecte    = now()
    RETURNING communique_id
""")

SQL_MENTION = text("""
    INSERT INTO mentionner (communique_id, insee_code)
    VALUES (:communique_id, :insee_code)
    ON CONFLICT DO NOTHING
""")


# --- Fonctions utilitaires ------------------------------------------------------
def en_enregistrements(df: pd.DataFrame) -> list[dict]:
    """DataFrame -> liste de dictionnaires, valeurs manquantes converties en NULL."""
    return df.astype(object).where(df.notna(), None).to_dict("records")


def journaliser_rejets(domaine: str, lues: int, rejets: dict) -> None:
    for motif, nombre in rejets.items():
        if nombre:
            logger.warning(f"[{domaine}] {int(nombre)} ligne(s) écartée(s) : {motif}")
    logger.info(f"[{domaine}] {lues} ligne(s) lue(s), {lues - int(sum(rejets.values()))} retenue(s)")


class NamiImporter:
    """Charge les fichiers de la collecte et de l'agrégation dans la base NAMI."""

    def __init__(self, engine: Engine | None = None):
        if engine is None:
            db_url = os.getenv("DATABASE_URL")
            if not db_url:
                raise EnvironmentError("Variable DATABASE_URL absente : renseignez-la dans le fichier .env")
            engine = create_engine(db_url)
        self.engine = engine

    # --- Cyclones (Source 2) --------------------------------------------------
    def preparer_cyclones(self, fichier: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
        df = pd.read_csv(fichier)
        lues = len(df)
        df["date_observation"] = pd.to_datetime(df["date"], errors="coerce").dt.tz_localize("UTC")

        sans_cle = df[["cyclone_id", "date_observation"]].isna().any(axis=1)
        df = df[~sans_cle]
        coords_invalides = ~(df["lat"].between(-90, 90) & df["lon"].between(-180, 180))
        df = df[~coords_invalides]
        doublons = df.duplicated(["cyclone_id", "date_observation"], keep="last")
        df = df[~doublons]
        journaliser_rejets("cyclones", lues, {
            "identifiant ou date manquant": sans_cle.sum(),
            "coordonnées hors bornes": coords_invalides.sum(),
            "doublon (cyclone, date)": doublons.sum(),
        })

        # Un cyclone garde le dernier nom renseigné (règle de gestion : un nom par cyclone)
        cyclones = (
            df.sort_values("date_observation")
            .groupby("cyclone_id", as_index=False)["nom_cyc"].last()
            .rename(columns={"nom_cyc": "nom_cyclone"})
        )
        positions = df.rename(columns={
            "typa": "type_systeme", "lat": "latitude", "lon": "longitude",
            "max_wind": "vent_max_kt", "gusts": "rafales_kt", "pressure": "pression_hpa",
        })[["cyclone_id", "date_observation", "type_systeme", "latitude", "longitude",
            "vent_max_kt", "rafales_kt", "pression_hpa"]]
        return cyclones, positions

    def importer_cyclones(self, fichier: Path = RAW_DIR / "cyclones_cleaned.csv") -> None:
        logger.info(f"Import des cyclones depuis {fichier}")
        cyclones, positions = self.preparer_cyclones(fichier)
        with self.engine.begin() as conn:
            conn.execute(SQL_CYCLONE, en_enregistrements(cyclones))
            conn.execute(SQL_POSITION, en_enregistrements(positions))
        logger.info(f"[cyclones] {len(cyclones)} cyclone(s), {len(positions)} position(s) en base")

    # --- Prévisions AROME-OM (Sources 1 et 5, jeu agrégé C3) ----------------------
    @staticmethod
    def fichier_run(run: int | None) -> Path:
        if run is not None:
            fichier = AGGREGATED_DIR / f"nami_dataset_run{run}.parquet"
            if not fichier.exists():
                raise FileNotFoundError(f"{fichier} introuvable : lancez d'abord l'agrégation de ce run")
            return fichier
        fichiers = sorted(AGGREGATED_DIR.glob("nami_dataset_run*.parquet"))
        if not fichiers:
            raise FileNotFoundError(f"Aucun jeu agrégé dans {AGGREGATED_DIR}")
        return fichiers[-1]

    def preparer_previsions(self, fichier: Path, communes_connues: set[str]) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
        df = pd.read_parquet(fichier)
        lues = len(df)
        if df["run_id"].nunique() != 1:
            raise ValueError(f"{fichier} contient plusieurs runs : un fichier = un run attendu")

        df["run_id"] = df["run_id"].astype(str)
        commune_inconnue = ~df["insee_code"].isin(communes_connues)
        df = df[~commune_inconnue]
        echeance_invalide = ~(df["echeance_h"].between(3, 48) & (df["echeance_h"] % 3 == 0))
        df = df[~echeance_invalide]
        sans_points = ~(df["nb_points_grille"] > 0)
        df = df[~sans_points].copy()
        # Pourcentages : les moyennes du GRIB dépassent parfois 100 % de quelques
        # centièmes (arrondi). On ramène ces écarts dans [0, 100] ; au-delà de la
        # tolérance la ligne est rejetée (la contrainte CHECK la refuserait).
        hors_bornes = pd.Series(False, index=df.index)
        for colonne in COLONNES_POURCENTAGE:
            valeurs = df[colonne]
            hors_bornes |= (valeurs < -TOLERANCE_POURCENTAGE) | (valeurs > 100 + TOLERANCE_POURCENTAGE)
            df[colonne] = valeurs.clip(0, 100)
        df = df[~hors_bornes]
        journaliser_rejets("previsions", lues, {
            "commune absente du référentiel": commune_inconnue.sum(),
            "échéance hors 3..48 h par pas de 3 h": echeance_invalide.sum(),
            "aucun point de grille": sans_points.sum(),
            "pourcentage hors [0, 100]": hors_bornes.sum(),
        })
        if df.empty:
            raise ValueError(f"Aucune prévision valide dans {fichier}")

        # Horodatages du parquet en UTC naïf -> TIMESTAMPTZ
        df["run_utc"] = df["run_utc"].dt.tz_localize("UTC")
        df["prevision_utc"] = df["prevision_utc"].dt.tz_localize("UTC")

        run = {"run_id": df["run_id"].iloc[0], "date_run_utc": df["run_utc"].iloc[0].to_pydatetime()}
        # Les colonnes « île » et « dépression » sont identiques pour toutes les communes
        # d'une même échéance : elles remontent dans ECHEANCE_PREVISION (3e forme normale)
        echeances = (
            df.groupby(["run_id", "echeance_h"], as_index=False)
            [["prevision_utc", *COLONNES_ECHEANCE]].first()
        )
        previsions = df[["run_id", "echeance_h", "insee_code", *COLONNES_PREVISION]]
        return run, echeances, previsions

    def importer_previsions(self, run: int | None = None) -> None:
        fichier = self.fichier_run(run)
        logger.info(f"Import des prévisions depuis {fichier}")
        with self.engine.begin() as conn:  # un run complet ou rien
            communes = set(conn.execute(text("SELECT insee_code FROM commune")).scalars())
            run_info, echeances, previsions = self.preparer_previsions(fichier, communes)
            conn.execute(SQL_RUN, run_info)
            conn.execute(SQL_ECHEANCE, en_enregistrements(echeances))
            conn.execute(SQL_PREVISION, en_enregistrements(previsions))
        logger.info(
            f"[previsions] run {run_info['run_id']} : {len(echeances)} échéance(s), "
            f"{len(previsions)} prévision(s) par commune en base"
        )

    # --- Communiqués de la Préfecture (Source 3) ---------------------------------
    @staticmethod
    def lire_communiques(fichiers: list[Path]) -> tuple[pd.DataFrame, int]:
        lignes, ignorees = [], 0
        for fichier in fichiers:
            with open(fichier, encoding="utf-8") as f:
                extraction = json.load(f)
            if extraction.get("status") not in ("ok", "partial"):
                ignorees += 1
                continue
            for item in extraction["communiques"]:
                lignes.append({**item, "extraction_timestamp": extraction["extraction_timestamp"]})
        colonnes = ["title", "url", "date_publication", "content", "extraction_timestamp"]
        return pd.DataFrame(lignes, columns=colonnes), ignorees

    def preparer_communiques(self, fichiers: list[Path]) -> pd.DataFrame:
        df, ignorees = self.lire_communiques(fichiers)
        if ignorees:
            logger.warning(f"[communiques] {ignorees} extraction(s) en échec ignorée(s)")
        lues = len(df)

        incomplets = df[["title", "url"]].isna().any(axis=1)
        df = df[~incomplets].copy()
        url_trop_longue = df["url"].str.len() > TAILLE_URL
        df = df[~url_trop_longue]
        # Un même communiqué apparaît dans plusieurs extractions : on garde la plus récente,
        # sauf si elle n'a pas de texte (erreur réseau) et qu'une plus ancienne en a un
        df["a_contenu"] = df["content"].notna()
        df = df.sort_values(["a_contenu", "extraction_timestamp"])
        doublons = df.duplicated("url", keep="last")
        df = df[~doublons]
        journaliser_rejets("communiques", lues, {
            "titre ou URL manquant": incomplets.sum(),
            f"URL de plus de {TAILLE_URL} caractères": url_trop_longue.sum(),
            "doublon (même URL)": doublons.sum(),
        })

        df["date_publication"] = pd.to_datetime(df["date_publication"], errors="coerce").dt.date
        df["titre"] = df["title"].str.slice(0, TAILLE_TITRE)
        texte = df["title"].fillna("") + " " + df["content"].fillna("")
        df["est_meteo"] = texte.map(normaliser_texte).str.contains(MOTS_CLES_METEO)
        df["texte_casse"] = texte.map(lambda t: normaliser_texte(t, minuscules=False))
        return df.rename(columns={"content": "contenu"})

    @staticmethod
    def communes_mentionnees(texte_casse: str, motifs: dict[str, re.Pattern]) -> list[str]:
        """Comparaison sensible à la casse : « le port » (nom commun) n'est pas « Le Port »."""
        return [insee for insee, motif in motifs.items() if motif.search(texte_casse)]

    def importer_communiques(self) -> None:
        fichiers = sorted(RAW_DIR.glob("prefecture_communiques_raw_*.json"))
        if not fichiers:
            raise FileNotFoundError(f"Aucune extraction de communiqués dans {RAW_DIR}")
        logger.info(f"Import des communiqués depuis {len(fichiers)} fichier(s) JSON")
        df = self.preparer_communiques(fichiers)

        nb_mentions = 0
        with self.engine.begin() as conn:
            communes = conn.execute(text("SELECT insee_code, nom_commune FROM commune")).all()
            motifs = {
                insee: re.compile(rf"\b{re.escape(normaliser_texte(nom, minuscules=False))}\b")
                for insee, nom in communes
            }
            for ligne in en_enregistrements(df):
                communique_id = conn.execute(SQL_COMMUNIQUE, ligne).scalar_one()
                mentions = self.communes_mentionnees(ligne["texte_casse"], motifs)
                if mentions:
                    conn.execute(SQL_MENTION, [
                        {"communique_id": communique_id, "insee_code": insee} for insee in mentions
                    ])
                    nb_mentions += len(mentions)
        logger.info(
            f"[communiques] {len(df)} communiqué(s) dont {int(df['est_meteo'].sum())} lié(s) à la météo, "
            f"{nb_mentions} mention(s) de commune"
        )

    # --- Point d'entrée -----------------------------------------------------------
    def run(self, domaines: tuple[str, ...] = DOMAINES, run: int | None = None) -> None:
        if "cyclones" in domaines:
            self.importer_cyclones()
        if "previsions" in domaines:
            self.importer_previsions(run)
        if "communiques" in domaines:
            self.importer_communiques()
        logger.info("Import terminé.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Import des données NAMI dans PostgreSQL/PostGIS")
    parser.add_argument("--only", choices=DOMAINES, action="append",
                        help="domaine à importer (répétable) ; par défaut les trois")
    parser.add_argument("--run", type=int, help="run AROME-OM à importer (AAAAMMJJHH) ; par défaut le plus récent")
    args = parser.parse_args()
    try:
        NamiImporter().run(tuple(args.only or DOMAINES), args.run)
    except Exception as err:  # noqa: BLE001
        logger.critical(f"Échec de l'import : {err}")
        sys.exit(1)
