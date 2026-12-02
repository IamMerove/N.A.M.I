"""Création d'un compte agent, à lancer par un administrateur.

Usage :
    uv run python -m src.api.creer_compte --email jean.agent@piroi.test --nom Agent --prenom Jean --organisme 1
Le mot de passe est demandé au clavier (il n'apparaît pas à l'écran).
"""

import argparse
from getpass import getpass

from sqlalchemy import text

from src.api.database import engine
from src.api.security import hasher_mot_de_passe

parser = argparse.ArgumentParser(description="Création d'un compte agent NAMI")
parser.add_argument("--email", required=True)
parser.add_argument("--nom", required=True)
parser.add_argument("--prenom", required=True)
parser.add_argument("--organisme", type=int, required=True, help="organisme_id (1 = PIROI, 2 = Préfecture, 3 = SDIS)")
parser.add_argument("--role", default="LECTEUR", choices=["ADMIN", "OPERATEUR", "LECTEUR"])
args = parser.parse_args()

mot_de_passe = getpass("Mot de passe (8 caractères minimum) : ")
if len(mot_de_passe) < 8:
    raise SystemExit("Mot de passe trop court.")

with engine.begin() as conn:
    conn.execute(text("""
        INSERT INTO utilisateur (nom, prenom, email, mot_de_passe_hash, role, organisme_id)
        VALUES (:nom, :prenom, :email, :hash, :role, :organisme)
    """), {"nom": args.nom, "prenom": args.prenom, "email": args.email,
           "hash": hasher_mot_de_passe(mot_de_passe), "role": args.role, "organisme": args.organisme})
print(f"Compte créé : {args.email}")