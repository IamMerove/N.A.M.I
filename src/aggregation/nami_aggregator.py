"""Agrégation des 5 sources NAMI en un jeu de données unique (compétence C3).

Granularité du jeu final : une ligne = une commune de La Réunion x une échéance
de prévision du run AROME-OM retenu (24 communes x 16 échéances = 384 lignes).

Apport de chaque source :
    S1 API Météo-France (Parquet AROME-OM) -> météo prévue au voisinage de la commune
    S2 Fichier CSV cyclones 1987-2026      -> climatologie cyclonique du mois de la prévision
    S3 Scraping Préfecture                 -> communiqués liés à la météo (30 derniers jours)
    S4 Base PostgreSQL/PostGIS             -> référentiel des communes, refuges, routes à risque
    S5 Big data Spark                      -> contexte à l'échelle de l'île et du bassin

Pour chaque source : lecture, suppression des entrées corrompues, homogénéisation
des formats (noms de colonnes, unités, dates UTC), puis jointure sur des clés
communes (code INSEE, échéance, mois). Un rapport qualité JSON trace les lignes
lues, rejetées (avec le motif) et retenues.

Lancement (depuis la racine du projet) :
    uv run python src/aggregation/nami_aggregator.py              # dernier run disponible
    uv run python src/aggregation/nami_aggregator.py --run 2026113000
"""

import argparse
import json
import logging
import re
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.dataset as ds

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("NamiAggregator")

# --- Emplacements -------------------------------------------------------------
RAW_DIR = Path("data/raw")
BIGDATA_DIR = RAW_DIR / "bigdata"
METEO_DIR = Path("data/processed/meteo")
REFERENCE_DIR = Path("data/reference")
OUTPUT_DIR = Path("data/aggregated")

# --- Paramètres métier --------------------------------------------------------
REUNION_CENTRE = (-21.115, 55.536)  # (lat, lon) centre approximatif de l'île
REUNION_BBOX = {"lat_min": -21.40, "lat_max": -20.87, "lon_min": 55.21, "lon_max": 55.84}
RAYON_COMMUNE_KM = 5.0        # points de grille AROME rattachés à une commune
RAYON_CYCLONE_KM = 300.0      # un cyclone est « proche » s'il passe à moins de 300 km
FENETRE_COMMUNIQUES_JOURS = 30
NOEUD_EN_KMH = 1.852          # les vents du fichier cyclones sont en nœuds
DECALAGE_REUNION = timedelta(hours=4)  # heure de La Réunion = UTC+4, sans heure d'été

# Bornes physiques plausibles (mêmes conventions que grib_parser.py)
BORNES_METEO = {
    "temperature_c": (-10, 50),
    "humidite_pct": (0, 100.5),
    "vent_kmh": (0, 400),
    "rafale_max_kmh": (0, 450),
    "pression_hpa": (850, 1090),
    "precipitation_cumul_mm": (0, 2000),
    "nebulosite_pct": (0, 100.5),
}

# Les tracés des routes sont en base, mais pas encore les contours des communes :
# rattachement explicite de chaque axe aux communes qu'il traverse.
ROUTES_COMMUNES = {
    "RN1 Route du Littoral": ["Saint-Denis", "La Possession"],
    "RD48 Route de Salazie": ["Saint-André", "Salazie"],
    "RN5 Route de Cilaos": ["Saint-Louis", "Cilaos"],
    "RN3 Route des Plaines": ["Le Tampon", "La Plaine-des-Palmistes", "Saint-Benoît"],
}
ORDRE_RISQUE = {"FAIBLE": 1, "MOYEN": 2, "ELEVE": 3}

# Détection des communiqués liés à la météo (texte sans accents, en minuscules)
MOTS_CLES_METEO = re.compile(
    r"\b(?:cyclon\w*|depression tropicale|vigilance\w*|alerte\w*|pluies?|pluvi\w*|orages?"
    r"|vents? forts?|rafales?|houle\w*|inondation\w*|crues?|secheresse\w*|eboulement\w*"
    r"|intemperie\w*|meteo\w*)\b"
)

COLONNES_SORTIE = [
    # Identification
    "run_id", "insee_code", "nom_commune", "latitude_commune", "longitude_commune",
    "echeance_h", "run_utc", "prevision_utc", "prevision_locale", "mois",
    # S1 - météo prévue sur la commune
    "nb_points_grille", "temperature_moy_c", "humidite_moy_pct", "vent_moy_kmh",
    "vent_direction_deg", "rafale_max_kmh", "pression_min_hpa", "nebulosite_moy_pct",
    "pluie_cumul_mm", "pluie_intervalle_mm",
    # S5 - contexte île / bassin (Spark)
    "ile_temperature_moy_c", "ile_rafale_max_kmh", "ile_pluie_cumul_max_mm",
    "ile_pression_min_hpa", "ile_nb_points_rafale_100kmh",
    "depression_latitude", "depression_longitude", "depression_pression_hpa",
    "depression_distance_km",
    # S4 - exposition et ressources de la commune
    "nb_refuges_operationnels", "capacite_refuges", "nb_routes_risque",
    "niveau_risque_route_max", "routes_risque",
    # S2 - climatologie cyclonique du mois
    "cyclones_proches_moy_mois", "vent_max_historique_mois_kmh",
    # S3 - communiqués de la Préfecture
    "nb_communiques_meteo_30j", "nb_communiques_meteo_commune_30j",
    "dernier_communique_meteo_date", "dernier_communique_meteo_titre",
    # Traçabilité
    "date_agregation_utc",
]


# --- Fonctions utilitaires ----------------------------------------------------
def normaliser_texte(texte: str | None, minuscules: bool = True) -> str:
    """Supprime accents, apostrophes typographiques et tirets pour comparer des textes."""
    if not isinstance(texte, str):
        return ""
    texte = unicodedata.normalize("NFKD", texte)
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    texte = re.sub(r"[’'`\-]", " ", texte)
    texte = re.sub(r"\s+", " ", texte).strip()
    return texte.lower() if minuscules else texte


def distance_km(lat1, lon1, lat2, lon2):
    """Distance orthodromique (formule de haversine), vectorisée avec numpy."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


def echeance_en_heures(echeance: pd.Series) -> pd.Series:
    """'006H' -> 6."""
    return echeance.astype(str).str.extract(r"(\d+)", expand=False).astype("int64")


def fichier_le_plus_recent(dossier: Path, motif: str) -> Path:
    """Les noms de fichiers horodatés (…_AAAAMMJJ_HHMMSS) se trient chronologiquement."""
    fichiers = sorted(dossier.glob(motif))
    if not fichiers:
        raise FileNotFoundError(f"Aucun fichier {motif} dans {dossier}")
    return fichiers[-1]


class NamiAggregator:
    """Construit le jeu de données unique NAMI à partir des 5 sources collectées."""

    def __init__(self, run: int | None = None, output_dir: str | Path = OUTPUT_DIR):
        self.run = run or self.dernier_run_disponible()
        self.output_dir = Path(output_dir)
        self.rapport: dict = {"run_id": self.run, "sources": {}, "controles": {}}

    # --- Traçabilité ------------------------------------------------------
    def tracer(self, source: str, fichier, lues: int, retenues: int, rejets: dict) -> None:
        """Enregistre le bilan de nettoyage d'une source dans le rapport qualité."""
        rejets = {motif: int(n) for motif, n in rejets.items() if n}
        self.rapport["sources"][source] = {
            "fichier": str(fichier),
            "lignes_lues": int(lues),
            "lignes_retenues": int(retenues),
            "rejets": rejets,
        }
        detail = ", ".join(f"{m} : {n}" for m, n in rejets.items()) or "aucun rejet"
        logger.info(f"[{source}] {lues} ligne(s) lue(s), {retenues} retenue(s) ({detail})")

    @staticmethod
    def dernier_run_disponible() -> int:
        runs = sorted(int(p.name.split("=")[1]) for p in METEO_DIR.glob("run=*"))
        if not runs:
            raise FileNotFoundError(
                f"Aucun run dans {METEO_DIR} : lancez d'abord src/collector/api_meteo.py"
            )
        return runs[-1]

    # --- S4 : référentiel des communes ------------------------------------
    def charger_communes(self) -> pd.DataFrame:
        fichier = RAW_DIR / "communes_reunion.csv"
        df = pd.read_csv(fichier, dtype=str)
        lues = len(df)

        df["insee_code"] = df["insee_code"].str.strip().str.zfill(5)
        df["nom_commune"] = df["nom_commune"].str.strip()
        manquants = df[["insee_code", "nom_commune"]].isna().any(axis=1)
        df = df[~manquants]
        hors_974 = ~df["insee_code"].str.match(r"^974\d{2}$")
        df = df[~hors_974]
        doublons = df.duplicated("insee_code")
        df = df[~doublons]

        coords = pd.read_csv(REFERENCE_DIR / "communes_coordonnees.csv", dtype={"insee_code": str})
        df = df.merge(coords, on="insee_code", how="left")
        sans_coords = df["latitude"].isna()
        if sans_coords.any():
            logger.warning(f"Communes sans coordonnées : {df.loc[sans_coords, 'nom_commune'].tolist()}")
        df = df[~sans_coords]

        df = df.rename(columns={"latitude": "latitude_commune", "longitude": "longitude_commune"})
        df["cle_nom"] = df["nom_commune"].map(normaliser_texte)
        self.tracer("S4_communes", fichier, lues, len(df), {
            "valeur obligatoire manquante": manquants.sum(),
            "code INSEE hors 974": hors_974.sum(),
            "doublon": doublons.sum(),
            "coordonnées absentes": sans_coords.sum(),
        })
        return df[["insee_code", "nom_commune", "cle_nom", "latitude_commune", "longitude_commune"]]

    # --- S4 : refuges -----------------------------------------------------
    def charger_refuges(self, communes: pd.DataFrame) -> pd.DataFrame:
        fichier = RAW_DIR / "refuge_securises.csv"
        df = pd.read_csv(fichier)
        lues = len(df)

        df["capacite_accueil"] = pd.to_numeric(df["capacite_accueil"], errors="coerce")
        capacite_invalide = ~(df["capacite_accueil"] > 0)
        df = df[~capacite_invalide]
        df["statut"] = df["statut"].str.strip().str.upper()
        non_operationnel = df["statut"] != "OPERATIONNEL"
        df = df[~non_operationnel]
        doublons = df.duplicated("refuge_id")
        df = df[~doublons]

        df["cle_nom"] = df["commune"].map(normaliser_texte)
        commune_inconnue = ~df["cle_nom"].isin(communes["cle_nom"])
        df = df[~commune_inconnue]

        self.tracer("S4_refuges", fichier, lues, len(df), {
            "capacité invalide": capacite_invalide.sum(),
            "refuge non opérationnel": non_operationnel.sum(),
            "doublon": doublons.sum(),
            "commune inconnue": commune_inconnue.sum(),
        })
        return (
            df.merge(communes[["cle_nom", "insee_code"]], on="cle_nom")
            .groupby("insee_code")
            .agg(nb_refuges_operationnels=("refuge_id", "count"),
                 capacite_refuges=("capacite_accueil", "sum"))
            .reset_index()
        )

    # --- S4 : routes à risque ---------------------------------------------
    def charger_routes(self, communes: pd.DataFrame) -> pd.DataFrame:
        fichier = RAW_DIR / "routes_haut_risque.csv"
        df = pd.read_csv(fichier)
        lues = len(df)

        df["nom_route"] = df["nom_route"].str.strip()
        df["niveau_risque"] = df["niveau_risque"].str.strip().str.upper()
        niveau_inconnu = ~df["niveau_risque"].isin(ORDRE_RISQUE)
        df = df[~niveau_inconnu]
        doublons = df.duplicated("nom_route")
        df = df[~doublons]
        non_rattachee = ~df["nom_route"].isin(ROUTES_COMMUNES)
        if non_rattachee.any():
            logger.warning(f"Routes sans commune de rattachement : {df.loc[non_rattachee, 'nom_route'].tolist()}")
        df = df[~non_rattachee]

        self.tracer("S4_routes", fichier, lues, len(df), {
            "niveau de risque inconnu": niveau_inconnu.sum(),
            "doublon": doublons.sum(),
            "route non rattachée à une commune": non_rattachee.sum(),
        })

        df["commune"] = df["nom_route"].map(ROUTES_COMMUNES)
        df = df.explode("commune")
        df["cle_nom"] = df["commune"].map(normaliser_texte)
        df["rang_risque"] = df["niveau_risque"].map(ORDRE_RISQUE)
        df = df.merge(communes[["cle_nom", "insee_code"]], on="cle_nom")
        par_commune = df.sort_values("rang_risque", ascending=False).groupby("insee_code").agg(
            nb_routes_risque=("nom_route", "count"),
            niveau_risque_route_max=("niveau_risque", "first"),
            routes_risque=("nom_route", lambda s: " ; ".join(sorted(s))),
        )
        return par_commune.reset_index()

    # --- S1 : prévisions AROME-OM par commune ------------------------------
    def charger_meteo(self, communes: pd.DataFrame) -> pd.DataFrame:
        dataset = ds.dataset(METEO_DIR, format="parquet", partitioning="hive")
        b = REUNION_BBOX
        filtre = (
            (ds.field("run") == self.run)
            & (ds.field("latitude") >= b["lat_min"]) & (ds.field("latitude") <= b["lat_max"])
            & (ds.field("longitude") >= b["lon_min"]) & (ds.field("longitude") <= b["lon_max"])
        )
        colonnes = ["run_utc", "prevision_utc", "echeance_h", "latitude", "longitude",
                    "vent_direction_deg", *BORNES_METEO]
        # Filtres poussés vers Parquet : seuls le run et l'emprise de l'île sont lus
        df = dataset.to_table(columns=colonnes, filter=filtre).to_pandas()
        lues = len(df)
        if not lues:
            raise ValueError(f"Aucune donnée météo pour le run {self.run} sur La Réunion.")

        incomplets = df.isna().any(axis=1)
        df = df[~incomplets]
        hors_bornes = pd.Series(False, index=df.index)
        for colonne, (bas, haut) in BORNES_METEO.items():
            hors_bornes |= ~df[colonne].between(bas, haut)
        df = df[~hors_bornes]
        doublons = df.duplicated(["echeance_h", "latitude", "longitude"])
        df = df[~doublons]
        self.tracer("S1_meteo_arome", METEO_DIR / f"run={self.run}", lues, len(df), {
            "valeur manquante": incomplets.sum(),
            "hors bornes physiques": hors_bornes.sum(),
            "doublon de point de grille": doublons.sum(),
        })

        # Rattachement des points de grille aux communes (rayon, sinon point le plus proche)
        points = df[["latitude", "longitude"]].drop_duplicates().reset_index(drop=True)
        points["point_id"] = points.index
        dist = distance_km(
            communes["latitude_commune"].to_numpy()[:, None], communes["longitude_commune"].to_numpy()[:, None],
            points["latitude"].to_numpy()[None, :], points["longitude"].to_numpy()[None, :],
        )
        liens = []
        for i, insee in enumerate(communes["insee_code"]):
            proches = np.flatnonzero(dist[i] <= RAYON_COMMUNE_KM)
            if proches.size == 0:
                proches = np.array([dist[i].argmin()])
            liens.append(pd.DataFrame({"insee_code": insee, "point_id": proches}))
        liens = pd.concat(liens, ignore_index=True)

        df = df.merge(points, on=["latitude", "longitude"]).merge(liens, on="point_id")
        # Moyenne circulaire de la direction du vent (359° et 1° -> 0°, pas 180°)
        rad = np.radians(df["vent_direction_deg"])
        df["dir_sin"], df["dir_cos"] = np.sin(rad), np.cos(rad)

        meteo = df.groupby(["insee_code", "run_utc", "prevision_utc", "echeance_h"]).agg(
            nb_points_grille=("point_id", "nunique"),
            temperature_moy_c=("temperature_c", "mean"),
            humidite_moy_pct=("humidite_pct", "mean"),
            vent_moy_kmh=("vent_kmh", "mean"),
            dir_sin=("dir_sin", "mean"),
            dir_cos=("dir_cos", "mean"),
            rafale_max_kmh=("rafale_max_kmh", "max"),
            pression_min_hpa=("pression_hpa", "min"),
            nebulosite_moy_pct=("nebulosite_pct", "mean"),
            pluie_cumul_mm=("precipitation_cumul_mm", "max"),
        ).reset_index()
        meteo["vent_direction_deg"] = np.degrees(np.arctan2(meteo["dir_sin"], meteo["dir_cos"])) % 360
        meteo = meteo.drop(columns=["dir_sin", "dir_cos"])

        # Le cumul de pluie court depuis le début du run : pluie tombée depuis l'échéance précédente
        meteo = meteo.sort_values(["insee_code", "echeance_h"])
        meteo["pluie_intervalle_mm"] = (
            meteo.groupby("insee_code")["pluie_cumul_mm"].diff()
            .fillna(meteo["pluie_cumul_mm"]).clip(lower=0)
        )
        return meteo

    # --- S5 : extractions Spark -------------------------------------------
    def _lire_extraction_spark(self, nom: str) -> tuple[pd.DataFrame, Path]:
        fichier = fichier_le_plus_recent(BIGDATA_DIR, f"{nom}_*.csv")
        df = pd.read_csv(fichier)
        if not df.empty:
            df = df[df["run"] == self.run].copy()
            df["echeance_h"] = echeance_en_heures(df["echeance"])
        else:
            df["echeance_h"] = pd.Series(dtype="int64")
        return df, fichier

    def charger_bigdata(self, echeances: list[int]) -> pd.DataFrame:
        base = pd.DataFrame({"echeance_h": echeances})

        # Contrôle de complétude du run (requête controle_runs)
        controle, fichier = self._lire_extraction_spark("controle_runs")
        manquantes = sorted(set(echeances) - set(controle["echeance_h"]))
        self.rapport["controles"]["spark_controle_runs"] = {
            "fichier": str(fichier),
            "echeances_dans_spark": int(len(controle)),
            "nb_points_par_echeance_homogene": bool(controle["nb_points"].nunique() <= 1),
            "echeances_absentes_de_spark": manquantes,
        }
        if controle.empty:
            logger.warning(
                f"Les extractions Spark ne couvrent pas le run {self.run} : "
                "relancez src/collector/bigdata_collector.py. Colonnes S5 laissées vides."
            )

        synthese, fichier = self._lire_extraction_spark("synthese_reunion")
        lues = len(synthese)
        doublons = synthese.duplicated("echeance_h")
        synthese = synthese[~doublons].rename(columns={
            "temperature_moy_c": "ile_temperature_moy_c",
            "rafale_max_kmh": "ile_rafale_max_kmh",
            "precipitation_cumul_max_mm": "ile_pluie_cumul_max_mm",
            "pression_min_hpa": "ile_pression_min_hpa",
        })
        self.tracer("S5_spark_synthese_reunion", fichier, lues, len(synthese),
                    {"doublon d'échéance": doublons.sum()})

        centres, fichier = self._lire_extraction_spark("centres_depressionnaires")
        lues = len(centres)
        invalides = centres[["latitude", "longitude", "pression_hpa"]].isna().any(axis=1)
        centres = centres[~invalides].drop_duplicates("echeance_h")
        centres["depression_distance_km"] = distance_km(
            REUNION_CENTRE[0], REUNION_CENTRE[1], centres["latitude"], centres["longitude"]
        )
        centres = centres.rename(columns={
            "latitude": "depression_latitude",
            "longitude": "depression_longitude",
            "pression_hpa": "depression_pression_hpa",
        })
        self.tracer("S5_spark_centres_depressionnaires", fichier, lues, len(centres),
                    {"position ou pression manquante": invalides.sum()})

        alertes, fichier = self._lire_extraction_spark("alertes_rafales_reunion")
        nb_alertes = alertes.groupby("echeance_h").size().rename("ile_nb_points_rafale_100kmh")
        self.tracer("S5_spark_alertes_rafales", fichier, len(alertes), len(alertes), {})

        df = (
            base.merge(synthese[["echeance_h", "ile_temperature_moy_c", "ile_rafale_max_kmh",
                                 "ile_pluie_cumul_max_mm", "ile_pression_min_hpa"]],
                       on="echeance_h", how="left")
            .merge(centres[["echeance_h", "depression_latitude", "depression_longitude",
                            "depression_pression_hpa", "depression_distance_km"]],
                   on="echeance_h", how="left")
            .merge(nb_alertes, on="echeance_h", how="left")
        )
        # Absence de ligne dans l'extraction « alertes » = aucun point au-dessus du seuil
        if not controle.empty:
            df["ile_nb_points_rafale_100kmh"] = df["ile_nb_points_rafale_100kmh"].fillna(0)
        return df

    # --- S2 : climatologie cyclonique --------------------------------------
    def charger_cyclones(self) -> pd.DataFrame:
        fichier = RAW_DIR / "cyclones_cleaned.csv"
        df = pd.read_csv(fichier, usecols=["cyclone_id", "nom_cyc", "date", "lat", "lon", "max_wind"])
        lues = len(df)

        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        for col in ("lat", "lon", "max_wind"):
            df[col] = pd.to_numeric(df[col], errors="coerce")
        incomplets = df[["cyclone_id", "date", "lat", "lon"]].isna().any(axis=1)
        df = df[~incomplets]
        # Bassin sud-ouest de l'océan Indien : hémisphère sud, longitudes 0-180 E
        hors_bassin = ~(df["lat"].between(-60, 0) & df["lon"].between(0, 180))
        vent_aberrant = df["max_wind"].notna() & ~df["max_wind"].between(0, 200)
        df = df[~hors_bassin & ~vent_aberrant]
        doublons = df.duplicated(["cyclone_id", "date"])
        df = df[~doublons]
        self.tracer("S2_cyclones_csv", fichier, lues, len(df), {
            "identifiant, date ou position manquant": incomplets.sum(),
            "position hors bassin": hors_bassin.sum(),
            "vent aberrant": vent_aberrant.sum(),
            "doublon de position": doublons.sum(),
        })

        # Saison cyclonique : identifiant « 01SWI1986 » = saison 1986-1987
        nb_saisons = df["cyclone_id"].str[-4:].nunique()
        proches = df[distance_km(REUNION_CENTRE[0], REUNION_CENTRE[1], df["lat"], df["lon"]) <= RAYON_CYCLONE_KM].copy()
        proches["mois"] = proches["date"].dt.month
        climato = proches.groupby("mois").agg(
            nb_systemes=("cyclone_id", "nunique"),
            vent_max_historique_mois_kmh=("max_wind", "max"),
        )
        climato["cyclones_proches_moy_mois"] = climato["nb_systemes"] / nb_saisons
        climato["vent_max_historique_mois_kmh"] *= NOEUD_EN_KMH
        climato = climato.reindex(range(1, 13)).fillna(0).rename_axis("mois").reset_index()
        logger.info(
            f"[S2_cyclones_csv] {proches['cyclone_id'].nunique()} système(s) passé(s) à moins de "
            f"{RAYON_CYCLONE_KM:.0f} km de La Réunion sur {nb_saisons} saisons"
        )
        return climato[["mois", "cyclones_proches_moy_mois", "vent_max_historique_mois_kmh"]]

    # --- S3 : communiqués de la Préfecture ---------------------------------
    def charger_communiques(self, communes: pd.DataFrame, date_reference: datetime) -> tuple[dict, pd.DataFrame]:
        fichiers = sorted(RAW_DIR.glob("prefecture_communiques_raw_*.json"))
        lignes, extractions_ignorees = [], 0
        for fichier in fichiers:
            with open(fichier, encoding="utf-8") as f:
                contenu = json.load(f)
            if contenu.get("status") not in ("ok", "partial"):
                extractions_ignorees += 1
                continue
            for item in contenu["communiques"]:
                lignes.append({**item, "extraction_timestamp": contenu["extraction_timestamp"]})
        df = pd.DataFrame(lignes, columns=["title", "url", "date_publication", "content", "extraction_timestamp"])
        lues = len(df)

        incomplets = df[["title", "url"]].isna().any(axis=1)
        df = df[~incomplets].copy()
        df["date_publication"] = pd.to_datetime(df["date_publication"], errors="coerce")
        date_invalide = df["date_publication"].isna()
        df = df[~date_invalide]
        # Le même communiqué apparaît dans plusieurs extractions : on garde la plus récente
        df = df.sort_values("extraction_timestamp")
        doublons = df.duplicated("url", keep="last")
        df = df[~doublons]
        self.tracer("S3_communiques_prefecture", f"{len(fichiers)} fichier(s) JSON", lues, len(df), {
            "titre ou URL manquant": incomplets.sum(),
            "date invalide": date_invalide.sum(),
            "doublon (même URL)": doublons.sum(),
        })
        if extractions_ignorees:
            logger.warning(f"{extractions_ignorees} extraction(s) en échec ignorée(s)")

        texte = (df["title"].fillna("") + " " + df["content"].fillna(""))
        df["meteo"] = texte.map(normaliser_texte).str.contains(MOTS_CLES_METEO)
        debut = pd.Timestamp(date_reference.date()) - pd.Timedelta(days=FENETRE_COMMUNIQUES_JOURS)
        dans_fenetre = df["date_publication"].between(debut, pd.Timestamp(date_reference.date()))
        retenus = df[df["meteo"] & dans_fenetre].sort_values("date_publication")
        retenus = retenus.assign(texte_casse=texte[retenus.index].map(lambda t: normaliser_texte(t, minuscules=False)))
        logger.info(
            f"[S3_communiques_prefecture] {len(retenus)} communiqué(s) lié(s) à la météo "
            f"depuis le {debut:%d/%m/%Y}"
        )

        ile = {
            "nb_communiques_meteo_30j": len(retenus),
            "dernier_communique_meteo_date": retenus["date_publication"].iloc[-1].date().isoformat() if len(retenus) else None,
            "dernier_communique_meteo_titre": retenus["title"].iloc[-1] if len(retenus) else None,
        }
        # Mention de la commune : comparaison sensible à la casse pour éviter
        # que « le port » (nom commun) soit compté comme la commune « Le Port »
        par_commune = pd.DataFrame({
            "insee_code": communes["insee_code"],
            "nb_communiques_meteo_commune_30j": [
                int(retenus["texte_casse"].str.contains(
                    rf"\b{re.escape(normaliser_texte(nom, minuscules=False))}\b").sum())
                for nom in communes["nom_commune"]
            ],
        })
        return ile, par_commune

    # --- Assemblage -------------------------------------------------------
    def construire(self) -> pd.DataFrame:
        logger.info(f"Agrégation des 5 sources pour le run AROME-OM {self.run}")
        communes = self.charger_communes()
        meteo = self.charger_meteo(communes)
        echeances = sorted(meteo["echeance_h"].unique().tolist())
        bigdata = self.charger_bigdata(echeances)
        refuges = self.charger_refuges(communes)
        routes = self.charger_routes(communes)
        climato = self.charger_cyclones()
        date_run = meteo["run_utc"].iloc[0].to_pydatetime()
        communiques_ile, communiques_commune = self.charger_communiques(communes, date_run)

        df = (
            communes.drop(columns="cle_nom")
            .merge(meteo, on="insee_code", how="inner")
            .merge(bigdata, on="echeance_h", how="left")
            .merge(refuges, on="insee_code", how="left")
            .merge(routes, on="insee_code", how="left")
            .merge(communiques_commune, on="insee_code", how="left")
        )
        df["prevision_locale"] = df["prevision_utc"] + DECALAGE_REUNION
        df["mois"] = df["prevision_locale"].dt.month
        df = df.merge(climato, on="mois", how="left")
        for colonne, valeur in communiques_ile.items():
            df[colonne] = valeur

        # Homogénéisation finale des types et valeurs par défaut
        df["run_id"] = self.run
        df[["nb_refuges_operationnels", "capacite_refuges", "nb_routes_risque"]] = (
            df[["nb_refuges_operationnels", "capacite_refuges", "nb_routes_risque"]].fillna(0).astype("int64")
        )
        df["niveau_risque_route_max"] = df["niveau_risque_route_max"].fillna("AUCUN")
        df["routes_risque"] = df["routes_risque"].fillna("")
        df["date_agregation_utc"] = datetime.now(timezone.utc).replace(microsecond=0, tzinfo=None)
        # float32 (Parquet AROME) -> float64 avant arrondi, sinon 27.62 s'écrit 27.620001
        coords = ["latitude_commune", "longitude_commune", "depression_latitude", "depression_longitude"]
        colonnes_float = df[COLONNES_SORTIE].select_dtypes("float").columns.difference(coords)
        df[colonnes_float] = df[colonnes_float].astype("float64").round(2)
        df[coords] = df[coords].round(3)

        df = df[COLONNES_SORTIE].sort_values(["insee_code", "echeance_h"]).reset_index(drop=True)
        self.controler(df, nb_communes=len(communes), nb_echeances=len(echeances))
        return df

    def controler(self, df: pd.DataFrame, nb_communes: int, nb_echeances: int) -> None:
        """Contrôles bloquants sur le jeu final (unicité de la clé, complétude)."""
        cle = ["insee_code", "echeance_h"]
        doublons = int(df.duplicated(cle).sum())
        attendu = nb_communes * nb_echeances
        obligatoires = ["insee_code", "nom_commune", "echeance_h", "prevision_utc",
                        "temperature_moy_c", "rafale_max_kmh", "pluie_cumul_mm"]
        valeurs_manquantes = df[obligatoires].isna().sum()
        taux_remplissage = (1 - df.isna().mean()).round(3)

        self.rapport["controles"]["jeu_final"] = {
            "lignes": len(df),
            "lignes_attendues": attendu,
            "colonnes": df.shape[1],
            "doublons_cle_commune_echeance": doublons,
            "colonnes_incompletes": {c: float(t) for c, t in taux_remplissage.items() if t < 1},
        }
        if doublons:
            raise ValueError(f"{doublons} doublon(s) sur la clé {cle}")
        if len(df) != attendu:
            raise ValueError(f"{len(df)} lignes produites, {attendu} attendues")
        if valeurs_manquantes.any():
            raise ValueError(f"Valeurs obligatoires manquantes : {valeurs_manquantes[valeurs_manquantes > 0].to_dict()}")
        logger.info(f"Contrôles OK : {len(df)} lignes ({nb_communes} communes x {nb_echeances} échéances)")

    def sauvegarder(self, df: pd.DataFrame) -> dict[str, Path]:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        base = self.output_dir / f"nami_dataset_run{self.run}"
        chemins = {
            "parquet": base.with_suffix(".parquet"),
            "csv": base.with_suffix(".csv"),
            "rapport": self.output_dir / f"rapport_qualite_run{self.run}.json",
        }
        df.to_parquet(chemins["parquet"], index=False, compression="snappy")
        # Format de date unique, y compris pour les heures pleines (sinon « 2026-11-30 » seul)
        df.to_csv(chemins["csv"], index=False, encoding="utf-8", date_format="%Y-%m-%d %H:%M:%S")
        self.rapport["sortie"] = {k: str(v) for k, v in chemins.items()}
        with open(chemins["rapport"], "w", encoding="utf-8") as f:
            json.dump(self.rapport, f, ensure_ascii=False, indent=2, default=str)
        for nom, chemin in chemins.items():
            logger.info(f"Sauvegardé ({nom}) : {chemin}")
        return chemins

    def run_pipeline(self) -> dict[str, Path]:
        return self.sauvegarder(self.construire())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Agrège les 5 sources NAMI en un jeu de données unique.")
    parser.add_argument("--run", type=int, help="run AROME-OM (AAAAMMJJHH), par défaut le plus récent")
    args = parser.parse_args()
    try:
        NamiAggregator(run=args.run).run_pipeline()
    except Exception as err:  # noqa: BLE001
        logger.critical(f"Échec de l'agrégation : {err}")
        sys.exit(1)
