import logging
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit, urlunsplit

import requests
from dotenv import load_dotenv

# --1-- CONFIGURATION DU JOURNALING --#
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] NAMI: %(message)s"
)
logger = logging.getLogger(__name__)

# CHARGEMENT DES VARIABLES DU .env --#
load_dotenv()

DEFAULT_API_URL = (
    "https://public-api.meteofrance.fr/previnum/DPPaquetAROME-OM/v1/productOMOI"
)
TOKEN_URL = "https://portail-api.meteofrance.fr/token"

# AROME-OM tourne toutes les 6 h ; les fichiers sont publiés quelques heures après le run.
RUN_INTERVAL_HOURS = 6
PUBLICATION_DELAY_HOURS = 3
MAX_RUNS_TO_TRY = 4

# Nouvelles tentatives sur erreurs passagères de la passerelle
RETRY_STATUS = {401, 429, 500, 502, 503, 504}
MAX_ATTEMPTS = 3
RETRY_WAIT_SECONDS = 3


class NamiMeteoCollector:
    """Collecteur des prévisions AROME-OM Océan Indien (Source 1 - API REST Météo-France)."""

    def __init__(
        self,
        output_dir: str = "data/raw",
        grid: str = "0.025",
        package: str = "SP1",
        echeance: str = "006H",
    ):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

        # On ne garde que l'endpoint : les paramètres (dont la date du run) sont calculés ici
        url = os.getenv("NAMI_METEO_API_URL", "").strip() or DEFAULT_API_URL
        parts = urlsplit(url)
        self.api_url = urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))

        self.api_key = os.getenv("NAMI_METEO_API_KEY", "").strip()
        self.application_id = os.getenv("NAMI_METEO_APPLICATION_ID", "").strip()

        self.grid = grid
        self.package = package
        self.echeance = echeance

    # --- Authentification ---------------------------------------------------
    def _get_auth_headers(self) -> dict:
        """Renvoie l'en-tête d'authentification.

        Priorité à l'APPLICATION_ID du portail Météo-France : il permet de générer
        un jeton OAuth2 neuf (valable 1 h) à chaque exécution. Sinon, clé API fixe.
        """
        if self.application_id:
            logger.info("NAMI -> Génération d'un jeton OAuth2 Météo-France...")
            response = requests.post(
                TOKEN_URL,
                data={"grant_type": "client_credentials"},
                headers={"Authorization": f"Basic {self.application_id}"},
                timeout=30,
            )
            response.raise_for_status()
            return {"Authorization": f"Bearer {response.json()['access_token']}"}
        if self.api_key:
            return {"apikey": self.api_key}
        raise EnvironmentError(
            "Aucune authentification : renseignez NAMI_METEO_APPLICATION_ID "
            "ou NAMI_METEO_API_KEY dans le fichier .env"
        )

    # --- Calcul du run ------------------------------------------------------
    @staticmethod
    def candidate_runs(now: datetime | None = None) -> list[datetime]:
        """Liste les runs les plus récents susceptibles d'être publiés, du plus récent au plus ancien."""
        now = now or datetime.now(timezone.utc)
        reference = now - timedelta(hours=PUBLICATION_DELAY_HOURS)
        latest = reference.replace(
            hour=reference.hour - reference.hour % RUN_INTERVAL_HOURS,
            minute=0,
            second=0,
            microsecond=0,
        )
        return [
            latest - timedelta(hours=RUN_INTERVAL_HOURS * i)
            for i in range(MAX_RUNS_TO_TRY)
        ]

    # --- Requête avec nouvelles tentatives ------------------------------------
    def _get_with_retry(self, headers: dict, params: dict) -> requests.Response:
        """GET avec nouvelles tentatives espacées.

        La passerelle Météo-France renvoie parfois un 401 ou un 5xx passager
        lorsque les requêtes sont trop rapprochées : on réessaie avant d'abandonner.
        """
        response = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = requests.get(
                    self.api_url, headers=headers, params=params, timeout=120
                )
            except requests.exceptions.Timeout:
                logger.error("NAMI Erreur : La requête vers l'API Météo a expiré.")
                raise
            except requests.exceptions.RequestException as err:
                logger.error(f"NAMI Erreur : Erreur réseau critique : {err}")
                raise

            if response.status_code not in RETRY_STATUS or attempt == MAX_ATTEMPTS:
                return response
            wait = RETRY_WAIT_SECONDS * attempt
            logger.warning(
                f"NAMI -> HTTP {response.status_code}, nouvelle tentative dans {wait} s "
                f"({attempt}/{MAX_ATTEMPTS})"
            )
            time.sleep(wait)
        return response

    # --- Collecte -------------------------------------------------------------
    def fetch_and_save_data(self) -> str:
        """Télécharge le GRIB2 du dernier run disponible et le sauvegarde dans data/raw/."""
        headers = self._get_auth_headers()

        logger.info("NAMI -> Début de la collecte du fichier Météo (GRIB2)...")
        for run in self.candidate_runs():
            referencetime = run.strftime("%Y-%m-%dT%H:%M:%SZ")
            params = {
                "grid": self.grid,
                "package": self.package,
                "referencetime": referencetime,
                "time": self.echeance,
                "format": "grib2",
            }
            logger.info(f"NAMI -> Essai du run {referencetime} (échéance {self.echeance})")
            response = self._get_with_retry(headers, params)

            # Run pas encore publié (ou plus disponible) : on essaie le précédent
            if response.status_code in (400, 404):
                logger.warning(
                    f"NAMI -> Run {referencetime} indisponible (HTTP {response.status_code})."
                )
                continue

            if response.status_code == 401:
                logger.error(
                    "NAMI Erreur : authentification refusée (401). La clé ou le jeton "
                    "a probablement expiré : regénérez-le sur portail-api.meteofrance.fr "
                    "ou utilisez NAMI_METEO_APPLICATION_ID."
                )
            try:
                response.raise_for_status()
            except requests.exceptions.HTTPError as http_err:
                logger.error(
                    f"NAMI Erreur : Erreur HTTP: {http_err} (Statut: {response.status_code})"
                )
                raise

            run_tag = run.strftime("%Y%m%d_%H")
            filename = f"meteo_raw_run{run_tag}_{self.echeance}.grib2"
            filepath = os.path.join(self.output_dir, filename)
            with open(filepath, "wb") as f:
                f.write(response.content)

            size_mb = len(response.content) / 1_000_000
            logger.info(f"NAMI -> Données brutes sauvegardées : {filepath} ({size_mb:.1f} Mo)")
            return filepath

        raise RuntimeError(
            f"Aucun des {MAX_RUNS_TO_TRY} derniers runs AROME-OM n'est disponible."
        )

    def run(self, parse: bool = True) -> str:
        """Point de lancement unique du collecteur : téléchargement puis parsing du GRIB2."""
        try:
            grib_path = self.fetch_and_save_data()
            if parse:
                from grib_parser import GribParser

                GribParser().run(grib_path)
            return grib_path
        except Exception as e:
            logger.critical(f"NAMI -> Interruption du pipeline de collecte : {e}")
            raise


# Point d'entrée du script si exécuté directement --#
if __name__ == "__main__":
    try:
        NamiMeteoCollector().run()
    except Exception:  # noqa: BLE001
        sys.exit(1)
