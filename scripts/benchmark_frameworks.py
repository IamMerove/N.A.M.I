"""Test pratique pour le benchmark des frameworks d'agent (C7, ticket #26).

Le même petit agent NAMI est écrit de trois façons :
- "direct"    : boucle écrite à la main, appels HTTP au format OpenAI (requests) ;
- "langgraph" : create_agent de LangChain, qui s'exécute sur LangGraph ;
- "crewai"    : un Agent, une Task et une Crew CrewAI.

Les trois versions reçoivent les mêmes questions, les mêmes outils (données
fictives) et le même modèle. On mesure :
- les bons appels d'outils (les outils notent eux-mêmes chaque appel) ;
- le temps de réponse ;
- le nombre de lignes de code de chaque version.

Les frameworks ne sont pas ajoutés au projet : on les installe seulement pour
le test, avec l'option --with de uv :

    uv run --with langchain --with langchain-openai --with langchain-google-genai \
        --with "crewai[google-genai]" \
        python scripts/benchmark_frameworks.py [--option direct|langgraph|crewai] [--llm gemini|ollama]

Résultats : docs/benchmark/resultats_test_frameworks.md (resultats_test_frameworks_ollama.md avec --llm ollama)
"""

import argparse
import inspect
import json
import os
import time
from datetime import datetime
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()
# Pas de télémétrie ni de traces envoyées à l'extérieur pendant le test
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")
os.environ.setdefault("LANGSMITH_TRACING", "false")

LLM = {
    "gemini": {
        "url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "modele": "gemini-3.5-flash-lite",
        "cle": "GEMINI_API_KEY",
    },
    "ollama": {
        "url": "http://localhost:11434/v1/",
        "modele": "llama3.1:8b",
        "cle": None,
    },
}

CONSIGNE = (
    "Tu es l'assistant NAMI, qui aide les agents de gestion de crise à suivre les risques "
    "climatiques à La Réunion. Réponds en français, de façon courte. Utilise les outils pour "
    "obtenir les données, cite la source de chaque information (nom de l'outil) "
    "et dis clairement quand tu ne sais pas. N'invente jamais de données."
)

# ---------------------------------------------------------------------------
# Outils communs (données fictives). Chaque appel est noté dans APPELS.
# ---------------------------------------------------------------------------
APPELS = []


def refuges(commune: str, ouverts: bool = False) -> str:
    """Liste des refuges (centres d'hébergement d'urgence) d'une commune de La Réunion.
    Mettre ouverts à true pour n'avoir que les refuges ouverts."""
    APPELS.append({"outil": "refuges", "arguments": {"commune": commune, "ouverts": ouverts}})
    return json.dumps([{"nom": "Gymnase de Bras-Fusil", "capacite": 150, "ouvert": True}], ensure_ascii=False)


def previsions_commune(commune: str, echeance_h: int) -> str:
    """Prévisions météo (vent, pluie, température) d'une commune de La Réunion.
    echeance_h : échéance en heures, de 3 à 48 par pas de 3."""
    APPELS.append({"outil": "previsions_commune", "arguments": {"commune": commune, "echeance_h": echeance_h}})
    return json.dumps({"commune": commune, "echeance_h": echeance_h, "vent_rafales_kmh": 95, "pluie_mm": 42}, ensure_ascii=False)


def routes_risque(commune: str) -> str:
    """Routes à risque (éboulement, inondation) qui traversent une commune de La Réunion."""
    APPELS.append({"outil": "routes_risque", "arguments": {"commune": commune}})
    return json.dumps([{"route": "RD48 route de Salazie", "risque": "éboulement", "niveau": "élevé"}], ensure_ascii=False)


FONCTIONS = [refuges, previsions_commune, routes_risque]

# Question, outils attendus (dans n'importe quel ordre), arguments attendus par outil
QUESTIONS = [
    ("Quels refuges sont ouverts à Saint-Benoît ?", {"refuges": {"commune": "Saint-Benoît", "ouverts": True}}),
    ("Quelles rafales de vent sont prévues à Saint-Pierre dans 24 heures ?", {"previsions_commune": {"commune": "Saint-Pierre", "echeance_h": 24}}),
    # Question en deux étapes : l'agent doit enchaîner deux outils avant de répondre
    ("À Salazie, quelles routes sont à risque et quels refuges sont ouverts ?",
     {"routes_risque": {"commune": "Salazie"}, "refuges": {"commune": "Salazie", "ouverts": True}}),
    ("Bonjour, que peux-tu faire pour moi ?", {}),
]


# ---------------------------------------------------------------------------
# Option 1 : boucle écrite à la main (appels HTTP au format OpenAI)
# ---------------------------------------------------------------------------
SCHEMAS_DIRECT = [
    {"type": "function", "function": {"name": "refuges", "description": refuges.__doc__, "parameters": {
        "type": "object", "required": ["commune"],
        "properties": {"commune": {"type": "string"}, "ouverts": {"type": "boolean"}}}}},
    {"type": "function", "function": {"name": "previsions_commune", "description": previsions_commune.__doc__, "parameters": {
        "type": "object", "required": ["commune", "echeance_h"],
        "properties": {"commune": {"type": "string"}, "echeance_h": {"type": "integer"}}}}},
    {"type": "function", "function": {"name": "routes_risque", "description": routes_risque.__doc__, "parameters": {
        "type": "object", "required": ["commune"], "properties": {"commune": {"type": "string"}}}}},
]


def agent_direct(question, llm):
    conf = LLM[llm]
    entetes = {"Authorization": f"Bearer {os.environ[conf['cle']]}"} if conf["cle"] else {}
    outils = {f.__name__: f for f in FONCTIONS}
    messages = [{"role": "system", "content": CONSIGNE}, {"role": "user", "content": question}]
    for _ in range(5):  # 5 tours au maximum, pour ne jamais boucler sans fin
        corps = {"model": conf["modele"], "messages": messages, "tools": SCHEMAS_DIRECT, "temperature": 0}
        reponse = requests.post(conf["url"] + "chat/completions", headers=entetes, json=corps, timeout=120)
        reponse.raise_for_status()
        message = reponse.json()["choices"][0]["message"]
        if not message.get("tool_calls"):
            return message.get("content") or ""
        messages.append({"role": "assistant", "content": message.get("content") or "", "tool_calls": message["tool_calls"]})
        for appel in message["tool_calls"]:
            resultat = outils[appel["function"]["name"]](**json.loads(appel["function"]["arguments"] or "{}"))
            messages.append({"role": "tool", "tool_call_id": appel.get("id", ""), "content": resultat})
    return "(nombre maximal de tours atteint)"


# ---------------------------------------------------------------------------
# Option 2 : LangGraph (create_agent de LangChain, construit sur LangGraph)
# ---------------------------------------------------------------------------
def agent_langgraph(question, llm):
    from langchain.agents import create_agent
    from langchain_core.tools import tool

    conf = LLM[llm]
    if llm == "gemini":
        # Paquet dédié à Gemini : le connecteur générique (ChatOpenAI) perd la « thought_signature »
        # que Gemini exige dans l'historique des appels d'outils (erreur 400 au 2e tour)
        from langchain_google_genai import ChatGoogleGenerativeAI
        modele = ChatGoogleGenerativeAI(model=conf["modele"], api_key=os.environ[conf["cle"]], temperature=0)
    else:
        from langchain_openai import ChatOpenAI
        modele = ChatOpenAI(model=conf["modele"], base_url=conf["url"], api_key="ollama", temperature=0)
    agent = create_agent(modele, tools=[tool(f) for f in FONCTIONS], system_prompt=CONSIGNE)
    resultat = agent.invoke({"messages": [{"role": "user", "content": question}]}, {"recursion_limit": 10})
    return resultat["messages"][-1].text


# ---------------------------------------------------------------------------
# Option 3 : CrewAI (un agent, une tâche, une équipe)
# ---------------------------------------------------------------------------
def agent_crewai(question, llm):
    from crewai import LLM as CrewLLM
    from crewai import Agent, Crew, Task
    from crewai.tools import tool

    conf = LLM[llm]
    if llm == "gemini":
        modele = CrewLLM(model=f"gemini/{conf['modele']}", api_key=os.environ[conf["cle"]], temperature=0)
    else:
        modele = CrewLLM(model=f"ollama/{conf['modele']}", base_url=conf["url"].removesuffix("/v1/"), temperature=0)
    agent = Agent(
        role="Assistant NAMI de gestion des risques climatiques",
        goal="Répondre aux questions des agents de gestion de crise à La Réunion",
        backstory=CONSIGNE,
        tools=[tool(f.__name__)(f) for f in FONCTIONS],
        llm=modele,
        max_iter=5,
        verbose=False,
    )
    tache = Task(description=question, expected_output="Une réponse courte en français qui cite ses sources", agent=agent)
    return str(Crew(agents=[agent], tasks=[tache], verbose=False).kickoff())


OPTIONS = {"direct": agent_direct, "langgraph": agent_langgraph, "crewai": agent_crewai}


# ---------------------------------------------------------------------------
# Test et rapport
# ---------------------------------------------------------------------------
def verifier(appels, attendus):
    """Renvoie (ok, commentaire) en comparant les appels notés aux appels attendus."""
    noms = [a["outil"] for a in appels]
    if not attendus:
        return (not appels, "aucun outil appelé" if not appels else f"outil inutile : {noms}")
    manquants = [nom for nom in attendus if nom not in noms]
    if manquants:
        return (False, f"outil manquant : {manquants} (appelés : {noms})")
    for nom, args_attendus in attendus.items():
        args = next(a["arguments"] for a in appels if a["outil"] == nom)
        for cle, valeur in args_attendus.items():
            if str(args.get(cle)).lower() != str(valeur).lower():
                return (False, f"{nom} : argument {cle} = {args.get(cle)!r}")
    return (True, f"bons outils, bons arguments ({len(appels)} appel(s))")


def tester(option, llm):
    lignes = []
    for question, attendus in QUESTIONS:
        for tentative in (1, 2):  # 2e tentative si le service est momentanément indisponible (503, 429)
            APPELS.clear()
            debut = time.perf_counter()
            try:
                reponse = OPTIONS[option](question, llm).strip()
                ok, commentaire = verifier(APPELS, attendus)
            except Exception as erreur:  # noqa: BLE001 - on note l'erreur et on continue
                reponse, ok, commentaire = "", False, f"erreur : {type(erreur).__name__}: {erreur}"
            duree = time.perf_counter() - debut
            if not any(code in commentaire for code in ("503", "429")) or tentative == 2:
                break
            print(f"[{option}/{llm}] service indisponible, nouvelle tentative dans 20 s")
            time.sleep(20)
        print(f"[{option}/{llm}] {'OK ' if ok else 'KO '} {duree:5.1f} s  {question}  -> {commentaire}")
        lignes.append({"question": question, "ok": ok, "commentaire": commentaire,
                       "appels": list(APPELS), "duree": duree, "reponse": reponse})
        if llm == "gemini":
            time.sleep(5)  # limites de requêtes de l'offre gratuite
    return lignes


def lignes_de_code(option):
    """Lignes utiles propres à l'option, sans lignes vides ni commentaires.
    Pour "direct", on compte aussi les schémas JSON des outils, écrits à la main."""
    source = inspect.getsource(OPTIONS[option])
    if option == "direct":
        fichier = Path(__file__).read_text(encoding="utf-8")
        source += fichier[fichier.index("SCHEMAS_DIRECT = ["):fichier.index("def agent_direct")]
    return sum(1 for ligne in source.splitlines() if ligne.strip() and not ligne.strip().startswith("#"))


def ecrire_rapport(resultats, llm):
    fichier = Path("docs/benchmark/resultats_test_frameworks.md" if llm == "gemini" else f"docs/benchmark/resultats_test_frameworks_{llm}.md")
    texte = [
        "# Résultats du test des frameworks d'agent (C7)",
        "",
        f"Test lancé le {datetime.now():%d/%m/%Y à %H:%M} avec scripts/benchmark_frameworks.py "
        f"(modèle {LLM[llm]['modele']}, 3 outils NAMI simulés, température 0).",
        "",
        "## Synthèse",
        "",
        "| Option | Bonnes réponses | Temps moyen (s) | Lignes de code de l'agent |",
        "|---|---|---|---|",
    ]
    for option, lignes in resultats.items():
        nb_ok = sum(ligne["ok"] for ligne in lignes)
        moyenne = sum(ligne["duree"] for ligne in lignes) / len(lignes)
        texte.append(f"| {option} | {nb_ok}/{len(lignes)} | {moyenne:.1f} | {lignes_de_code(option)} |")
    for option, lignes in resultats.items():
        texte += ["", f"## {option}", ""]
        for ligne in lignes:
            texte += [
                f"### {ligne['question']}",
                "",
                f"- Résultat : {'OK' if ligne['ok'] else 'KO'} ({ligne['commentaire']}), {ligne['duree']:.1f} s",
                f"- Outils appelés : {json.dumps(ligne['appels'], ensure_ascii=False) if ligne['appels'] else 'aucun'}",
                "- Réponse :",
                "",
                *[f"> {r}" for r in (ligne["reponse"] or "(vide)").splitlines() if r.strip()],
                "",
            ]
    fichier.write_text("\n".join(texte), encoding="utf-8")
    print(f"Rapport écrit dans {fichier}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Test des frameworks d'agent (benchmark C7)")
    parser.add_argument("--option", choices=OPTIONS, action="append", help="option à tester (par défaut : toutes)")
    parser.add_argument("--llm", choices=LLM, default="gemini", help="modèle utilisé (par défaut : gemini)")
    args = parser.parse_args()
    options = args.option or list(OPTIONS)
    ecrire_rapport({option: tester(option, args.llm) for option in options}, args.llm)
