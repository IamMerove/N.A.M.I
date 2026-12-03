# Méthode de pilotage du projet NAMI

## Méthode retenue

Le projet suit un **Scrum allégé**, adapté à un développeur seul :

- des **sprints de 2 semaines**, du mercredi au mardi ;
- un **tableau Kanban** public pour suivre l'avancement ;
- des **rituels courts**, chacun tracé par une note dans le dépôt.

Tableau de pilotage : https://github.com/users/IamMerove/projects/2

## Rôles

| Rôle | Personne | Responsabilités |
|---|---|---|
| Product Owner | IamMerove | Valide les priorités et le travail livré lors des revues |
| Scrum Master | IamMerove | Organise les rituels, tient le tableau à jour, signale les blocages |
| Équipe de développement | IamMerove | Réalise les tickets du sprint |

## Cycle

| Sprint | Dates |
|---|---|
| Sprint 1 | 02/12/2026 au 15/12/2026 |
| Sprint 2 | 16/12/2026 au 29/12/2026 |
| Sprint 3 | 30/12/2026 au 12/01/2027 |
| Sprint 4 | 13/01/2027 au 26/01/2027 |
| Sprint 5 | 27/01/2027 au 09/02/2027 |
| Sprint 6 | 10/02/2027 au 23/02/2027 |
| Sprint 7 | 24/02/2027 au 09/03/2027 |

## Rituels

| Rituel | Quand | Durée | Objectif | Trace |
|---|---|---|---|---|
| Planification de sprint | Premier jour du sprint (mercredi) | 30 min | Choisir les tickets du sprint dans le Backlog, les passer en Ready | Note de sprint, partie Planification |
| Point hebdomadaire | Chaque vendredi, après la veille | 15 min | Faire le point sur l'avancement et les blocages, mettre à jour le tableau | Note de sprint, partie Points hebdomadaires |
| Revue de sprint | Dernier jour du sprint (mardi) | 30 min | Montrer le travail terminé au Product Owner | Note de sprint, partie Revue |
| Rétrospective | Après la revue | 15 min | Ce qui a bien marché, ce qui est à améliorer, une action pour le sprint suivant | Note de sprint, partie Rétrospective |

Les notes de sprint sont rangées dans docs/agile/sprints/ (un fichier par sprint).

## Outils

- **Tickets GitHub (Issues)** : une user story ou une tâche par ticket. Le titre commence par la compétence visée, par exemple [C7].
- **Tableau GitHub Projects** : colonnes Backlog, Ready, In progress, In review et Done ; champs Iteration (sprint), Priority (P0 à P2), Size (XS à XL) et Epreuve (E1 à E5).
- **Graphiques Insights** du projet : suivi du nombre de tickets terminés par sprint.
- **Pull requests** : chaque ticket est livré par une PR qui contient « Closes #numéro », ce qui ferme le ticket et le passe en Done au merge.

## Parcours d'un ticket

1. **Backlog** : le ticket est créé avec un objectif, des tâches et un critère de validation.
2. **Ready** : il est choisi pendant la planification et rattaché au sprint.
3. **In progress** : une branche est créée pour le réaliser.
4. **In review** : une PR est ouverte.
5. **Done** : la PR est mergée et le ticket est fermé.

## Définition de « terminé »

Un ticket est terminé quand :

- le critère de validation du ticket est atteint ;
- les tests automatisés passent (pytest) et le code est vérifié par Ruff ;
- la documentation est à jour (README ou docs/) ;
- la PR est décrite, puis mergée dans main ;
- le ticket est fermé et le tableau est à jour.

## Imprévus et changements

Tout imprévu (panne d'une source, blocage réseau, changement de priorité) est noté dans le point hebdomadaire et dans le ticket concerné. Si un ticket ne peut pas être terminé, il retourne dans le Backlog ou passe au sprint suivant, et la raison est écrite dans la rétrospective.