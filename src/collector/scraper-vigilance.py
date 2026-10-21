import json
import logging
from datetime import datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup

# Configuration du journal de bord (logging) pour la traçabilité MLOps
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s"
)
logger = logging.getLogger("VigilanceScraper")

class VigilanceScraper:
    """
    Scraper orienté objet pour l'extraction des communiqués de la Préfecture de La Réunion 
    via le design system DSFR (Source 3 - Projet NAMI).
    """
    def __init__(self, 
                 target_url: str, 
                 output_dir: str = "data/raw", 
                 card_selector: str = ".fr-card", 
                 title_selector: str = "h3, h2, a", 
                 content_selector: str =".fr-card__desc, p" 
    ):
                self.target_url = target_url
                self.output_dir = Path(output_dir)
                self.card_selector = card_selector
                self.title_selector = title_selector
                self.content_selector = content_selector
                self.output_dir.mkdir(parents=True, exist_ok=True)
        
        
    def fetch_page(self) -> str:
        """Récupère le contenu HTML de la page cible avec gestion rigoureuse des erreurs."""
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) NAMI-MLOps-Agent/1.0"
        }
        try:
            logger.info(f"Début de la requête HTTP vers la source : {self.target_url}")
            response = requests.get(self.target_url, headers=headers, timeout=15)
            response.raise_for_status()
            logger.info("Requête HTTP réussie avec succès.")
            return response.text
            
        except requests.exceptions.HTTPError as e:
            logger.error(f"Erreur HTTP [{e.response.status_code}] survenue sur {self.target_url}")
            raise
        except requests.exceptions.Timeout:
            logger.error(f"Délai d'attente dépassé (Timeout) lors de la connexion à {self.target_url}")
            raise
        except requests.exceptions.RequestException as e:
            logger.error(f"Erreur réseau critique inattendue : {e}")
            raise

    def parse_content(self, html_content: str) -> dict:
        """Parse le contenu HTML en ciblant les cartes DSFR de la préfecture."""
        soup = BeautifulSoup(html_content, "html.parser")
        
        extracted_data = {
            "extraction_timestamp": datetime.now().isoformat(),
            "source_url": self.target_url,
            "status": "card_found",
            "communiques": []
        }
        
        # Ciblage des cartes DSFR validées par le test
        cards = soup.select(self.card_selector)
        
        if not cards:
            logger.warning("Aucun élément correspondant au sélecteur '%s'.", self.card_selector)
            extracted_data["status"] = "no_matching_cards"
            return extracted_data

        for card in cards:
            title_elem = card.select_one(self.title_selector)
            title = title_elem.get_text(" ", strip=True) if title_elem else "Titre non disponible"

            content_elem = card.select_one(self.content_selector)
            content = content_elem.get_text(" ", strip=True) if content_elem else "Contenu non disponible"

            extracted_data["communiques"].append({
                "title": title,
                "content": content,
            })
                
        logger.info(f"Extraction et parsing terminés : {len(extracted_data['communiques'])} communiqué(s) récupéré(s).")
        return extracted_data

    def save_raw_data(self, data: dict) -> Path:
        """Sauvegarde les données brutes collectées au format JSON dans data/raw/."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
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
        html_content = self.fetch_page()
        parsed_data = self.parse_content(html_content)
        output_file = self.save_raw_data(parsed_data)
        logger.info("Pipeline de scraping exécuté de bout en bout avec succès.")
        return output_file

if __name__ == "__main__":
    TARGET_URL = "https://www.reunion.gouv.fr/Actualites/Communiques-de-presse"
    scraper = VigilanceScraper(target_url=TARGET_URL)
    scraper.run()