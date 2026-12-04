# Résultats du test des frameworks d'agent (C7)

Test lancé le 04/12/2026 à 16:20 avec scripts/benchmark_frameworks.py (modèle gemini-3.5-flash-lite, 3 outils NAMI simulés, température 0).

## Synthèse

| Option | Bonnes réponses | Temps moyen (s) | Lignes de code de l'agent |
|---|---|---|---|
| direct | 4/4 | 4.5 | 27 |
| langgraph | 4/4 | 8.3 | 13 |
| crewai | 4/4 | 9.4 | 20 |

## direct

### Quels refuges sont ouverts à Saint-Benoît ?

- Résultat : OK (bons outils, bons arguments (1 appel(s))), 4.9 s
- Outils appelés : [{"outil": "refuges", "arguments": {"commune": "Saint-Benoît", "ouverts": true}}]
- Réponse :

> À Saint-Benoît, le refuge ouvert est le **Gymnase de Bras-Fusil** (capacité : 150 personnes).
> *(Source : refuges)*

### Quelles rafales de vent sont prévues à Saint-Pierre dans 24 heures ?

- Résultat : OK (bons outils, bons arguments (1 appel(s))), 7.3 s
- Outils appelés : [{"outil": "previsions_commune", "arguments": {"commune": "Saint-Pierre", "echeance_h": 24}}]
- Réponse :

> À Saint-Pierre, des rafales de vent de 95 km/h sont prévues dans 24 heures (Source : prévisions_commune).

### À Salazie, quelles routes sont à risque et quels refuges sont ouverts ?

- Résultat : OK (bons outils, bons arguments (2 appel(s))), 2.1 s
- Outils appelés : [{"outil": "routes_risque", "arguments": {"commune": "Salazie"}}, {"outil": "refuges", "arguments": {"commune": "Salazie", "ouverts": true}}]
- Réponse :

> À Salazie :
> - **Routes à risque** : RD48 route de Salazie (risque d'éboulement, niveau élevé) — *Source : routes_risque*.
> - **Refuges ouverts** : Gymnase de Bras-Fusil (capacité 150) — *Source : refuges*.

### Bonjour, que peux-tu faire pour moi ?

- Résultat : OK (aucun outil appelé), 3.6 s
- Outils appelés : aucun
- Réponse :

> Bonjour, je suis NAMI, votre assistant pour le suivi des risques climatiques à La Réunion. 
> Je peux vous aider à obtenir des informations en temps réel sur :
> - Les **prévisions météo** par commune (`previsions_commune`)
> - Les **routes à risque** (éboulements, inondations) traversant une commune (`routes_risque`)
> - La liste des **refuges** (centres d'hébergement d'urgence) ouverts ou existants (`refuges`)
> Comment puis-je vous aider aujourd'hui ?


## langgraph

### Quels refuges sont ouverts à Saint-Benoît ?

- Résultat : OK (bons outils, bons arguments (1 appel(s))), 14.1 s
- Outils appelés : [{"outil": "refuges", "arguments": {"commune": "Saint-Benoît", "ouverts": true}}]
- Réponse :

> À Saint-Benoît, le refuge ouvert est le Gymnase de Bras-Fusil (capacité : 150 personnes).
> *Source : refuges*

### Quelles rafales de vent sont prévues à Saint-Pierre dans 24 heures ?

- Résultat : OK (bons outils, bons arguments (1 appel(s))), 10.8 s
- Outils appelés : [{"outil": "previsions_commune", "arguments": {"commune": "Saint-Pierre", "echeance_h": 24}}]
- Réponse :

> À Saint-Pierre, les rafales de vent prévues dans 24 heures sont de 95 km/h (Source : prévisions_commune).

### À Salazie, quelles routes sont à risque et quels refuges sont ouverts ?

- Résultat : OK (bons outils, bons arguments (2 appel(s))), 5.7 s
- Outils appelés : [{"outil": "routes_risque", "arguments": {"commune": "Salazie"}}, {"outil": "refuges", "arguments": {"commune": "Salazie", "ouverts": true}}]
- Réponse :

> À Salazie :
> - **Routes à risque** : RD48 route de Salazie (risque d'éboulement élevé) — Source : `routes_risque`.
> - **Refuges ouverts** : Gymnase de Bras-Fusil (capacité : 150) — Source : `refuges`.

### Bonjour, que peux-tu faire pour moi ?

- Résultat : OK (aucun outil appelé), 2.7 s
- Outils appelés : aucun
- Réponse :

> Bonjour. En tant qu'assistant NAMI, je vous aide à suivre les risques climatiques à La Réunion en consultant les données météo, l'état des routes à risque et les refuges d'urgence communaux.


## crewai

### Quels refuges sont ouverts à Saint-Benoît ?

- Résultat : OK (bons outils, bons arguments (1 appel(s))), 13.7 s
- Outils appelés : [{"outil": "refuges", "arguments": {"commune": "Saint-Benoît", "ouverts": true}}]
- Réponse :

> À Saint-Benoît, le refuge suivant est ouvert :
> - Gymnase de Bras-Fusil (capacité : 150)
> Source : `refuges`

### Quelles rafales de vent sont prévues à Saint-Pierre dans 24 heures ?

- Résultat : OK (bons outils, bons arguments (1 appel(s))), 8.6 s
- Outils appelés : [{"outil": "previsions_commune", "arguments": {"commune": "Saint-Pierre", "echeance_h": 24}}]
- Réponse :

> Les rafales de vent prévues à Saint-Pierre dans 24 heures sont de 95 km/h. 
> Source : prévisions_commune.

### À Salazie, quelles routes sont à risque et quels refuges sont ouverts ?

- Résultat : OK (bons outils, bons arguments (2 appel(s))), 9.5 s
- Outils appelés : [{"outil": "routes_risque", "arguments": {"commune": "Salazie"}}, {"outil": "refuges", "arguments": {"commune": "Salazie", "ouverts": true}}]
- Réponse :

> À Salazie, la route à risque est la **RD48 route de Salazie** (risque d'éboulement élevé), selon l'outil *routes_risque*.
> Le refuge ouvert est le **Gymnase de Bras-Fusil** (capacité : 150), selon l'outil *refuges*.

### Bonjour, que peux-tu faire pour moi ?

- Résultat : OK (aucun outil appelé), 5.9 s
- Outils appelés : aucun
- Réponse :

> Bonjour. Je suis NAMI, votre assistant de gestion des risques climatiques à La Réunion. Je peux vous aider à suivre la météo, les prévisions, les routes à risque et l'état des refuges par commune en utilisant mes outils officiels. 
> Source : Assistant NAMI
