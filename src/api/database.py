"""Connexion à la base PostgreSQL/PostGIS pour l'API NAMI."""

import os

from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise EnvironmentError("Variable DATABASE_URL absente : renseignez-la dans le fichier .env")

engine = create_engine(DATABASE_URL)


def get_connection():
    """Ouvre une connexion pour la durée d'une requête, puis la referme."""
    with engine.connect() as conn:
        yield conn