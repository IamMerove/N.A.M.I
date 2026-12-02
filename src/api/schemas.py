"""Formats des réponses de l'API (affichés dans la documentation OpenAPI)."""

from datetime import date, datetime

from pydantic import BaseModel


class Commune(BaseModel):
    insee_code: str
    nom_commune: str
    latitude: float | None
    longitude: float | None

class Refuge(BaseModel):
    refuge_id: int
    nom_refuge: str
    capacite_accueil: int
    statut: str
    insee_code: str
    nom_commune: str
    latitude: float | None
    longitude: float | None


class RouteRisque(BaseModel):
    route_id: int
    nom_route: str
    niveau_risque: str
    zone_critique: str | None
    communes: list[str]

class Prevision(BaseModel):
    run_id: str
    echeance_h: int
    prevision_utc: datetime
    temperature_moy_c: float | None
    humidite_moy_pct: float | None
    vent_moy_kmh: float | None
    rafale_max_kmh: float | None
    pluie_intervalle_mm: float | None
    pluie_cumul_mm: float | None


class Cyclone(BaseModel):
    cyclone_id: str
    nom_cyclone: str | None


class PositionCyclone(BaseModel):
    date_observation: datetime
    type_systeme: str | None
    latitude: float
    longitude: float
    vent_max_kt: float | None
    pression_hpa: float | None


class CommuniqueResume(BaseModel):
    communique_id: int
    titre: str
    date_publication: date | None
    url: str
    est_meteo: bool


class Communique(CommuniqueResume):
    contenu: str | None

class Token(BaseModel):
    access_token: str
    token_type: str


class Utilisateur(BaseModel):
    utilisateur_id: int
    nom: str
    prenom: str
    email: str
    role: str