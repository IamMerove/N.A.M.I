# Plan de veille NAMI

## 1. Thématiques

| Thème | Pourquoi pour NAMI |
|---|---|
| Technique : agents LLM, tool calling, RAG, pgvector, LangGraph | L'IA de NAMI est un agent qui appelle l'API REST et une recherche RAG sur les communiqués |
| Réglementaire : AI Act, RGPD / CNIL appliqués à l'IA | Agent d'aide à la décision en gestion de crise, données d'agents (comptes, journal d'accès) |
| Transverse : sécurité des LLM, accessibilité numérique | Risques d'injection de prompt, synthèses et interface accessibles |

## 2. Planification

- Créneau fixe : **vendredi 11h-12h (heure de La Réunion)**, chaque semaine.
- 10h45 : collecte automatique des flux (script src/veille/, planificateur de tâches Windows).
- 11h-12h : lecture, sélection, rédaction de la synthèse hebdomadaire.

## 3. Outils

| Rôle | Outil | Justification |
|---|---|---|
| Agrégation | Script Python (feedparser) écrivant dans Obsidian | Gratuit, flux RSS standards, filtrage par mots-clés adapté au projet |
| Prise de notes | Obsidian (coffre local) | Gratuit, Markdown, liens entre notes |
| Partage | Dépôt GitHub, dossier docs/veille/ | Accessible à toutes les parties prenantes, historique versionné |

## 4. Sources

| Source | Flux | Thème | Fiabilité |
|---|---|---|---|
| CNIL | https://www.cnil.fr/fr/rss.xml | Réglementaire | Autorité administrative indépendante, publications datées |
| Commission européenne (stratégie numérique) | https://digital-strategy.ec.europa.eu/en/rss.xml | Réglementaire | Source officielle de l'UE |
| EDPB (Comité européen de la protection des données) | https://www.edpb.europa.eu/feed/news_en | Réglementaire | Organe officiel de l'UE |
| EU AI Act Newsletter | https://artificialintelligenceact.substack.com/feed | Réglementaire | Auteur identifié (Future of Life Institute), sources citées |
| OWASP GenAI Security Project | https://genai.owasp.org/feed/ | Sécurité | Fondation reconnue, contributeurs nommés |
| Hugging Face Blog | https://huggingface.co/blog/feed.xml | Technique | Auteurs nommés, articles datés |
| LangGraph (versions) | https://github.com/langchain-ai/langgraph/releases.atom | Technique | Source primaire (éditeur) |
| pgvector (versions) | https://github.com/pgvector/pgvector/releases.atom | Technique | Source primaire (éditeur) |
| Simon Willison | https://simonwillison.net/atom/everything/ | Technique | Auteur identifié (co-créateur de Django), sources citées |
| Access42 | https://access42.net/feed | Accessibilité | Cabinet expert RGAA, auteurs nommés |

Critères de fiabilité retenus : auteur ou organisme identifié, date de publication, sources citées, source primaire privilégiée.

## 5. Format des synthèses

- Une synthèse par semaine : docs/veille/syntheses/AAAA-SXX.md
- Pour chaque information : titre, source et date, résumé en 2-3 phrases, impact pour NAMI.
- Accessibilité (recommandations Valentin Haüy / AcceDe) : titres hiérarchisés, phrases courtes, liens explicites (pas de « cliquez ici »), pas d'information portée par la couleur seule, tableaux simples avec en-têtes.# Plan de veille NAMI

## 1. Thématiques

| Thème | Pourquoi pour NAMI |
|---|---|
| Technique : agents LLM, tool calling, RAG, pgvector, LangGraph | L'IA de NAMI est un agent qui appelle l'API REST et une recherche RAG sur les communiqués |
| Réglementaire : AI Act, RGPD / CNIL appliqués à l'IA | Agent d'aide à la décision en gestion de crise, données d'agents (comptes, journal d'accès) |
| Transverse : sécurité des LLM, accessibilité numérique | Risques d'injection de prompt, synthèses et interface accessibles |

## 2. Planification

- Créneau fixe : **vendredi 11h-12h (heure de La Réunion)**, chaque semaine.
- 10h45 : collecte automatique des flux (script src/veille/, planificateur de tâches Windows).
- 11h-12h : lecture, sélection, rédaction de la synthèse hebdomadaire.

## 3. Outils

| Rôle | Outil | Justification |
|---|---|---|
| Agrégation | Script Python (feedparser) écrivant dans Obsidian | Gratuit, flux RSS standards, filtrage par mots-clés adapté au projet |
| Prise de notes | Obsidian (coffre local) | Gratuit, Markdown, liens entre notes |
| Partage | Dépôt GitHub, dossier docs/veille/ | Accessible à toutes les parties prenantes, historique versionné |

## 4. Sources

| Source | Flux | Thème | Fiabilité |
|---|---|---|---|
| CNIL | https://www.cnil.fr/fr/rss.xml | Réglementaire | Autorité administrative indépendante, publications datées |
| Commission européenne (stratégie numérique) | https://digital-strategy.ec.europa.eu/en/rss.xml | Réglementaire | Source officielle de l'UE |
| EDPB (Comité européen de la protection des données) | https://www.edpb.europa.eu/feed/news_en | Réglementaire | Organe officiel de l'UE |
| EU AI Act Newsletter | https://artificialintelligenceact.substack.com/feed | Réglementaire | Auteur identifié (Future of Life Institute), sources citées |
| OWASP GenAI Security Project | https://genai.owasp.org/feed/ | Sécurité | Fondation reconnue, contributeurs nommés |
| Hugging Face Blog | https://huggingface.co/blog/feed.xml | Technique | Auteurs nommés, articles datés |
| LangGraph (versions) | https://github.com/langchain-ai/langgraph/releases.atom | Technique | Source primaire (éditeur) |
| pgvector (versions) | https://github.com/pgvector/pgvector/releases.atom | Technique | Source primaire (éditeur) |
| Simon Willison | https://simonwillison.net/atom/everything/ | Technique | Auteur identifié (co-créateur de Django), sources citées |
| Access42 | https://access42.net/feed | Accessibilité | Cabinet expert RGAA, auteurs nommés |

Critères de fiabilité retenus : auteur ou organisme identifié, date de publication, sources citées, source primaire privilégiée.

## 5. Format des synthèses

- Une synthèse par semaine : docs/veille/syntheses/AAAA-SXX.md
- Pour chaque information : titre, source et date, résumé en 2-3 phrases, impact pour NAMI.
- Accessibilité (recommandations Valentin Haüy / AcceDe) : titres hiérarchisés, phrases courtes, liens explicites (pas de « cliquez ici »), pas d'information portée par la couleur seule, tableaux simples avec en-têtes.