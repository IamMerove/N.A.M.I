"""
NAMI - Procédure de tri des données personnelles (RGPD, C4).

Applique les durées de conservation définies dans docs/rgpd/registre_traitements.md :

    1. journal_acces : suppression des lignes de plus de 6 mois
       (l'adresse IP est une donnée personnelle) ;
    2. utilisateur   : suppression des comptes sans connexion depuis 24 mois.
       Les journaux restants du compte sont anonymisés automatiquement
       (clé étrangère journal_acces.utilisateur_id ON DELETE SET NULL) ;
    3. utilisateur   : désactivation des comptes sans connexion depuis 12 mois.

Un compte qui ne s'est jamais connecté est jugé sur sa date de création.

Les trois règles s'exécutent dans une seule transaction : tout est appliqué ou rien.
En mode --dry-run, la transaction est annulée à la fin : on obtient le nombre de
lignes concernées sans rien modifier.

Fréquence : une fois par mois (tâche planifiée, voir le registre).

Usage :
    uv run python -m src.database.rgpd_purge --dry-run   # simulation
    uv run python -m src.database.rgpd_purge             # application
"""

import argparse
import logging
import os
import sys

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - [%(levelname)s] - %(name)s - %(message)s",
)
logger = logging.getLogger("RgpdPurge")

# Durées de conservation (registre des traitements)
CONSERVATION_JOURNAL = "6 months"
INACTIVITE_DESACTIVATION = "12 months"
INACTIVITE_SUPPRESSION = "24 months"

# Dernière activité connue d'un compte
DERNIERE_ACTIVITE = "COALESCE(date_derniere_connexion, date_creation)"

REGLES = [
    (
        "journaux d'accès supprimés (plus de 6 mois)",
        f"""
        DELETE FROM journal_acces
        WHERE date_acces < now() - INTERVAL '{CONSERVATION_JOURNAL}'
        """,
    ),
    # Suppression avant désactivation : un compte à supprimer n'est pas compté deux fois.
    (
        "comptes supprimés (sans connexion depuis 24 mois)",
        f"""
        DELETE FROM utilisateur
        WHERE {DERNIERE_ACTIVITE} < now() - INTERVAL '{INACTIVITE_SUPPRESSION}'
        """,
    ),
    (
        "comptes désactivés (sans connexion depuis 12 mois)",
        f"""
        UPDATE utilisateur SET actif = FALSE
        WHERE actif
          AND {DERNIERE_ACTIVITE} < now() - INTERVAL '{INACTIVITE_DESACTIVATION}'
        """,
    ),
]


class RgpdPurge:
    """Applique les règles de conservation des données personnelles."""

    def __init__(self, engine: Engine | None = None):
        if engine is None:
            db_url = os.getenv("DATABASE_URL")
            if not db_url:
                raise EnvironmentError("Variable DATABASE_URL absente : renseignez-la dans le fichier .env")
            engine = create_engine(db_url)
        self.engine = engine

    def run(self, dry_run: bool = False) -> dict[str, int]:
        """Exécute les règles dans une transaction ; renvoie le nombre de lignes par règle."""
        mode = "SIMULATION (aucune modification)" if dry_run else "APPLICATION"
        logger.info(f"Purge RGPD - {mode}")

        bilan = {}
        with self.engine.connect() as conn:
            transaction = conn.begin()
            try:
                for libelle, requete in REGLES:
                    bilan[libelle] = conn.execute(text(requete)).rowcount
                    logger.info(f"{bilan[libelle]} {libelle}")
            except Exception:
                transaction.rollback()
                raise
            if dry_run:
                transaction.rollback()
            else:
                transaction.commit()

        logger.info("Purge RGPD terminée.")
        return bilan


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Purge RGPD des données personnelles NAMI")
    parser.add_argument("--dry-run", action="store_true",
                        help="compte les lignes concernées sans rien modifier")
    args = parser.parse_args()
    try:
        RgpdPurge().run(dry_run=args.dry_run)
    except Exception as err:  # noqa: BLE001
        logger.critical(f"Échec de la purge RGPD : {err}")
        sys.exit(1)
