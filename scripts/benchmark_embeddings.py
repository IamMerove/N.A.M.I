"""Test de recherche dans les communiqués pour le benchmark des embeddings (C7).

Chaque modèle transforme les 10 communiqués de la Préfecture et des questions en
vecteurs. Pour chaque question, on classe les communiqués par similarité
cosinus et on regarde si le bon communiqué arrive en 1re position (top 1) ou
dans les 3 premiers (top 3).

Les questions sont volontairement formulées autrement que les titres
(ex. « diesel » au lieu de « gazole »).

Usage : uv run python scripts/benchmark_embeddings.py [--modele gemini|bge-m3|nomic]
Résultats : docs/benchmark/resultats_test_embeddings.md
"""

import argparse
import json
import os
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import requests
from dotenv import load_dotenv

load_dotenv()

FICHIER_COMMUNIQUES = "data/raw/prefecture_communiques_raw_20261130_134409.json"
DIMENSION_GEMINI = 768  # pgvector n'indexe pas plus de 2000 dimensions (3072 par défaut chez Gemini)

# Question -> début du titre du communiqué attendu
QUESTIONS = [
    ("Quelles communes manquent d'eau en ce moment ?", "Sécheresse"),
    ("Combien coûte le litre de diesel ce mois-ci ?", "Baisse de 11 centimes"),
    ("Un exercice de secours a-t-il été organisé à l'aéroport ?", "Se préparer"),
    ("Qui est le nouveau secrétaire général pour les affaires régionales ?", "Nomination"),
    ("Que fait l'État contre un restaurant construit illégalement sur la plage ?", "Planch’Alizé"),
    ("Les petits crédits à la consommation sont-ils mieux encadrés ?", "Black Friday"),
    ("Des passeurs de drogue ont-ils été arrêtés à l'arrivée des avions ?", "Lutte contre le narcotrafic"),
    ("Comment un agriculteur peut-il faire reconnaître son projet ?", "Appel à candidatures"),
]


def ollama(modele, textes):
    reponse = requests.post("http://localhost:11434/api/embed", json={"model": modele, "input": textes}, timeout=300)
    reponse.raise_for_status()
    return reponse.json()["embeddings"]


def gemini(textes):
    reponse = requests.post(
        "https://generativelanguage.googleapis.com/v1beta/openai/embeddings",
        headers={"Authorization": f"Bearer {os.environ['GEMINI_API_KEY']}"},
        json={"model": "gemini-embedding-2", "input": textes, "dimensions": DIMENSION_GEMINI},
        timeout=120,
    )
    reponse.raise_for_status()
    return [element["embedding"] for element in reponse.json()["data"]]


# Chaque modèle a sa façon recommandée de présenter les documents et les questions (voir leur documentation)
MODELES = {
    "gemini": {
        "nom": "gemini-embedding-2 (API)",
        "document": lambda titre, texte: f"title: {titre} | text: {texte}",
        "question": lambda q: f"task: search result | query: {q}",
        "encoder": gemini,
    },
    "bge-m3": {
        "nom": "bge-m3 (local, Ollama)",
        "document": lambda titre, texte: f"{titre}\n{texte}",
        "question": lambda q: q,
        "encoder": lambda textes: ollama("bge-m3", textes),
    },
    "nomic": {
        "nom": "nomic-embed-text (local, Ollama)",
        "document": lambda titre, texte: f"search_document: {titre}\n{texte}",
        "question": lambda q: f"search_query: {q}",
        "encoder": lambda textes: ollama("nomic-embed-text", textes),
    },
}


def normaliser(vecteurs):
    vecteurs = np.array(vecteurs, dtype=float)
    return vecteurs / np.linalg.norm(vecteurs, axis=1, keepdims=True)


def tester(cle, communiques):
    modele = MODELES[cle]
    titres = [c["title"] for c in communiques]
    debut = time.perf_counter()
    docs = normaliser(modele["encoder"]([modele["document"](c["title"], c["content"]) for c in communiques]))
    questions = normaliser(modele["encoder"]([modele["question"](q) for q, _ in QUESTIONS]))
    duree = time.perf_counter() - debut

    lignes = []
    for (question, attendu), vecteur in zip(QUESTIONS, questions, strict=True):
        scores = docs @ vecteur  # similarité cosinus (vecteurs normalisés)
        classement = np.argsort(-scores)
        rang = next(i for i, d in enumerate(classement, start=1) if titres[d].startswith(attendu))
        premier = titres[classement[0]]
        bon = next(d for d in classement if titres[d].startswith(attendu))
        # marge : écart entre le bon communiqué et le meilleur des autres (positive = bien séparé)
        marge = float(scores[bon] - max(scores[d] for d in classement if d != bon))
        print(f"[{cle}] rang {rang}  {question}  -> 1er : {premier[:60]}")
        lignes.append({"question": question, "attendu": attendu, "rang": rang, "premier": premier, "marge": marge})
    return {"nom": modele["nom"], "dimension": docs.shape[1], "duree": duree, "lignes": lignes}


def ecrire_rapport(resultats):
    texte = [
        "# Résultats du test des embeddings (C7)",
        "",
        f"Test lancé le {datetime.now():%d/%m/%Y à %H:%M} avec scripts/benchmark_embeddings.py,",
        f"sur les 10 communiqués de la Préfecture collectés le 30/11/2026 et {len(QUESTIONS)} questions.",
        "",
        "La marge est l'écart de similarité entre le bon communiqué et le meilleur des autres :",
        "plus elle est grande, plus le modèle sépare nettement les sujets (négative = mauvais classement).",
        "",
        "## Synthèse",
        "",
        "| Modèle | Dimension | Top 1 | Top 3 | Rang moyen | Marge moyenne | Temps total (s) |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in resultats.values():
        rangs = [ligne["rang"] for ligne in r["lignes"]]
        top1 = sum(rang == 1 for rang in rangs)
        top3 = sum(rang <= 3 for rang in rangs)
        texte.append(
            f"| {r['nom']} | {r['dimension']} | {top1}/{len(rangs)} | {top3}/{len(rangs)} "
            f"| {sum(rangs) / len(rangs):.1f} | {sum(ligne['marge'] for ligne in r['lignes']) / len(rangs):.3f} | {r['duree']:.1f} |"
        )
    for r in resultats.values():
        texte += ["", f"## {r['nom']}", "", "| Question | Rang du bon communiqué | Marge | Communiqué classé 1er |", "|---|---|---|---|"]
        for ligne in r["lignes"]:
            texte.append(f"| {ligne['question']} | {ligne['rang']} | {ligne['marge']:.3f} | {ligne['premier']} |")
    Path("docs/benchmark/resultats_test_embeddings.md").write_text("\n".join(texte) + "\n", encoding="utf-8")
    print("Rapport écrit dans docs/benchmark/resultats_test_embeddings.md")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Test des embeddings sur les communiqués (benchmark C7)")
    parser.add_argument("--modele", choices=MODELES, action="append", help="modèle à tester (par défaut : tous)")
    args = parser.parse_args()
    communiques = json.loads(Path(FICHIER_COMMUNIQUES).read_text(encoding="utf-8"))["communiques"]
    ecrire_rapport({cle: tester(cle, communiques) for cle in (args.modele or list(MODELES))})
