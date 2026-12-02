"""API REST NAMI : met les données de la base à disposition (C5).

Lancement : uv run uvicorn src.api.main:app --reload
Documentation : http://localhost:8000/docs
"""

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import RedirectResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import text

from src.api.database import get_connection
from src.api.schemas import (
    Commune,
    Communique,
    CommuniqueResume,
    Cyclone,
    PositionCyclone,
    Prevision,
    Token,
    Utilisateur,
)
from src.api.security import creer_token, utilisateur_connecte, verifier_mot_de_passe

app = FastAPI(
    title="API NAMI",
    description="Données météo, cyclones et communiqués pour La Réunion.",
    version="0.1.0",
)

@app.get("/", include_in_schema=False)
def accueil():
    """Redirige la racine vers la documentation."""
    return RedirectResponse(url="/docs")

@app.post("/token", response_model=Token, tags=["Authentification"])
def se_connecter(formulaire: OAuth2PasswordRequestForm = Depends(), conn=Depends(get_connection)):  # noqa: B008
    """Connexion d'un agent (email + mot de passe) : renvoie un token valable 30 minutes."""
    utilisateur = conn.execute(text("""
        SELECT utilisateur_id, mot_de_passe_hash FROM utilisateur
        WHERE email = :email AND actif
    """), {"email": formulaire.username}).mappings().first()

    # Même message que l'email soit inconnu ou le mot de passe faux : on ne révèle rien
    if utilisateur is None or not verifier_mot_de_passe(formulaire.password, utilisateur["mot_de_passe_hash"]):
        raise HTTPException(status_code=401, detail="Email ou mot de passe incorrect")

    # Date utilisée par la purge RGPD des comptes inactifs
    conn.execute(text(
        "UPDATE utilisateur SET date_derniere_connexion = now() WHERE utilisateur_id = :id"
    ), {"id": utilisateur["utilisateur_id"]})
    conn.commit()

    return {"access_token": creer_token(utilisateur["utilisateur_id"]), "token_type": "bearer"}


@app.get("/moi", response_model=Utilisateur, tags=["Authentification"])
def mon_compte(utilisateur=Depends(utilisateur_connecte)):  # noqa: B008
    """Informations du compte connecté."""
    return utilisateur


@app.get("/communes", response_model=list[Commune], tags=["Territoire"], dependencies=[Depends(utilisateur_connecte)])
def lister_communes(conn=Depends(get_connection)):  # noqa: B008
    """Liste des 24 communes de La Réunion."""
    resultat = conn.execute(text(
        "SELECT insee_code, nom_commune, latitude, longitude FROM commune ORDER BY insee_code"
    ))
    return resultat.mappings().all()

@app.get("/communes/{insee_code}/previsions", response_model=list[Prevision], tags=["Prévisions"], dependencies=[Depends(utilisateur_connecte)])
def previsions_commune(insee_code: str, conn=Depends(get_connection)):  # noqa: B008
    """Prévisions du dernier run AROME-OM pour une commune (16 échéances, de +3 h à +48 h)."""
    commune = conn.execute(
        text("SELECT 1 FROM commune WHERE insee_code = :code"), {"code": insee_code}
    ).first()
    if commune is None:
        raise HTTPException(status_code=404, detail="Commune inconnue")

    resultat = conn.execute(text("""
        SELECT p.run_id, p.echeance_h, e.prevision_utc,
               p.temperature_moy_c, p.humidite_moy_pct, p.vent_moy_kmh, p.rafale_max_kmh,
               p.pluie_intervalle_mm, p.pluie_cumul_mm
        FROM prevision_commune p
        JOIN echeance_prevision e ON e.run_id = p.run_id AND e.echeance_h = p.echeance_h
        WHERE p.insee_code = :code
          AND p.run_id = (SELECT max(run_id) FROM run_prevision)
        ORDER BY p.echeance_h
    """), {"code": insee_code})
    return resultat.mappings().all()


@app.get("/cyclones", response_model=list[Cyclone], tags=["Cyclones"], dependencies=[Depends(utilisateur_connecte)])
def lister_cyclones(nom: str | None = None, conn=Depends(get_connection)):  # noqa: B008
    """Liste des cyclones depuis 1987. Filtre facultatif sur le nom (ex. ?nom=belal)."""
    resultat = conn.execute(text("""
        SELECT cyclone_id, nom_cyclone FROM cyclone
        WHERE :nom IS NULL OR nom_cyclone ILIKE :nom
        ORDER BY cyclone_id
    """), {"nom": nom})
    return resultat.mappings().all()


@app.get("/cyclones/{cyclone_id}/positions", response_model=list[PositionCyclone], tags=["Cyclones"], dependencies=[Depends(utilisateur_connecte)])
def positions_cyclone(cyclone_id: str, conn=Depends(get_connection)):  # noqa: B008
    """Trajectoire d'un cyclone : ses positions successives."""
    resultat = conn.execute(text("""
        SELECT date_observation, type_systeme, latitude, longitude, vent_max_kt, pression_hpa
        FROM position_cyclone
        WHERE cyclone_id = :id
        ORDER BY date_observation
    """), {"id": cyclone_id}).mappings().all()
    if not resultat:
        raise HTTPException(status_code=404, detail="Cyclone inconnu")
    return resultat


@app.get("/communiques", response_model=list[CommuniqueResume], tags=["Communiqués"], dependencies=[Depends(utilisateur_connecte)])
def lister_communiques(meteo: bool = False, limite: int = Query(20, ge=1, le=100), conn=Depends(get_connection)):  # noqa: B008
    """Derniers communiqués de la Préfecture. ?meteo=true : seulement ceux liés à la météo."""
    resultat = conn.execute(text("""
        SELECT communique_id, titre, date_publication, url, est_meteo
        FROM communique
        WHERE est_meteo OR NOT :meteo
        ORDER BY date_publication DESC
        LIMIT :limite
    """), {"meteo": meteo, "limite": limite})
    return resultat.mappings().all()


@app.get("/communiques/{communique_id}", response_model=Communique, tags=["Communiqués"], dependencies=[Depends(utilisateur_connecte)])
def lire_communique(communique_id: int, conn=Depends(get_connection)):  # noqa: B008
    """Un communiqué avec son texte complet."""
    resultat = conn.execute(text("""
        SELECT communique_id, titre, date_publication, url, est_meteo, contenu
        FROM communique WHERE communique_id = :id
    """), {"id": communique_id}).mappings().first()
    if resultat is None:
        raise HTTPException(status_code=404, detail="Communiqué introuvable")
    return resultat