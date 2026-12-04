# Sprint 1 (02/12/2026 au 15/12/2026)

## Planification (03/12/2026)

Objectif du sprint : mettre en place le pilotage agile et choisir le service d'IA du projet (benchmark).

| Ticket | Titre | Priorité | Taille |
|---|---|---|---|
| #21 | [C16] Mise en place du pilotage agile | P0 | S |
| #22 | [C6] Synthèse de veille semaine 49 | P0 | XS |
| #23 | [C7] Critères de choix du service d'IA | P0 | S |
| #24 | [C7] Benchmark des LLM | P0 | M |
| #25 | [C7] Benchmark des modèles d'embeddings | P1 | S |
| #26 | [C7] Benchmark des frameworks d'agent | P1 | M |

Déjà terminé dans ce sprint : #20 [C6] Veille technique et réglementaire (PR #12 et #13).

Remarque : la planification a eu lieu le 03/12, le lendemain du début du sprint, car le tableau a été créé ce jour-là.

## Points hebdomadaires

### Vendredi 04/12/2026

Avancement : 4 tickets terminés sur 6.

| Ticket | État | Remarque |
|---|---|---|
| #21 Pilotage agile | Terminé | PR #30 |
| #23 Critères de choix | Terminé | PR #31 : grille pondérée sur 100 |
| #22 Veille semaine 49 | Terminé | PR #32 : 18 articles collectés, 5 retenus |
| #24 Benchmark des LLM | Terminé | PR #33 : Gemini 3.5 Flash-Lite recommandé, Llama 3.1 8B en local en secours |
| #25 Benchmark des embeddings | À faire | Semaine prochaine |
| #26 Benchmark des frameworks d'agent | À faire | Semaine prochaine |

Difficultés rencontrées :
- L'offre gratuite de Mistral ne donne pas accès à l'API (10 € de crédits minimum) : Mistral et OpenAI sont évalués sur dossier, le script est prêt pour tester Mistral plus tard.
- Le premier chargement de Llama 3.1 en local a échoué par manque de mémoire ; il a fonctionné au deuxième essai.
- La collecte de veille de vendredi n'a rien écrit : la note de la semaine avait été créée pendant les tests du 02/12. Collecte relancée avec l'option --forcer.

Décisions :
- Qwen3 8B retiré du benchmark : un seul modèle local testé (Llama 3.1 8B, déjà installé).
- Pas de dépense pour le moment : les tests se font sur les offres gratuites.

Objectif de la semaine prochaine : terminer #25 et #26, veille de la semaine 50 (ticket à créer), préparer la revue du 15/12.

### Vendredi 11/12/2026

À compléter.

## Revue (15/12/2026)

À compléter.

## Rétrospective (15/12/2026)

- Ce qui a bien marché :
- Ce qui est à améliorer :
- Action pour le Sprint 2 :