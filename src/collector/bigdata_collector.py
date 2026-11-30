"""Source 5 - Extraction depuis le système big data (Spark) - Projet NAMI.

Se connecte au serveur Spark (Spark Connect, conteneur Docker `nami_spark`),
expose l'historique des prévisions AROME-OM (Parquet partitionné par run et
par échéance) comme une table Spark SQL, puis exécute les requêtes
d'extraction documentées dans REQUETES et sauvegarde leurs résultats.

Lancement :
    docker compose up -d spark
    uv run python src/collector/bigdata_collector.py
"""

import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from pyspark.sql import SparkSession

load_dotenv()

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("SparkBigDataCollector")

# Chemin des données VU DEPUIS LE CONTENEUR SPARK (volume monté dans docker-compose.yml)
METEO_PATH_IN_SPARK = "/data/processed/meteo"

# Emprise de La Réunion (WGS84)
REUNION_BBOX = {"lat_min": -21.40, "lat_max": -20.87, "lon_min": 55.21, "lon_max": 55.84}

# Requêtes d'extraction Spark SQL (compétence C2).
# Optimisations communes :
#   - élagage de partitions : le filtre sur `run` ne lit que les dossiers run=... concernés ;
#   - élagage de colonnes : seules les colonnes utiles sont sélectionnées (format colonnaire Parquet) ;
#   - prédicats poussés vers Parquet : les filtres sur latitude/longitude sont appliqués à la lecture.
REQUETES = {
    # 1. Contrôle de complétude : un run doit contenir toutes ses échéances,
    #    chacune avec le même nombre de points de grille.
    "controle_runs": """
        SELECT run, echeance, COUNT(*) AS nb_points,
               ROUND(MIN(pression_hpa), 1)   AS pression_min_hpa,
               ROUND(MAX(rafale_max_kmh), 1) AS rafale_max_kmh
        FROM meteo
        GROUP BY run, echeance
        ORDER BY run, echeance
    """,
    # 2. Suivi des dépressions : pour chaque run et échéance, position du minimum
    #    de pression sur tout l'océan Indien (centre probable d'un système tropical).
    #    Fonction de fenêtre ROW_NUMBER pour ne garder qu'une ligne par groupe.
    "centres_depressionnaires": """
        SELECT run, echeance, prevision_utc, latitude, longitude,
               ROUND(pression_hpa, 1) AS pression_hpa,
               ROUND(rafale_max_kmh, 1) AS rafale_max_kmh
        FROM (
            SELECT run, echeance, prevision_utc, latitude, longitude, pression_hpa, rafale_max_kmh,
                   ROW_NUMBER() OVER (PARTITION BY run, echeance ORDER BY pression_hpa ASC) AS rang
            FROM meteo
            WHERE run = {dernier_run}
        ) t
        WHERE rang = 1
        ORDER BY echeance
    """,
    # 3. Synthèse La Réunion : conditions agrégées sur l'île pour chaque échéance
    #    du dernier run (filtre géographique poussé vers Parquet).
    "synthese_reunion": """
        SELECT run, echeance, prevision_utc,
               COUNT(*)                              AS nb_points,
               ROUND(AVG(temperature_c), 1)          AS temperature_moy_c,
               ROUND(MAX(rafale_max_kmh), 1)         AS rafale_max_kmh,
               ROUND(MAX(precipitation_cumul_mm), 1) AS precipitation_cumul_max_mm,
               ROUND(MIN(pression_hpa), 1)           AS pression_min_hpa
        FROM meteo
        WHERE run = {dernier_run}
          AND latitude  BETWEEN {lat_min} AND {lat_max}
          AND longitude BETWEEN {lon_min} AND {lon_max}
        GROUP BY run, echeance, prevision_utc
        ORDER BY echeance
    """,
    # 4. Alerte vent : points de l'île où les rafales prévues dépassent 100 km/h
    #    (seuil de vigilance « vent fort » à La Réunion).
    "alertes_rafales_reunion": """
        SELECT run, echeance, prevision_utc, latitude, longitude,
               ROUND(rafale_max_kmh, 1) AS rafale_max_kmh
        FROM meteo
        WHERE run = {dernier_run}
          AND rafale_max_kmh > 100
          AND latitude  BETWEEN {lat_min} AND {lat_max}
          AND longitude BETWEEN {lon_min} AND {lon_max}
        ORDER BY rafale_max_kmh DESC
    """,
}


class SparkBigDataCollector:
    """Collecteur orienté objet pour la Source 5 (système big data Spark)."""

    def __init__(self, output_dir: str | Path = "data/raw/bigdata"):
        self.remote = os.getenv("SPARK_REMOTE", "sc://localhost:15002")
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.spark: SparkSession | None = None

    def connect(self) -> None:
        """Connexion programmatique au serveur Spark Connect."""
        logger.info(f"Connexion au système big data Spark : {self.remote}")
        try:
            self.spark = SparkSession.builder.remote(self.remote).getOrCreate()
            logger.info(f"Connecté à Spark {self.spark.version}")
        except Exception as e:
            logger.error(
                f"Connexion impossible à Spark ({e}). Le conteneur est-il démarré ? "
                "-> docker compose up -d spark"
            )
            raise

    def register_tables(self) -> None:
        """Expose l'historique Parquet comme vue Spark SQL `meteo`."""
        df = self.spark.read.parquet(METEO_PATH_IN_SPARK)
        df.createOrReplaceTempView("meteo")
        logger.info(f"Vue `meteo` créée ({len(df.columns)} colonnes, partitions : run, echeance)")

    def latest_run(self) -> int:
        """Renvoie l'identifiant du run le plus récent disponible."""
        row = self.spark.sql("SELECT MAX(run) AS dernier_run FROM meteo").collect()[0]
        if row["dernier_run"] is None:
            raise ValueError("Aucun run disponible dans l'historique Parquet.")
        return int(row["dernier_run"])

    def extract(self, name: str, query: str) -> Path:
        """Exécute une requête Spark SQL et sauvegarde le résultat en CSV."""
        start = time.perf_counter()
        result = self.spark.sql(query).toPandas()
        elapsed = time.perf_counter() - start
        logger.info(f"Requête '{name}' : {len(result)} ligne(s) en {elapsed:.1f} s")

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = self.output_dir / f"{name}_{timestamp}.csv"
        result.to_csv(path, index=False, encoding="utf-8")
        return path

    def run(self) -> list[Path]:
        """Point d'entrée : connexion, enregistrement des tables, extractions."""
        logger.info("Démarrage de la collecte de la Source 5 (big data Spark).")
        self.connect()
        try:
            self.register_tables()
            params = {"dernier_run": self.latest_run(), **REUNION_BBOX}
            logger.info(f"Dernier run disponible : {params['dernier_run']}")
            outputs = [
                self.extract(name, query.format(**params)) for name, query in REQUETES.items()
            ]
            logger.info(f"Collecte Source 5 terminée : {len(outputs)} extraction(s) sauvegardée(s).")
            return outputs
        finally:
            self.spark.stop()


if __name__ == "__main__":
    try:
        SparkBigDataCollector().run()
    except Exception as err:  # noqa: BLE001
        logger.critical(f"Échec de la collecte big data : {err}")
        sys.exit(1)