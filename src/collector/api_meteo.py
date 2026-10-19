import logging
import os
from datetime import datetime

import requests
from dotenv import load_dotenv

# --1-- CONFIGURATION DU JOURNALING --#
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] NAMI: %(message)s"
)
logger = logging.getLogger(__name__)

# CHARGEMENT DES VARIABLES DU .env --#
load_dotenv()


class NamiMeteoCollector:
    """Initialise le collecteur avec le dossier de destination des données brutes"""

    def __init__(self, output_dir: str = "data/raw"):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

        # URL vers l'endpoint final du produit (productOMOI)
        self.api_url = os.getenv("NAMI_METEO_API_URL")
        self.api_key = os.getenv("NAMI_METEO_API_KEY", "").strip()

    def fetch_and_save_data(self) -> str:
        """Récupère le fichier binaire GRIB2 depuis l'API REST avec gestion des erreurs"""
        headers = {"apikey": self.api_key} if self.api_key else {}
        
        # Paramètres exigés par l'API Météo-France pour le produit
        params = {
            "referencetime": "2026-10-19T06:00:00Z",  # À ajuster selon le run souhaité
            "time": "006H",                           # Échéance au format \d{3}H
            "format": "grib2"
        }

        logger.info("NAMI -> Début de la collecte du fichier Météo (GRIB2)...")
        try:
            response = requests.get(
                self.api_url, 
                headers=headers, 
                params=params, 
                timeout=60
            )
            response.raise_for_status()

            # Génération d'un horodatage unique pour le fichier brut
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"meteo_raw_{timestamp}.grib2"
            filepath = os.path.join(self.output_dir, filename)

            # Sauvegarde du contenu binaire (GRIB2)
            with open(filepath, "wb") as f:
                f.write(response.content)

            logger.info(f"NAMI -> Donnée brutes sauvegardées : {filepath}")
            return filepath

        except requests.exceptions.Timeout:
            logger.error("NAMI Erreur : La requête vers l'API Météo a expiré.")
            raise
        except requests.exceptions.HTTPError as http_err:
            logger.error(
                f"NAMI Erreur : Erreur HTTP: {http_err} (Statut: {response.status_code})"
            )
            raise
        except requests.exceptions.RequestException as err:
            logger.error(f"NAMI Erreur : Erreur réseau critique : {err}")
            raise

    def run(self):
        """Point de lancement unique du collecteur"""
        try:
            self.fetch_and_save_data()
        except Exception as e:  # noqa: BLE001
            logger.critical(f"NAMI -> Interruption du pipeline de collecte : {e}")


# Point d'entrée du script si exécuté directement --#
if __name__ == "__main__":
    collector = NamiMeteoCollector()
    collector.run()