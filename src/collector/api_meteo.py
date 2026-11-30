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

# Échéances collectées : de +3 h à +48 h, toutes les 3 h (16 fichiers par run).
# +0 h est exclue : elle ne contient pas les variables cumulées (rafales, pluie, nébulosité, rayonnement).
# L'API propose un pas horaire ; un pas de 3 h limite le volume (~300 Mo de Parquet par run).
DEFAULT_ECHEANCES = [f"{h:03d}H" for h in range(3, 49, 3)]

# Nouvelles tentatives sur erreurs passagères de la passerelle
RETRY_STATUS = {401, 429, 500, 502, 503, 504}
MAX_ATTEMPTS = 3
RETRY_WAIT_SECONDS = 3
PAUSE_BETWEEN_REQUESTS = 2  # secondes, pour ménager la passerelle (quota : 50 requêtes/min)


class NamiMeteoCollector:
    """Collecteur des prévisions AROME-OM Océan Indien (Source 1 - API REST Météo-France)."""

    def __init__(
        self,
        output_dir: str = "data/raw",
        grid: str = "0.025",
        package: str = "SP1",
        echeances: list[str] | None = None,
        keep_raw: bool = False,
    ):
        """
        Args:
            output_dir: dossier des fichiers GRIB2 bruts.
            grid, package: produit AROME-OM demandé.
            echeances: échéances à collecter (format "006H") ; par défaut 3 à 48 h par pas de 3 h.
            keep_raw: conserver les GRIB2 après parsing (False = suppression pour économiser le disque).
        """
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
        self.echeances = echeances or DEFAULT_ECHEANCES
        self.keep_raw = keep_raw
        self.headers: dict = {}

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
    def _get_with_retry(self, params: dict) -> requests.Response:
        """GET avec nouvelles tentatives espacées.

        La passerelle Météo-France renvoie parfois un 401 ou un 5xx passager
        lorsque les requêtes sont trop rapprochées : on réessaie avant d'abandonner.
        """
        response = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = requests.get(
                    self.api_url, headers=self.headers, params=params, timeout=120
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

    def _params(self, run: datetime, echeance: str) -> dict:
        return {
            "grid": self.grid,
            "package": self.package,
            "referencetime": run.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "time": echeance,
            "format": "grib2",
        }

    @staticmethod
    def _raise_for_status(response: requests.Response) -> None:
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

    # --- Collecte -------------------------------------------------------------
    def find_latest_run(self) -> datetime:
        """Renvoie le run le plus récent dont la première échéance est publiée."""
        for run in self.candidate_runs():
            response = self._get_with_retry(self._params(run, self.echeances[0]))
            if response.status_code in (400, 404):
                logger.warning(
                    f"NAMI -> Run {run:%Y-%m-%dT%HZ} indisponible (HTTP {response.status_code})."
                )
                time.sleep(PAUSE_BETWEEN_REQUESTS)
                continue
            self._raise_for_status(response)
            logger.info(f"NAMI -> Run retenu : {run:%Y-%m-%dT%HZ}")
            return run
        raise RuntimeError(
            f"Aucun des {MAX_RUNS_TO_TRY} derniers runs AROME-OM n'est disponible."
        )

    def fetch_and_save(self, run: datetime, echeance: str) -> str:
        """Télécharge le GRIB2 d'une échéance et le sauvegarde dans data/raw/."""
        response = self._get_with_retry(self._params(run, echeance))
        self._raise_for_status(response)

        filename = f"meteo_raw_run{run:%Y%m%d_%H}_{echeance}.grib2"
        filepath = os.path.join(self.output_dir, filename)
        with open(filepath, "wb") as f:
            f.write(response.content)
        size_mb = len(response.content) / 1_000_000
        logger.info(f"NAMI -> {echeance} sauvegardée : {filepath} ({size_mb:.1f} Mo)")
        return filepath

    def run(self, parse: bool = True) -> list[str]:
        """Point de lancement : téléchargement et parsing de chaque échéance du dernier run."""
        from grib_parser import GribParser

        logger.info(
            f"NAMI -> Début de la collecte AROME-OM ({len(self.echeances)} échéances)..."
        )
        try:
            self.headers = self._get_auth_headers()
            run = self.find_latest_run()
        except Exception as e:
            logger.critical(f"NAMI -> Interruption du pipeline de collecte : {e}")
            raise

        parser = GribParser()
        done, failed = [], []
        for echeance in self.echeances:
            try:
                grib_path = self.fetch_and_save(run, echeance)
                if parse:
                    parser.run(grib_path)
                    if not self.keep_raw:
                        os.remove(grib_path)
                done.append(echeance)
            except Exception as e:  # noqa: BLE001 - une échéance en échec n'arrête pas les autres
                logger.error(f"NAMI -> Échec de l'échéance {echeance} : {e}")
                failed.append(echeance)
            time.sleep(PAUSE_BETWEEN_REQUESTS)

        logger.info(
            f"NAMI -> Collecte terminée : {len(done)}/{len(self.echeances)} échéances"
            + (f" (échecs : {', '.join(failed)})" if failed else "")
        )
        if not done:
            raise RuntimeError("Aucune échéance n'a pu être collectée.")
        return done


# Point d'entrée du script si exécuté directement --#
if __name__ == "__main__":
    try:
        NamiMeteoCollector().run()
    except Exception:  # noqa: BLE001
        sys.exit(1)