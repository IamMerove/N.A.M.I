import json
import logging
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Configuration du journal de bord (logging) pour la traçabilité MLOps
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s"
)
logger = logging.getLogger("VigilanceScraper")

DATE_PATTERN = re.compile(r"(\d{2})/(\d{2})/(\d{4})")


class VigilanceScraper:
    """
    Scraper orienté objet pour l'extraction des communiqués de la Préfecture de La Réunion
    via le design system DSFR (Source 3 - Projet NAMI).

    Étape 1 : la page de liste fournit le titre, le lien et la date de chaque communiqué.
    Étape 2 : la page de détail de chaque communiqué fournit son texte complet.
    """

    HEADERS = {  # noqa: RUF012
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) NAMI-MLOps-Agent/1.0"
    }

    def __init__(
        self,
        target_url: str,
        output_dir: str = "data/raw",
        card_selector: str = ".fr-card",
        title_selector: str = ".fr-card__title",
        link_selector: str = "a.fr-card__link",
        date_selector: str = ".fr-card__detail",
        body_selector: str = "main .fr-col-12",
        max_pages: int = 1,
        page_debut: int = 1,
        delay_seconds: float = 1.0,
    ):
        self.target_url = target_url
        self.output_dir = Path(output_dir)
        self.card_selector = card_selector
        self.title_selector = title_selector
        self.link_selector = link_selector
        self.date_selector = date_selector
        self.body_selector = body_selector
        self.max_pages = max_pages
        self.page_debut = page_debut
        self.delay_seconds = delay_seconds
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.session = self._build_session()

    def _build_session(self) -> requests.Session:
        """Session HTTP réutilisée, avec nouvelles tentatives et attente croissante.

        Le serveur de la Préfecture coupe parfois la connexion quand les requêtes
        s'enchaînent : on réessaie jusqu'à 5 fois (attentes de 2, 4, 8, 16, 32 s),
        y compris sur les codes 429 et 5xx, en respectant l'en-tête Retry-After.
        """
        retry = Retry(
            total=5,
            backoff_factor=2,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"],
            respect_retry_after_header=True,
        )
        session = requests.Session()
        session.headers.update(self.HEADERS)
        session.mount("https://", HTTPAdapter(max_retries=retry))
        session.mount("http://", HTTPAdapter(max_retries=retry))
        return session

    def fetch_page(self, url: str | None = None) -> str:
        """Récupère le contenu HTML d'une page avec gestion rigoureuse des erreurs."""
        url = url or self.target_url
        try:
            logger.info(f"Requête HTTP vers : {url}")
            response = self.session.get(url, timeout=15)
            response.raise_for_status()
            return response.text

        except requests.exceptions.HTTPError as e:
            logger.error(f"Erreur HTTP [{e.response.status_code}] survenue sur {url}")
            raise
        except requests.exceptions.Timeout:
            logger.error(f"Délai d'attente dépassé (Timeout) lors de la connexion à {url}")
            raise
        except requests.exceptions.RequestException as e:
            logger.error(f"Erreur réseau critique inattendue : {e}")
            raise

    @staticmethod
    def _parse_date(text: str) -> str | None:
        """Convertit 'Publié le 17/11/2026' en date ISO '2026-11-17'."""
        match = DATE_PATTERN.search(text)
        if not match:
            return None
        day, month, year = match.groups()
        return f"{year}-{month}-{day}"

    def parse_list(self, html_content: str) -> list[dict]:
        """Parse une page de liste : un dictionnaire par carte DSFR."""
        soup = BeautifulSoup(html_content, "html.parser")
        cards = soup.select(self.card_selector)
        if not cards:
            logger.warning("Aucun élément correspondant au sélecteur '%s'.", self.card_selector)
            return []

        communiques = []
        for card in cards:
            title_elem = card.select_one(self.title_selector)
            link_elem = card.select_one(self.link_selector)
            date_elem = card.select_one(self.date_selector)

            communiques.append({
                "title": title_elem.get_text(" ", strip=True) if title_elem else None,
                "url": urljoin(self.target_url, link_elem["href"]) if link_elem else None,
                "date_publication": self._parse_date(date_elem.get_text()) if date_elem else None,
                "content": None,
            })
        return communiques

    def parse_detail(self, html_content: str) -> str | None:
        """Extrait le texte complet d'un communiqué (paragraphes et listes du corps)."""
        soup = BeautifulSoup(html_content, "html.parser")
        body = soup.select_one(self.body_selector)
        if not body:
            return None
        blocks = [
            elem.get_text(" ", strip=True)
            for elem in body.find_all(["p", "ul"], recursive=False)
        ]
        text = "\n".join(b for b in blocks if b)
        return text or None

    def collect(self) -> dict:
        """Parcourt les pages de liste puis les pages de détail."""
        extracted_data = {
            "extraction_timestamp": datetime.now().isoformat(),
            "source_url": self.target_url,
            "status": "ok",
            "communiques": [],
        }

        for page in range(self.page_debut - 1, self.page_debut - 1 + self.max_pages):
            page_url = (
                self.target_url if page == 0
                else f"{self.target_url}/(offset)/{page * 10}"
            )
            if page > self.page_debut - 1:
                time.sleep(self.delay_seconds)  # politesse envers le serveur
            try:
                items = self.parse_list(self.fetch_page(page_url))
            except requests.exceptions.RequestException:
                # On garde les pages déjà lues plutôt que de tout perdre.
                extracted_data["status"] = "partial"
                logger.warning(
                    f"Pagination interrompue à la page {page + 1} ; "
                    f"on continue avec {len(extracted_data['communiques'])} communiqué(s)."
                )
                break
            if not items:
                break
            extracted_data["communiques"].extend(items)

        if not extracted_data["communiques"]:
            extracted_data["status"] = "no_matching_cards"
            return extracted_data

        nb_errors = 0
        for item in extracted_data["communiques"]:
            if not item["url"]:
                continue
            time.sleep(self.delay_seconds)  # politesse envers le serveur
            try:
                item["content"] = self.parse_detail(self.fetch_page(item["url"]))
            except requests.exceptions.RequestException:
                nb_errors += 1  # déjà journalisé ; on continue avec les autres communiqués

        if nb_errors:
            extracted_data["status"] = "partial"
            logger.warning(f"{nb_errors} communiqué(s) sans texte suite à une erreur réseau.")

        logger.info(
            f"Extraction terminée : {len(extracted_data['communiques'])} communiqué(s) récupéré(s)."
        )
        return extracted_data

    def save_raw_data(self, data: dict) -> Path:
        """Sauvegarde les données brutes collectées au format JSON dans data/raw/."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = self.output_dir / f"prefecture_communiques_raw_{timestamp}.json"

        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
            logger.info(f"Données brutes sauvegardées avec succès dans : {file_path}")
            return file_path
        except OSError as e:
            logger.error(f"Erreur d'écriture sur le disque lors de la sauvegarde : {e}")
            raise

    def run(self) -> Path:
        """Point d'entrée principal du pipeline d'extraction."""
        logger.info("Lancement du pipeline de scraping (Source 3).")
        output_file = self.save_raw_data(self.collect())
        logger.info("Pipeline de scraping exécuté de bout en bout avec succès.")
        return output_file


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Scraper des communiqués de la Préfecture (Source 3)")
    parser.add_argument("--max-pages", type=int, default=1,
                        help="nombre de pages de liste (10 communiqués par page) ; 77 = toute l'archive depuis 2016")
    parser.add_argument("--delay", type=float, default=1.0,
                        help="pause en secondes entre deux requêtes (augmenter si le serveur coupe la connexion)")
    parser.add_argument("--page-debut", type=int, default=1,
                        help="première page de liste à lire (1 = communiqués les plus récents)")
    args = parser.parse_args()

    TARGET_URL = "https://www.reunion.gouv.fr/Actualites/Communiques-de-presse"
    try:
        VigilanceScraper(
            target_url=TARGET_URL, max_pages=args.max_pages,
            delay_seconds=args.delay, page_debut=args.page_debut
        ).run()
    except Exception as err:  # noqa: BLE001
        logger.critical(f"Échec critique du scraper : {err}")
        sys.exit(1)
