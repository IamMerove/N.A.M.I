"""API REST NAMI : met les données de la base à disposition (C5).

Lancement : uv run uvicorn src.api.main:app --reload
Documentation : http://localhost:8000/docs
"""

from fastapi import Depends, FastAPI
from sqlalchemy import text

from src.api.database import get_connection
from src.api.schemas import Commune

app = FastAPI(
    title="API NAMI",
    description="Données météo, cyclones et communiqués pour La Réunion.",
    version="0.1.0",
)


@app.get("/communes", response_model=list[Commune], tags=["Territoire"])
def lister_communes(conn=Depends(get_connection)):  # noqa: B008
    """Liste des 24 communes de La Réunion."""
    resultat = conn.execute(text(
        "SELECT insee_code, nom_commune, latitude, longitude FROM commune ORDER BY insee_code"
    ))
    return resultat.mappings().all()