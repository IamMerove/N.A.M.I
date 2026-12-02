"""Tests de l'API REST (C5) : authentification, données, erreurs.

Pré-requis : le conteneur nami_db est démarré et le fichier .env est renseigné.
Lancement : uv run pytest
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from src.api.database import engine
from src.api.main import app
from src.api.security import hasher_mot_de_passe

EMAIL = "pytest@exemple.test"
MOT_DE_PASSE = "motdepasse-de-test"

client = TestClient(app)


@pytest.fixture(scope="module")
def token():
    """Crée un compte de test, renvoie son token, puis supprime le compte à la fin."""
    with engine.begin() as conn:
        conn.execute(text("""
            INSERT INTO utilisateur (nom, prenom, email, mot_de_passe_hash, organisme_id)
            VALUES ('Test', 'Pytest', :email, :hash, 1)
            ON CONFLICT (email) DO NOTHING
        """), {"email": EMAIL, "hash": hasher_mot_de_passe(MOT_DE_PASSE)})

    reponse = client.post("/token", data={"username": EMAIL, "password": MOT_DE_PASSE})
    yield reponse.json()["access_token"]

    with engine.begin() as conn:
        conn.execute(text("DELETE FROM utilisateur WHERE email = :email"), {"email": EMAIL})


def entete(token):
    return {"Authorization": f"Bearer {token}"}


def test_donnees_refusees_sans_token():
    assert client.get("/communes").status_code == 401


def test_connexion_refusee_avec_mauvais_mot_de_passe(token):
    reponse = client.post("/token", data={"username": EMAIL, "password": "faux"})
    assert reponse.status_code == 401


def test_liste_des_communes(token):
    reponse = client.get("/communes", headers=entete(token))
    assert reponse.status_code == 200
    assert len(reponse.json()) == 24


def test_commune_inconnue(token):
    reponse = client.get("/communes/99999/previsions", headers=entete(token))
    assert reponse.status_code == 404


def test_limite_trop_grande_refusee(token):
    reponse = client.get("/communiques?limite=500", headers=entete(token))
    assert reponse.status_code == 422


def test_mon_compte_sans_mot_de_passe(token):
    compte = client.get("/moi", headers=entete(token)).json()
    assert compte["email"] == EMAIL
    assert "mot_de_passe_hash" not in compte

def test_liste_des_refuges(token):
    reponse = client.get("/refuges", headers=entete(token))
    assert reponse.status_code == 200
    assert len(reponse.json()) == 6


def test_refuges_ouverts_seulement(token):
    reponse = client.get("/refuges?ouverts=true", headers=entete(token))
    assert all(refuge["statut"] == "OPERATIONNEL" for refuge in reponse.json())


def test_routes_risque_avec_communes(token):
    reponse = client.get("/routes-risque", headers=entete(token))
    assert reponse.status_code == 200
    assert reponse.json()[0]["communes"] == ["La Possession", "Saint-Denis"]