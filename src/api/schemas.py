"""Formats des réponses de l'API (affichés dans la documentation OpenAPI)."""

from pydantic import BaseModel


class Commune(BaseModel):
    insee_code: str
    nom_commune: str
    latitude: float | None
    longitude: float | None