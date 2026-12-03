# Critères de choix du service d'IA (C7)

## 1. Expression du besoin

NAMI doit fournir un agent conversationnel qui aide les agents d'organismes de gestion de crise (type PIROI) à suivre les risques climatiques à La Réunion.

L'agent doit :
- répondre en français à des questions comme « quels refuges sont ouverts à Saint-Benoît ? » ou « que prévoit-on à +24 h sur l'Est ? » ;
- appeler les endpoints de l'API NAMI comme outils (prévisions par commune, cyclones, refuges, routes à risque, communiqués) ;
- rechercher dans les communiqués de la Préfecture (RAG) ;
- citer ses sources et dire quand il ne sait pas ;
- rester en lecture seule (aucune action sur le système).

Il faut donc trois briques : un LLM qui sait appeler des outils, un modèle d'embeddings pour le RAG et éventuellement un framework d'agent.

## 2. Contraintes du projet

| Type | Contrainte |
|---|---|
| Moyens | Projet étudiant : budget proche de zéro (offre gratuite ou quelques euros de tests) |
| Technique | Python 3.12, intégration dans l'API FastAPI existante, PostgreSQL + pgvector pour le RAG |
| Réglementaire | RGPD : traitement en Union européenne de préférence ; AI Act : l'agent aide à la décision, un humain valide |
| Opérationnelle | En cyclone, internet peut être coupé : une solution locale de secours est un plus |
| Environnement | Préférer un modèle plus petit si la qualité suffit (éco-responsabilité) |

## 3. Critères éliminatoires

Un service qui ne respecte pas l'un de ces critères est écarté et la raison est notée dans le benchmark :
- il ne gère pas l'appel d'outils (tool calling) ;
- il ne répond pas correctement en français ;
- il n'a pas d'API ou de bibliothèque utilisable en Python ;
- ses conditions d'utilisation interdisent notre usage ou réutilisent nos données sans possibilité de refus.

## 4. Grille pondérée (LLM)

Chaque critère est noté de 0 (absent) à 3 (très bien).
Score final = somme (poids × note) / 3, sur 100.

| Critère | Poids | Ce qu'on regarde |
|---|---|---|
| Fiabilité de l'appel d'outils | 25 | Bon outil choisi, bons arguments (test simple) |
| Qualité en français et respect des sources | 20 | Réponse claire, cite l'outil ou le communiqué, n'invente pas |
| Coût | 15 | Offre gratuite, prix par million de tokens |
| RGPD et hébergement | 15 | Serveurs en UE, données non réutilisées, exécution locale possible |
| Éco-responsabilité | 10 | Taille du modèle, transparence sur la consommation, hébergeur |
| Facilité d'intégration | 5 | Documentation, SDK Python |
| Latence | 5 | Temps de réponse mesuré pendant le test |
| Taille du contexte | 5 | Suffisante pour les résultats d'outils et quelques communiqués |
| **Total** | **100** | |

## 5. Adaptation pour les autres briques

- **Embeddings (#25)** : qualité en français, dimension compatible pgvector, coût, exécution locale possible, éco-responsabilité.
- **Framework d'agent (#26)** : simplicité, documentation, gestion des outils, suivi (traces), maintenance du projet, poids des dépendances.