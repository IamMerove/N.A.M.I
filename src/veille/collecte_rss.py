"""Collecte hebdomadaire des flux RSS de veille NAMI (C6).

Lit les flux définis dans SOURCES, garde les articles des N derniers jours
qui parlent des thèmes du projet, et écrit une note Markdown dans le coffre
Obsidian (dossier Veille/Collecte/).

Usage :
    uv run python -m src.veille.collecte_rss
    uv run python -m src.veille.collecte_rss --jours 14
"""

import argparse
import html
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import feedparser
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

# filtrer=False : la source est déjà 100 % dans le thème, on garde tout
SOURCES = [
    {"nom": "CNIL", "url": "https://www.cnil.fr/fr/rss.xml", "theme": "Réglementaire", "filtrer": True},
    {"nom": "Commission européenne", "url": "https://digital-strategy.ec.europa.eu/en/rss.xml", "theme": "Réglementaire", "filtrer": True},
    {"nom": "EDPB", "url": "https://www.edpb.europa.eu/feed/news_en", "theme": "Réglementaire", "filtrer": True},
    {"nom": "EU AI Act Newsletter", "url": "https://artificialintelligenceact.substack.com/feed", "theme": "Réglementaire", "filtrer": False},
    {"nom": "OWASP GenAI", "url": "https://genai.owasp.org/feed/", "theme": "Sécurité", "filtrer": False},
    {"nom": "Hugging Face Blog", "url": "https://huggingface.co/blog/feed.xml", "theme": "Technique", "filtrer": True},
    {"nom": "LangGraph (versions)", "url": "https://github.com/langchain-ai/langgraph/releases.atom", "theme": "Technique", "filtrer": False},
    {"nom": "pgvector (versions)", "url": "https://github.com/pgvector/pgvector/releases.atom", "theme": "Technique", "filtrer": False},
    {"nom": "Simon Willison", "url": "https://simonwillison.net/atom/everything/", "theme": "Technique", "filtrer": True},
    {"nom": "Mistral AI Blog", "url": "https://mistral.ai/rss.xml", "theme": "Technique", "filtrer": False},
    {"nom": "Ollama Blog", "url": "https://ollama.com/blog/rss.xml", "theme": "Technique", "filtrer": False},
    {"nom": "Langfuse (versions)", "url": "https://github.com/langfuse/langfuse/releases.atom", "theme": "Technique", "filtrer": False},
    {"nom": "Access42", "url": "https://access42.net/feed", "theme": "Accessibilité", "filtrer": False},
    {"nom": "GreenIT.fr", "url": "https://www.greenit.fr/feed/", "theme": "Éco-responsabilité", "filtrer": True},
]

# Mots-clés liés au projet NAMI et à la certification (recherche sans majuscules)
MOTS_CLES = [
    r"\bia\b", "intelligence artificielle", "artificial intelligence", "ai act",
    r"\bllms?\b", r"\bagents?\b", r"\brag\b", "retrieval", "embedding",
    "tool calling", "function calling", "langgraph", "langchain", "pgvector",
    "mistral", "ollama", "rgpd", "gdpr", "données personnelles", "personal data",
    "accessibilit", "rgaa", "prompt injection", "sobriété", "énergie", "energy",
    "carbone", "carbon",
]
MOTIF = re.compile("|".join(MOTS_CLES), re.IGNORECASE)

ORDRE_THEMES = ["Réglementaire", "Technique", "Sécurité", "Accessibilité", "Éco-responsabilité"]


def lire_flux(url):
    """Télécharge un flux (avec timeout) et le parse avec feedparser."""
    reponse = requests.get(url, timeout=20, headers={"User-Agent": "NAMI-veille/1.0"})
    reponse.raise_for_status()
    return feedparser.parse(reponse.content)


def date_article(entree):
    """Date de publication (ou de mise à jour) en UTC, None si absente."""
    date = entree.get("published_parsed") or entree.get("updated_parsed")
    if date is None:
        return None
    return datetime(*date[:6], tzinfo=timezone.utc)  # noqa: UP017


def nettoyer_resume(contenu, longueur=300):
    """Enlève le HTML et coupe le résumé."""
    texte = BeautifulSoup(contenu or "", "html.parser").get_text(" ", strip=True)
    texte = html.unescape(texte)  # certains flux encodent deux fois (&amp;nbsp;)
    if len(texte) > longueur:
        texte = texte[:longueur].rsplit(" ", 1)[0] + "…"
    return texte


def collecter(jours):
    """Retourne (articles retenus, sources en erreur)."""
    limite = datetime.now(timezone.utc) - timedelta(days=jours)  # noqa: UP017
    articles, erreurs = [], []

    for source in SOURCES:
        try:
            flux = lire_flux(source["url"])
        except requests.RequestException as e:
            erreurs.append(f"{source['nom']} : {e}")
            continue

        for entree in flux.entries:
            date = date_article(entree)
            if date is None or date < limite:
                continue
            titre = entree.get("title", "(sans titre)").strip()
            resume = nettoyer_resume(entree.get("summary", ""))
            if source["filtrer"] and not MOTIF.search(f"{titre} {resume}"):
                continue
            articles.append({
                "theme": source["theme"],
                "source": source["nom"],
                "titre": titre,
                "lien": entree.get("link", source["url"]),
                "date": date,
                "resume": resume,
            })

    return articles, erreurs


def ecrire_note(articles, erreurs, dossier, jours, forcer=False):
    """Écrit la note de la semaine dans le coffre Obsidian."""
    maintenant = datetime.now(timezone.utc)  # noqa: UP017
    annee, semaine, _ = maintenant.isocalendar()
    chemin = Path(dossier) / f"{annee}-S{semaine:02d}.md"
    if chemin.exists() and not forcer:
        return None  # ne pas effacer les cases déjà cochées
    chemin.parent.mkdir(parents=True, exist_ok=True)

    lignes = [
        "---",
        f"date: {maintenant:%Y-%m-%d}",
        "tags: [veille, collecte]",
        "---",
        "",
        f"# Collecte de veille - semaine {semaine} ({annee})",
        "",
        f"Articles des {jours} derniers jours : {len(articles)}. "  # noqa: ISC004
        "Cocher ceux à reprendre dans la synthèse.",
    ]

    for theme in ORDRE_THEMES:
        du_theme = sorted(
            (a for a in articles if a["theme"] == theme),
            key=lambda a: a["date"], reverse=True,
        )
        if not du_theme:
            continue
        lignes += ["", f"## {theme} ({len(du_theme)})", ""]
        for a in du_theme:
            lignes.append(f"- [ ] [{a['titre']}]({a['lien']}) - {a['source']}, {a['date']:%d/%m/%Y}")
            if a["resume"]:
                lignes.append(f"    > {a['resume']}")

    if erreurs:
        lignes += ["", "## Sources en erreur", ""]
        lignes += [f"- {e}" for e in erreurs]

    chemin.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    return chemin


def main():
    parser = argparse.ArgumentParser(description="Collecte des flux RSS de veille NAMI")
    parser.add_argument("--jours", type=int, default=7, help="période couverte (défaut : 7 jours)")
    parser.add_argument("--forcer", action="store_true", help="écraser la note de la semaine si elle existe")
    args = parser.parse_args()

    load_dotenv()
    coffre = os.getenv("NAMI_OBSIDIAN_VAULT")
    if not coffre:
        raise SystemExit("Variable NAMI_OBSIDIAN_VAULT absente du .env")

    articles, erreurs = collecter(args.jours)
    chemin = ecrire_note(articles, erreurs, Path(coffre) / "Veille" / "Collecte", args.jours, args.forcer)
    if chemin is None:
        print("Note de la semaine déjà présente, rien écrit (utiliser --forcer pour l'écraser)")
    else:
        print(f"{len(articles)} articles retenus, {len(erreurs)} source(s) en erreur -> {chemin}")


if __name__ == "__main__":
    main()