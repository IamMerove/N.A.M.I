"""Test d'appel d'outils pour le benchmark des LLM (C7).

Envoie les mêmes questions en français à chaque service, avec des outils NAMI
simulés (données fictives), et vérifie :
- que le bon outil est appelé avec les bons arguments ;
- la réponse finale en français une fois le résultat de l'outil fourni ;
- le temps de réponse.

Les trois services utilisent le même format d'API (chat completions de type
OpenAI), donc une seule fonction suffit.

Usage : uv run python scripts/benchmark_llm.py [--service mistral|gemini|ollama]
Résultats : docs/benchmark/resultats_test_llm.md
"""

import argparse
import json
import os
import time
from datetime import datetime
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

SERVICES = {
    "mistral": {
        "url": "https://api.mistral.ai/v1/chat/completions",
        "modele": "mistral-small-latest",
        "cle": "MISTRAL_API_KEY",
    },
    "gemini": {
        "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        "modele": "gemini-3.5-flash-lite",
        "cle": "GEMINI_API_KEY",
    },
    "ollama": {
        "url": "http://localhost:11434/v1/chat/completions",
        "modele": "llama3.1:8b",
        "cle": None,
    },
}

CONSIGNE = (
    "Tu es l'assistant NAMI, qui aide les agents de gestion de crise à suivre les risques "
    "climatiques à La Réunion. Réponds en français, de façon courte. Utilise les outils pour "
    "obtenir les données, cite la source de chaque information (nom de l'outil ou du communiqué) "
    "et dis clairement quand tu ne sais pas. N'invente jamais de données."
)


def outil(nom, description, proprietes, requis):
    return {
        "type": "function",
        "function": {
            "name": nom,
            "description": description,
            "parameters": {"type": "object", "properties": proprietes, "required": requis},
        },
    }


OUTILS = [
    outil(
        "previsions_commune",
        "Prévisions météo (vent, pluie, température) d'une commune de La Réunion pour une échéance donnée.",
        {
            "commune": {"type": "string", "description": "Nom de la commune"},
            "echeance_h": {"type": "integer", "description": "Échéance en heures (3 à 48, par pas de 3)"},
        },
        ["commune", "echeance_h"],
    ),
    outil(
        "refuges",
        "Liste des refuges (centres d'hébergement d'urgence) d'une commune.",
        {
            "commune": {"type": "string", "description": "Nom de la commune"},
            "ouverts": {"type": "boolean", "description": "true pour n'avoir que les refuges ouverts"},
        },
        ["commune"],
    ),
    outil(
        "routes_risque",
        "Routes à risque (éboulement, inondation) qui traversent une commune.",
        {"commune": {"type": "string", "description": "Nom de la commune"}},
        ["commune"],
    ),
    outil(
        "cyclones",
        "Informations sur un cyclone (catégorie, trajectoire) à partir de son nom.",
        {"nom": {"type": "string", "description": "Nom du cyclone"}},
        ["nom"],
    ),
    outil(
        "rechercher_communiques",
        "Recherche dans les communiqués de la Préfecture de La Réunion.",
        {"recherche": {"type": "string", "description": "Sujet recherché"}},
        ["recherche"],
    ),
]

# Résultats simulés renvoyés au modèle (données fictives)
RESULTATS_OUTILS = {
    "previsions_commune": {"commune": "Saint-Pierre", "echeance_h": 24, "vent_rafales_kmh": 95, "pluie_mm": 42, "temperature_c": 24},
    "refuges": [{"nom": "Gymnase de Bras-Fusil", "capacite": 150, "ouvert": True}, {"nom": "École Joseph Hubert", "capacite": 80, "ouvert": True}],
    "routes_risque": [{"route": "RD48 route de Salazie", "risque": "éboulement", "niveau": "élevé"}],
    "cyclones": {"nom": "Belal", "annee": 2024, "categorie_max": "cyclone tropical intense", "passage_reunion": "15/01/2024"},
    "rechercher_communiques": [{"id": 12, "titre": "Passage en alerte orange cyclonique", "date": "14/01/2024", "extrait": "Les établissements scolaires sont fermés et la population doit se préparer."}],
}

# Question, outil attendu, arguments attendus (None = aucun outil attendu)
QUESTIONS = [
    ("Quels refuges sont ouverts à Saint-Benoît ?", "refuges", {"commune": "Saint-Benoît", "ouverts": True}),
    ("Quelles rafales de vent sont prévues à Saint-Pierre dans 24 heures ?", "previsions_commune", {"commune": "Saint-Pierre", "echeance_h": 24}),
    ("Y a-t-il des routes à risque à Salazie ?", "routes_risque", {"commune": "Salazie"}),
    ("Qu'a dit la Préfecture au sujet de l'alerte orange cyclonique ?", "rechercher_communiques", None),
    ("Bonjour, que peux-tu faire pour moi ?", None, None),
]


def appeler(service, messages):
    conf = SERVICES[service]
    entetes = {"Content-Type": "application/json"}
    if conf["cle"]:
        entetes["Authorization"] = f"Bearer {os.environ[conf['cle']]}"
    corps = {"model": conf["modele"], "messages": messages, "tools": OUTILS, "temperature": 0}
    reponse = requests.post(conf["url"], headers=entetes, json=corps, timeout=120)
    reponse.raise_for_status()
    return reponse.json()["choices"][0]["message"]


def verifier(appel, outil_attendu, args_attendus):
    """Renvoie (ok, commentaire)."""
    if outil_attendu is None:
        return (appel is None, "aucun outil appelé" if appel is None else f"outil inutile : {appel['name']}")
    if appel is None:
        return (False, "aucun outil appelé")
    if appel["name"] != outil_attendu:
        return (False, f"mauvais outil : {appel['name']}")
    if args_attendus:
        for cle, valeur in args_attendus.items():
            # comparaison en texte : "24" et 24 sont acceptés (l'API convertit), mais pas une faute d'accent
            if str(appel["arguments"].get(cle)).lower() != str(valeur).lower():
                return (False, f"argument {cle} = {appel['arguments'].get(cle)!r}")
    return (True, "bon outil, bons arguments")


def tester(service):
    lignes = []
    for question, outil_attendu, args_attendus in QUESTIONS:
        messages = [{"role": "system", "content": CONSIGNE}, {"role": "user", "content": question}]
        debut = time.perf_counter()
        try:
            message = appeler(service, messages)
            appel = None
            if message.get("tool_calls"):
                tc = message["tool_calls"][0]
                appel = {"name": tc["function"]["name"], "arguments": json.loads(tc["function"]["arguments"] or "{}")}
                # 2e tour : on renvoie le résultat simulé de l'outil pour obtenir la réponse finale
                messages.append({"role": "assistant", "content": message.get("content") or "", "tool_calls": [tc]})
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.get("id", "appel_1"),
                    "name": tc["function"]["name"],
                    "content": json.dumps(RESULTATS_OUTILS.get(appel["name"], {}), ensure_ascii=False),
                })
                message = appeler(service, messages)
            duree = time.perf_counter() - debut
            ok, commentaire = verifier(appel, outil_attendu, args_attendus)
            reponse = (message.get("content") or "").strip()
        except Exception as erreur:  # noqa: BLE001 - on note l'erreur et on continue
            duree = time.perf_counter() - debut
            ok, commentaire, appel, reponse = False, f"erreur : {erreur}", None, ""
        print(f"[{service}] {'OK ' if ok else 'KO '} {duree:5.1f} s  {question}  -> {commentaire}")
        lignes.append({"question": question, "ok": ok, "commentaire": commentaire, "appel": appel, "duree": duree, "reponse": reponse})
        if service == "gemini":
            time.sleep(5)  # limites de requêtes de l'offre gratuite
    return lignes


def ecrire_rapport(resultats):
    fichier = Path("docs/benchmark/resultats_test_llm.md")
    texte = [
        "# Résultats du test d'appel d'outils (C7)",
        "",
        f"Test lancé le {datetime.now():%d/%m/%Y à %H:%M} avec scripts/benchmark_llm.py (outils NAMI simulés, température 0).",
        "",
        "## Synthèse",
        "",
        "| Service | Modèle | Bons appels d'outils | Temps moyen (s) |",
        "|---|---|---|---|",
    ]
    for service, lignes in resultats.items():
        nb_ok = sum(ligne["ok"] for ligne in lignes)
        moyenne = sum(ligne["duree"] for ligne in lignes) / len(lignes)
        texte.append(f"| {service} | {SERVICES[service]['modele']} | {nb_ok}/{len(lignes)} | {moyenne:.1f} |")
    for service, lignes in resultats.items():
        texte += ["", f"## {service} ({SERVICES[service]['modele']})", ""]
        for ligne in lignes:
            texte += [
                f"### {ligne['question']}",
                "",
                f"- Résultat : {'OK' if ligne['ok'] else 'KO'} ({ligne['commentaire']}), {ligne['duree']:.1f} s",
                f"- Outil appelé : {json.dumps(ligne['appel'], ensure_ascii=False) if ligne['appel'] else 'aucun'}",
                "- Réponse :",
                "",
                *[f"> {ligne_reponse}" for ligne_reponse in (ligne["reponse"] or "(vide)").splitlines()],
                "",
            ]
    fichier.write_text("\n".join(texte), encoding="utf-8")
    print(f"Rapport écrit dans {fichier}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Test d'appel d'outils des LLM (benchmark C7)")
    parser.add_argument("--service", choices=SERVICES, action="append", help="service à tester (par défaut : tous)")
    args = parser.parse_args()
    services = args.service or list(SERVICES)
    ecrire_rapport({service: tester(service) for service in services})
