# Benchmark des frameworks d'agent (C7)

Grille de départ : [criteres.md](criteres.md), section 5.
Informations relevées sur les pages officielles et sur PyPI le 04/12/2026.

## 1. Besoin

L'agent NAMI répond aux questions des agents de gestion de crise. Pour cela, il appelle des outils : les endpoints de l'API NAMI (prévisions, refuges, routes à risque, cyclones, communiqués) et la recherche dans les communiqués (RAG). Il y aura une dizaine d'outils.

Le framework doit permettre :
- d'appeler un ou plusieurs outils, puis de répondre en citant ses sources ;
- de changer de modèle sans réécrire l'agent : Gemini 3.5 Flash-Lite pour développer, Llama 3.1 8B en local en secours ([llm.md](llm.md)) ;
- de suivre chaque exécution (outils appelés, erreurs, temps, coût), pour le monitorage (C11) ;
- de rester simple : on commence par **un seul agent**. Plus tard, si le temps le permet, un déroulé en plusieurs étapes produira un point de situation (météo, logistique, communiqués, puis synthèse) avec une **validation humaine** avant diffusion.

L'agent est en lecture seule : il ne déclenche aucune action.

## 2. Options étudiées

| Option | Version | Pourquoi elle est retenue |
|---|---|---|
| Appel direct de l'API du LLM | requests (déjà dans le projet) | Solution la plus simple : on écrit soi-même la boucle « le modèle demande un outil, on l'exécute, on lui renvoie le résultat » |
| LangGraph (avec LangChain) | langgraph 1.2.25, langchain | Framework le plus utilisé pour les agents en Python ; gère les déroulés en étapes et la validation humaine |
| CrewAI | crewai 1.15.49 | Framework populaire conçu pour des équipes d'agents (rôles, tâches) |

L'option « appel direct » utilise le format d'API compatible OpenAI (chat completions). Gemini et Ollama le proposent tous les deux : le même code sert aux deux modèles. C'est déjà ce que fait [scripts/benchmark_llm.py](../../scripts/benchmark_llm.py).

## 3. Options non étudiées

| Option | Raison |
|---|---|
| SDK officiel de Gemini (google-genai) | Ne fonctionne qu'avec Gemini : passer à Llama en local obligerait à écrire l'agent une deuxième fois |
| OpenAI Agents SDK (openai-agents 0.26.2) | Pensé d'abord pour les modèles OpenAI. Les traces sont envoyées à OpenAI par défaut et doivent être désactivées quand on utilise un autre fournisseur ([documentation](https://openai.github.io/openai-agents-python/tracing/)). Même rôle que LangGraph |
| Google ADK | Même rôle que LangGraph ; un seul framework généraliste suffit à la comparaison, et le projet dépend déjà de Google pour le LLM |
| AutoGen / Microsoft Agent Framework, LlamaIndex | AutoGen vise surtout les conversations entre plusieurs agents, et LlamaIndex surtout le RAG : ni l'un ni l'autre ne correspond au premier besoin (un agent avec des outils) |

## 4. Fiches des options

### Appel direct de l'API (boucle écrite à la main)

Sources : https://aistudio.google.com/docs/openai, https://aistudio.google.com/docs/thought-signatures, https://docs.ollama.com/api/openai-compatibility

| Point | Relevé |
|---|---|
| Principe | Une boucle de 5 tours au plus : envoyer la conversation et la liste des outils, exécuter les outils demandés, renvoyer leurs résultats, recommencer jusqu'à la réponse finale |
| Outils | Description JSON de chaque outil écrite à la main (nom, description, paramètres) |
| Changer de modèle | Changer l'adresse et le nom du modèle |
| Traces | Rien de prévu : à écrire soi-même (journal en base) ou avec le SDK Langfuse |
| Validation humaine | À écrire soi-même |
| Dépendances | Aucune nouvelle (requests est déjà installé) |
| Licence | Sans objet |
| Point d'attention | Gemini ajoute une « thought_signature » aux demandes d'outils et exige qu'elle soit renvoyée telle quelle au tour suivant. Renvoyer le message reçu sans le modifier suffit |

### LangGraph (avec LangChain)

Sources : https://docs.langchain.com/oss/python/langgraph/overview, https://docs.langchain.com/oss/python/langchain/agents, https://docs.langchain.com/oss/python/langgraph/interrupts, https://langfuse.com/integrations/frameworks/langchain

| Point | Relevé |
|---|---|
| Principe | LangGraph décrit un agent comme un graphe d'étapes qui partagent un état. Pour un agent simple, la fonction create_agent de LangChain (construite sur LangGraph) fournit directement la boucle avec les outils |
| Outils | Une fonction Python avec sa docstring devient un outil ; la description JSON est générée automatiquement |
| Changer de modèle | Une classe par fournisseur : ChatGoogleGenerativeAI (paquet langchain-google-genai) pour Gemini, ChatOpenAI avec une adresse locale (ou langchain-ollama) pour Ollama |
| Traces | LangSmith (service de LangChain, non obligatoire), ou Langfuse en ajoutant un CallbackHandler : chaque appel au modèle et à un outil apparaît avec sa durée et ses tokens |
| Validation humaine | Prévue : la fonction interrupt() met le graphe en pause jusqu'à la décision d'un humain. Il faut un « checkpointer » qui sauvegarde l'état (en mémoire ou dans PostgreSQL) |
| Dépendances | langchain + langchain-google-genai + langchain-openai : 53 paquets, 74 Mo |
| Licence | MIT |
| Maintenance | Version 1 stable depuis 2025, versions très régulières (1.2.25 le 01/12/2026), développé par l'entreprise LangChain |
| Point d'attention | Avec le connecteur générique ChatOpenAI branché sur Gemini, le test échoue (erreur 400) : la « thought_signature » se perd entre deux tours. Il faut utiliser le paquet propre à Gemini. Autre point : l'ancienne fonction create_react_agent de LangGraph est dépréciée au profit de create_agent, et beaucoup de tutoriels utilisent encore l'ancienne |

### CrewAI

Sources : https://docs.crewai.com/en/introduction, https://docs.crewai.com/en/concepts/llms, https://docs.crewai.com/en/concepts/tools, https://docs.crewai.com/en/telemetry

| Point | Relevé |
|---|---|
| Principe | Une « crew » (équipe) d'agents ; chaque agent a un rôle, un objectif et une histoire (role, goal, backstory) et reçoit des tâches (Task). Les « Flows » enchaînent des étapes |
| Outils | Décorateur @tool sur une fonction Python, ou classe BaseTool |
| Changer de modèle | Gemini en natif (crewai[google-genai]) ; Ollama par LiteLLM (crewai[litellm]) |
| Traces | Plateforme de CrewAI, ou OpenTelemetry avec une configuration supplémentaire |
| Validation humaine | Possible (option d'intervention humaine sur une tâche), moins centrale que dans LangGraph |
| Dépendances | 121 paquets, 589 Mo (dont 276 Mo pour la base vectorielle LanceDB, inutile ici puisque NAMI utilise pgvector) |
| Licence | MIT |
| Maintenance | Versions très fréquentes (1.15.49) : risque de changements à suivre |
| Point d'attention | **Télémétrie anonyme activée par défaut** (noms des outils, rôles des agents…), à couper avec CREWAI_DISABLE_TELEMETRY=true. Le modèle reçoit un texte construit par CrewAI à partir du rôle, de l'objectif et de la tâche : on contrôle moins ce qui lui est envoyé |

## 5. Test pratique

Script : [scripts/benchmark_frameworks.py](../../scripts/benchmark_frameworks.py). Résultats détaillés : [resultats_test_frameworks.md](resultats_test_frameworks.md) (Gemini) et [resultats_test_frameworks_ollama.md](resultats_test_frameworks_ollama.md) (Llama en local).

Protocole :
- le même agent est écrit avec chacune des trois options : même consigne, mêmes 3 outils (refuges, prévisions, routes à risque) avec des données fictives ;
- 4 questions : deux avec un outil, une qui demande **deux outils** avant de répondre, et une qui n'en demande aucun ;
- les outils notent eux-mêmes leurs appels : la vérification est identique pour les trois options ;
- on compte les lignes de code propres à chaque option (sans lignes vides ni commentaires) ;
- les frameworks ne sont pas ajoutés au projet : ils sont installés seulement le temps du test (uv run --with) ;
- télémétrie de CrewAI et traces LangSmith désactivées pendant le test.

| Option | Gemini 3.5 Flash-Lite | Temps moyen | Llama 3.1 8B (local) | Lignes de code | Dépendances ajoutées |
|---|---|---|---|---|---|
| Appel direct | 4/4 | 4,5 s | 2/4 | 27 | 0 |
| LangGraph | 4/4 | 8,3 s | 2/4 | 13 | 53 paquets, 74 Mo |
| CrewAI | 4/4 | 9,4 s | 2/4 | 20 | 121 paquets, 589 Mo |

Lecture :
- Avec Gemini, les trois options appellent les bons outils, y compris les deux outils de la question en deux étapes, et citent leurs sources.
- Avec Llama, les trois options font **exactement les mêmes erreurs** (« Saint-Benoit » sans accent, un outil appelé pour un simple bonjour). C'est le modèle qui se trompe, pas le framework : cela confirme le benchmark des LLM. Le passage à Llama fonctionne avec les trois options.
- L'appel direct est le plus rapide : il n'ajoute aucune étape. CrewAI est le plus lent, car il envoie au modèle un texte plus long (rôle, objectif, tâche).
- LangGraph demande le moins de code, mais le premier essai a échoué avec le connecteur générique (voir la fiche) : la simplicité apparente cache des couches qu'il faut comprendre.

Limites : 4 questions, 3 outils et une seule série ; les temps varient d'un passage à l'autre (premier passage : une erreur 503 passagère de Gemini, d'où une nouvelle tentative automatique dans le script). Le test compare les options, il ne mesure pas la fiabilité de l'agent final (C12).

## 6. Score

Poids propres aux frameworks, à partir des critères de [criteres.md](criteres.md) : la simplicité passe en premier (projet mené seul, à expliquer au jury), puis la gestion des outils et les traces, indispensables pour le monitorage.

Notes de 0 à 3. Score = somme (poids × note) / 3, sur 100.

| Critère (poids) | LangGraph | Appel direct | CrewAI |
|---|---|---|---|
| Simplicité (25) | 2 | 3 | 1 |
| Gestion des outils (20) | 3 | 2 | 3 |
| Traces (20) | 3 | 1 | 2 |
| Documentation (15) | 3 | 2 | 2 |
| Maintenance (10) | 3 | 3 | 2 |
| Poids des dépendances (10) | 2 | 3 | 0 |
| **Score sur 100** | **88,3** | **75,0** | **58,3** |

Justification des notes :
- Simplicité : l'appel direct ne demande aucune notion nouvelle et tout le code est visible. LangGraph ajoute des notions (graphe, état, connecteurs par fournisseur). CrewAI en ajoute le plus (rôle, objectif, tâche, équipe) pour un seul agent.
- Gestion des outils : les deux frameworks génèrent la description des outils à partir des fonctions Python ; en appel direct, elle est écrite à la main pour chaque outil.
- Traces : LangGraph s'intègre à Langfuse en une ligne ; CrewAI passe par sa propre plateforme ou par OpenTelemetry ; en appel direct, tout est à écrire.
- Documentation : LangGraph a une documentation complète, et Langfuse documente l'intégration. CrewAI change souvent, et l'appel direct n'a pas de guide pour construire un agent.
- Poids : barème 3 = aucune dépendance, 2 = moins de 100 Mo, 1 = moins de 300 Mo, 0 = plus.

Exemple pour LangGraph : (25×2 + 20×3 + 20×3 + 15×3 + 10×3 + 10×2) / 3 = 265 / 3 = 88,3.

## 7. Conclusion et recommandation

**Options qui répondent au besoin**

| Option | Avantages | Inconvénients |
|---|---|---|
| LangGraph | Peu de code, traces avec Langfuse, validation humaine prévue, bon point de départ pour le point de situation en plusieurs étapes | Plus de notions à apprendre, 53 paquets, connecteur à bien choisir pour Gemini |
| Appel direct | Aucune dépendance, le plus rapide, tout est visible et facile à expliquer | Traces, validation humaine et enchaînement d'étapes à écrire soi-même |

**Option qui couvre moins bien le besoin** : CrewAI. Il fonctionne, mais il est pensé pour des équipes d'agents à rôles, ce qui est trop pour un seul agent. Il est lourd (589 Mo), et sa télémétrie est activée par défaut.

**Recommandation : LangGraph**, en suivant les étapes prévues :

1. **Un seul agent** avec create_agent et tous les outils NAMI. Pour Gemini, on utilise le paquet langchain-google-genai ; pour le secours local, Llama par Ollama.
2. **Langfuse** pour les traces : outils appelés, temps, tokens et erreurs (C11). L'offre gratuite Hobby suffit (50 000 unités par mois, données hébergées dans l'UE, conservées 30 jours) ; on n'envoie aucune donnée personnelle des agents dans les traces.
3. **Si le temps le permet, le point de situation** : un graphe LangGraph aux étapes fixes (météo, logistique, communiqués, synthèse), avec une pause interrupt() pour la validation humaine avant diffusion. Cette validation est un argument pour l'AI Act : un humain reste responsable de ce qui est diffusé.

L'appel direct reste utile comme référence : il montre ce que fait le framework, et il a servi au benchmark des LLM. Les versions de LangGraph seront fixées dans pyproject.toml, car le projet sort souvent de nouvelles versions.
