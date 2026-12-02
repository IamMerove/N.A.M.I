"""Authentification des agents : mots de passe (bcrypt) et tokens JWT."""

import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import text

from src.api.database import get_connection

load_dotenv()

JWT_SECRET = os.getenv("NAMI_JWT_SECRET")
if not JWT_SECRET:
    raise EnvironmentError("Variable NAMI_JWT_SECRET absente : renseignez-la dans le fichier .env")  # noqa: UP024
JWT_ALGORITHME = "HS256"
DUREE_TOKEN = timedelta(minutes=30)

# Indique à FastAPI (et à la documentation) où obtenir un token
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


def hasher_mot_de_passe(mot_de_passe: str) -> str:
    """Empreinte bcrypt du mot de passe : c'est elle qu'on stocke, jamais le mot de passe."""
    return bcrypt.hashpw(mot_de_passe.encode(), bcrypt.gensalt()).decode()


def verifier_mot_de_passe(mot_de_passe: str, empreinte: str) -> bool:
    """Compare un mot de passe saisi avec l'empreinte stockée."""
    try:
        return bcrypt.checkpw(mot_de_passe.encode(), empreinte.encode())
    except ValueError:  # empreinte invalide en base
        return False


def creer_token(utilisateur_id: int) -> str:
    """Token JWT signé, valable 30 minutes."""
    contenu = {"sub": str(utilisateur_id), "exp": datetime.now(timezone.utc) + DUREE_TOKEN}  # noqa: UP017
    return jwt.encode(contenu, JWT_SECRET, algorithm=JWT_ALGORITHME)


def utilisateur_connecte(token: str = Depends(oauth2_scheme), conn=Depends(get_connection)):  # noqa: B008
    """Vérifie le token joint à la requête et renvoie l'agent connecté (sinon erreur 401)."""
    erreur = HTTPException(
        status_code=401,
        detail="Token invalide ou expiré",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        contenu = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHME])
    except jwt.InvalidTokenError:
        raise erreur

    utilisateur = conn.execute(text("""
        SELECT utilisateur_id, nom, prenom, email, role
        FROM utilisateur WHERE utilisateur_id = :id AND actif
    """), {"id": int(contenu["sub"])}).mappings().first()
    if utilisateur is None:
        raise erreur
    return utilisateur

def id_depuis_token(token: str) -> int | None:
    """Identifiant de l'agent contenu dans un token, ou None si le token est absent ou invalide."""
    try:
        return int(jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHME])["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        return None

    
