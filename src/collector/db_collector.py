import logging
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# Chargement des variables d'environnement
load_dotenv()

# Configuration de la traçabilité (logging)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - [%(levelname)s] - %(name)s - %(message)s"
)
logger = logging.getLogger("PostgreSQLCollector")

class PostgreSQLCollector:
    """
    Collecteur orienté objet pour l'extraction des données géographiques et des risques
    climatiques depuis une base de données PostgreSQL / PostGIS (Source 4 - NAMI).
    """

    def __init__(self):
        self.db_url = os.getenv("DATABASE_URL")
        if not self.db_url:
            raise EnvironmentError(
                "Variable DATABASE_URL absente : renseignez-la dans le fichier .env"
            )
        self.engine = None
        self.output_dir = Path("data/raw")

        # S'assure que le dossier de destination des données brutes existe
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def connect(self):
        """Etablit la connexion"""
        try:
            logger.info("Connexion à la base de donnée PostgreSQL/PostGIS en cours...")
            self.engine = create_engine(self.db_url)
            # Test effectif de la connexion
            with self.engine.connect() as connection:  # noqa: F841
                logger.info("Connexion établie avec succé.")
        except Exception as e:
            logger.error(f"Erreur critique lors de la connexion à la base de données: {e}")
            raise

    def extract_data(self, query: str, query_name: str) -> pd.DataFrame:
        """Exécute une requete SQL d'extraction de manière robuste
        """
        if not self.engine:
            self.connect()

        logger.info(f"Exécution de la requête d'extraction : '{query_name}'")
        try:
            with self.engine.connect() as connection:
                # Utilisation de text() pour sécuriser l'éxecution de la requête SQL
                df = pd.read_sql(text(query), connection)
                logger.info(f"Extraction réussie pour '{query_name}' : {len(df)} lignes récupérées.")
                return df
        except Exception as e:
            logger.error(f"Echec de l'exécution de la requete '{query_name}' : {e}")
            raise

    def save_raw_data(self, df : pd.DataFrame, filename: str):
        """Sauvegarde les données brutes extraites au format tabulaire dans data/raw/.
        """
        output_path =  self.output_dir / filename
        try:
            df.to_csv(output_path, index=False, encoding= 'utf-8')
            logger.info(f"Données brutes sauvegardées avec succés : {output_path}")
        except Exception as e:
            logger.error(f"Erreur lors de la sauvgarde du fichier {filename} : {e}")
            raise

    def run(self):
        """Point de lancement principal (Pipeline d'extraction de la Source 4).
        """
        logger.info("Démarrage du processus de collecte de la Source 4 (PostgreSQL/PostGIS).")

        try:
            # 1. Référentiel géographique des communes de La Réunion
            # Documentation C2 : Filtrage strict sur le code département 974

            query_communes = """
                SELECT insee_code, nom_commune, code_departement 
                FROM commune
                WHERE code_departement = '974';
            """
            df_communes = self.extract_data(query_communes, "Référentiel_Communes")
            self.save_raw_data(df_communes, "communes_reunion.csv")

            # 2. Cartographie des axes routiers à haut risque
            # Documentation C2 : Filtrage par liste de tronçons critiques identifiés dans le projet NAMI

            query_routes ="""
                SELECT route_id, nom_route, niveau_risque, zone_critique 
                FROM route_risque
                WHERE nom_route IN ('RN5 Route de Cilaos', 'RD48 Route de Salazie', 'RN1 Route du Littoral');
            """ 
            df_routes = self.extract_data(query_routes, "Axes_Routiers_Haut_Risque")
            self.save_raw_data(df_routes, "routes_haut_risque.csv")

            # 3. Localisation des refuges sécurisés
            # Documentation C2 : Sélection conditionnelle des refuges opérationnels en cas d'alerte

            query_refuges = """
            SELECT r.refuge_id, r.nom_refuge, r.capacite_accueil,
                    c.nom_commune AS commune, r.statut
            FROM refuge r
            JOIN commune c ON r.insee_code = c.insee_code
            WHERE r.statut = 'OPERATIONNEL';
            """
            df_refuges = self.extract_data(query_refuges, 'Refuges_Securises')
            self.save_raw_data(df_refuges, "refuge_securises.csv")

            logger.info("Processur de collecte de la Source 4 terminé intégralement avec succés.")

        except Exception as e:
            logger.critical(f"Arrêt anormal du collecteur PostgreSQL en raison d'un erreur : {e}")
            raise

if __name__ == "__main__":
    collector = PostgreSQLCollector()
    collector.run()