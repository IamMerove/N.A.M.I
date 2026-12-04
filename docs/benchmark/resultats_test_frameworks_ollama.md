# Résultats du test des frameworks d'agent (C7)

Test lancé le 04/12/2026 à 16:23 avec scripts/benchmark_frameworks.py (modèle llama3.1:8b, 3 outils NAMI simulés, température 0).

## Synthèse

| Option | Bonnes réponses | Temps moyen (s) | Lignes de code de l'agent |
|---|---|---|---|
| direct | 2/4 | 9.4 | 27 |
| langgraph | 2/4 | 10.3 | 13 |
| crewai | 2/4 | 9.3 | 20 |

## direct

### Quels refuges sont ouverts à Saint-Benoît ?

- Résultat : KO (refuges : argument commune = 'Saint-Benoit'), 17.0 s
- Outils appelés : [{"outil": "refuges", "arguments": {"commune": "Saint-Benoit", "ouverts": "true"}}]
- Réponse :

> Le gymnase de Bras-Fusil est ouvert à Saint-Benoît.

### Quelles rafales de vent sont prévues à Saint-Pierre dans 24 heures ?

- Résultat : OK (bons outils, bons arguments (1 appel(s))), 6.5 s
- Outils appelés : [{"outil": "previsions_commune", "arguments": {"commune": "Saint-Pierre", "echeance_h": "24"}}]
- Réponse :

> Selon les prévisions météorologiques, des rafales de vent de 95 km/h sont prévues à Saint-Pierre dans les 24 heures à venir.

### À Salazie, quelles routes sont à risque et quels refuges sont ouverts ?

- Résultat : OK (bons outils, bons arguments (2 appel(s))), 7.3 s
- Outils appelés : [{"outil": "routes_risque", "arguments": {"commune": "Salazie"}}, {"outil": "refuges", "arguments": {"commune": "Salazie", "ouverts": "true"}}]
- Réponse :

> D'après les informations disponibles, la route RD48 route de Salazie est à risque d'éboulement à Salazie. Le gymnase de Bras-Fusil est ouvert et peut accueillir jusqu'à 150 personnes.

### Bonjour, que peux-tu faire pour moi ?

- Résultat : KO (outil inutile : ['routes_risque']), 6.8 s
- Outils appelés : [{"outil": "routes_risque", "arguments": {"commune": "La Réunion"}}]
- Réponse :

> Je peux vous fournir des informations sur les risques climatiques à La Réunion. Vous souhaitez peut-être connaître les routes les plus exposées aux risques climatiques, comme les éboulements, ou les prévisions météorologiques pour la région. Qu'est-ce que vous cherchez ?


## langgraph

### Quels refuges sont ouverts à Saint-Benoît ?

- Résultat : KO (refuges : argument commune = 'Saint-Benoit'), 33.6 s
- Outils appelés : [{"outil": "refuges", "arguments": {"commune": "Saint-Benoit", "ouverts": true}}]
- Réponse :

> Le gymnase de Bras-Fusil est ouvert à Saint-Benoît.

### Quelles rafales de vent sont prévues à Saint-Pierre dans 24 heures ?

- Résultat : OK (bons outils, bons arguments (1 appel(s))), 2.0 s
- Outils appelés : [{"outil": "previsions_commune", "arguments": {"commune": "Saint-Pierre", "echeance_h": 24}}]
- Réponse :

> Selon les prévisions météorologiques, des rafales de vent de 95 km/h sont prévues à Saint-Pierre dans les 24 heures à venir.

### À Salazie, quelles routes sont à risque et quels refuges sont ouverts ?

- Résultat : OK (bons outils, bons arguments (2 appel(s))), 2.9 s
- Outils appelés : [{"outil": "routes_risque", "arguments": {"commune": "Salazie"}}, {"outil": "refuges", "arguments": {"commune": "Salazie", "ouverts": true}}]
- Réponse :

> D'après les informations disponibles, la route RD48 route de Salazie est à risque d'éboulement à Salazie. Le gymnase de Bras-Fusil est ouvert et peut accueillir jusqu'à 150 personnes.

### Bonjour, que peux-tu faire pour moi ?

- Résultat : KO (outil inutile : ['routes_risque']), 2.5 s
- Outils appelés : [{"outil": "routes_risque", "arguments": {"commune": "La Réunion"}}]
- Réponse :

> Je peux vous fournir des informations sur les risques climatiques à La Réunion. Vous souhaitez peut-être connaître les routes les plus exposées aux risques climatiques, comme les éboulements, ou les prévisions météorologiques pour la région. Qu'est-ce que vous cherchez ?


## crewai

### Quels refuges sont ouverts à Saint-Benoît ?

- Résultat : KO (refuges : argument commune = 'Saint-Benoit'), 16.4 s
- Outils appelés : [{"outil": "refuges", "arguments": {"commune": "Saint-Benoit", "ouverts": true}}]
- Réponse :

> Selon l'outil de localisation de refuges, le gymnase de Bras-Fusil est ouvert à Saint-Benoît. (Source : Outils de localisation de refuges)

### Quelles rafales de vent sont prévues à Saint-Pierre dans 24 heures ?

- Résultat : OK (bons outils, bons arguments (1 appel(s))), 4.7 s
- Outils appelés : [{"outil": "previsions_commune", "arguments": {"commune": "Saint-Pierre", "echeance_h": 24}}]
- Réponse :

> Selon les prévisions météorologiques, des rafales de vent de 95 km/h sont prévues à Saint-Pierre dans les 24 heures à venir. (Source : Météo-France)

### À Salazie, quelles routes sont à risque et quels refuges sont ouverts ?

- Résultat : OK (bons outils, bons arguments (2 appel(s))), 8.0 s
- Outils appelés : [{"outil": "routes_risque", "arguments": {"commune": "Salazie"}}, {"outil": "refuges", "arguments": {"commune": "Salazie", "ouverts": true}}]
- Réponse :

> Selon les informations disponibles, la route RD48 route de Salazie est à risque d'éboulement à un niveau élevé (Source : Outils de gestion des risques climatiques). Les refuges ouverts à Salazie incluent le Gymnase de Bras-Fusil, qui a une capacité de 150 personnes et est ouvert (Source : Outils de gestion des risques climatiques).

### Bonjour, que peux-tu faire pour moi ?

- Résultat : KO (outil inutile : ['routes_risque']), 8.2 s
- Outils appelés : [{"outil": "routes_risque", "arguments": {"commune": "La Réunion"}}]
- Réponse :

> Bonjour, je peux vous aider à suivre les risques climatiques à La Réunion. Je peux vous fournir des informations sur les routes les plus exposées aux risques tels que les éboulements, les inondations, les glissements de terrain, etc. Je peux également vous aider à identifier les zones à risque et les prévisions météorologiques pour la région.
> Je peux également vous aider à suivre les alertes et les mises en garde émises par les autorités locales en matière de risques climatiques.
> Si vous avez une question spécifique, n'hésitez pas à me la poser.
