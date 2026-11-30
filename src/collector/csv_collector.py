import logging
from pathlib import Path

import pandas as pd

# Configuration de la journalisation professionnelle
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("CSVCollector")


class ClimateCSVCollector:
    def __init__(self, source_path: str | Path, output_dir: str | Path = "data/raw"):
        self.source_path = Path(source_path)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def _load_csv(self) -> pd.DataFrame:
        """Charge le fichier CSV avec une gestion robuste des encodages et des erreurs de parsing."""
        if not self.source_path.exists():
            logger.error(f"Fichier source introuvable : {self.source_path}")
            raise FileNotFoundError(f"Le fichier {self.source_path} n'existe pas.")

        encodings = ["utf-8-sig", "cp1252", "iso-8859-1"]
        for encoding in encodings:
            try:
                logger.info(
                    f"Tentative de lecture du fichier avec l'encodage : {encoding}"
                )
                # engine='python' permet une meilleure tolérance sur certains formats de fichiers CSV
                df = pd.read_csv(
                    self.source_path, encoding=encoding, sep=None, engine="python"
                )
                logger.info("Fichier CSV chargé avec succès.")
                return df
            except UnicodeDecodeError:
                logger.warning(f"Échec de décodage avec l'encodage {encoding}.")
            except pd.errors.ParserError as e:
                logger.error(f"Erreur de syntaxe ou de parsing du format CSV : {e}")
                raise
            except Exception as e:
                logger.error(f"Erreur technique inattendue lors de la lecture : {e}")
                raise

        raise UnicodeError(
            f"Impossible de décoder le fichier {self.source_path} avec les encodages supportés."
        )

    def process_and_store(self, output_filename: str = "cyclones_cleaned.csv") -> Path:
        """
        Exécute le pipeline d'extraction, de nettoyage, de normalisation et de sauvegarde.
        Conforme aux exigences C1 et C3 du référentiel Simplon.
        """
        logger.info("Début du traitement de la Source 2 (CSV Cyclones).")

        # 1. Extraction
        df = self._load_csv()

        # 2. Normalisation des noms de colonnes
        df.columns = [col.strip().lower().replace(" ", "_") for col in df.columns]

        # Mapping spécifique basé sur la structure identifiée (dat -> date, idswi -> cyclone_id)
        # idswi est l'identifiant du système tropical (ex. 01SWI1986), pas une station
        rename_mapping = {
            "dat": "date",
            "idswi": "cyclone_id",
            "ventmax": "max_wind",
            "rafale": "gusts",
            "pression": "pressure",
        }
        df = df.rename(columns=rename_mapping)

        initial_rows = len(df)
        logger.info(f"Nombre de lignes initiales : {initial_rows}")

        # 3. Validation rigoureuse des colonnes critiques (C3)
        required_columns = ["date", "cyclone_id"]
        for col in required_columns:
            if col not in df.columns:
                logger.critical(
                    f"La colonne critique '{col}' est absente du jeu de données."
                )
                raise ValueError(
                    f"Colonne obligatoire manquante : '{col}'. Vérifiez la structure du CSV."
                )

        # 4. Suppression des entrées corrompues ou valeurs manquantes critiques
        df = df.dropna(subset=required_columns)
        dropped_missing = initial_rows - len(df)
        if dropped_missing > 0:
            logger.warning(
                f"Suppression de {dropped_missing} lignes présentant des valeurs manquantes critiques."
            )

        # 5. Normalisation et nettoyage du format temporel
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        invalid_dates = df["date"].isna().sum()
        if invalid_dates > 0:
            df = df.dropna(subset=["date"])
            logger.warning(
                f"Suppression de {invalid_dates} lignes supplémentaires en raison de formats de date invalides."
            )

        # 6. Sauvegarde propre dans data/raw/ sans l'index pandas superflu
        output_file_path = self.output_dir / output_filename
        df.to_csv(output_file_path, index=False, encoding="utf-8")

        logger.info(
            f"Données brutes nettoyées et stockées avec succès dans : {output_file_path}"
        )
        return output_file_path


if __name__ == "__main__":
    import sys

    # Emplacement par défaut du fichier brut téléchargé
    source_file = "data/raw/cyclones-sud-ouest-ocean-indien-1987-2026.csv"

    try:
        collector = ClimateCSVCollector(source_path=source_file)
        collector.process_and_store()
    except Exception as err:  # noqa: BLE001
        logger.critical(f"Échec critique du collecteur CSV : {err}")
        sys.exit(1)
