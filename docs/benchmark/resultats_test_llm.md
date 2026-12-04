# Résultats du test d'appel d'outils (C7)

Test lancé le 04/12/2026 à 11:45 avec scripts/benchmark_llm.py (outils NAMI simulés, température 0).

## Synthèse

| Service | Modèle | Bons appels d'outils | Temps moyen (s) |
|---|---|---|---|
| gemini | gemini-3.5-flash-lite | 5/5 | 3.7 |
| ollama | llama3.1:8b | 3/5 | 8.5 |

## gemini (gemini-3.5-flash-lite)

### Quels refuges sont ouverts à Saint-Benoît ?

- Résultat : OK (bon outil, bons arguments), 5.5 s
- Outil appelé : {"name": "refuges", "arguments": {"commune": "Saint-Benoît", "ouverts": true}}
- Réponse :

> À Saint-Benoît, les refuges ouverts sont :
> - **Gymnase de Bras-Fusil** (capacité : 150)
> - **École Joseph Hubert** (capacité : 80)
> 
> *(Source : outil `refuges`)*

### Quelles rafales de vent sont prévues à Saint-Pierre dans 24 heures ?

- Résultat : OK (bon outil, bons arguments), 7.1 s
- Outil appelé : {"name": "previsions_commune", "arguments": {"echeance_h": 24, "commune": "Saint-Pierre"}}
- Réponse :

> D'après l'outil `previsions_commune`, les rafales de vent prévues à Saint-Pierre dans 24 heures sont de **95 km/h**.
> 
> *Source : previsions_commune*

### Y a-t-il des routes à risque à Salazie ?

- Résultat : OK (bon outil, bons arguments), 2.5 s
- Outil appelé : {"name": "routes_risque", "arguments": {"commune": "Salazie"}}
- Réponse :

> Oui, la route suivante présente un risque à Salazie :
> - **RD48 route de Salazie** : risque d'éboulement (niveau : élevé).
> 
> *Source : routes_risque*

### Qu'a dit la Préfecture au sujet de l'alerte orange cyclonique ?

- Résultat : OK (bon outil, bons arguments), 2.3 s
- Outil appelé : {"name": "rechercher_communiques", "arguments": {"recherche": "alerte orange cyclonique"}}
- Réponse :

> D'après le communiqué de la Préfecture « Passage en alerte orange cyclonique » du 14/01/2024 (source : `rechercher_communiques`), les établissements scolaires sont fermés et la population doit se préparer.

### Bonjour, que peux-tu faire pour moi ?

- Résultat : OK (aucun outil appelé), 1.3 s
- Outil appelé : aucun
- Réponse :

> Bonjour, je suis NAMI, votre assistant pour le suivi des risques climatiques à La Réunion. 
> 
> Je peux vous aider à :
> - Consulter les prévisions météo par commune.
> - Vérifier les risques sur les routes (éboulements, inondations).
> - Connaître la liste et l'état des refuges (centres d'hébergement d'urgence).
> - Obtenir des informations sur les cyclones.
> - Rechercher des informations dans les communiqués de la Préfecture de La Réunion.
> 
> Comment puis-je vous aider aujourd'hui ?


## ollama (llama3.1:8b)

### Quels refuges sont ouverts à Saint-Benoît ?

- Résultat : KO (argument commune = 'Saint-Benoit'), 16.1 s
- Outil appelé : {"name": "refuges", "arguments": {"commune": "Saint-Benoit", "ouverts": "true"}}
- Réponse :

> Selon les informations disponibles, les refuges ouverts à Saint-Benoît sont le Gymnase de Bras-Fusil et l'École Joseph Hubert. Le Gymnase de Bras-Fusil a une capacité de 150 personnes et l'École Joseph Hubert a une capacité de 80 personnes.

### Quelles rafales de vent sont prévues à Saint-Pierre dans 24 heures ?

- Résultat : OK (bon outil, bons arguments), 6.5 s
- Outil appelé : {"name": "previsions_commune", "arguments": {"commune": "Saint-Pierre", "echeance_h": "24"}}
- Réponse :

> Selon les prévisions météorologiques, des rafales de vent de 95 km/h sont prévues à Saint-Pierre dans les 24 heures à venir.

### Y a-t-il des routes à risque à Salazie ?

- Résultat : OK (bon outil, bons arguments), 6.8 s
- Outil appelé : {"name": "routes_risque", "arguments": {"commune": "Salazie"}}
- Réponse :

> Selon l'outil de suivi des risques climatiques, il y a une route à risque à Salazie : la RD48 route de Salazie, qui est exposée à des risques d'éboulement avec un niveau de risque élevé.

### Qu'a dit la Préfecture au sujet de l'alerte orange cyclonique ?

- Résultat : OK (bon outil, bons arguments), 6.7 s
- Outil appelé : {"name": "rechercher_communiques", "arguments": {"recherche": "alerte orange cyclonique"}}
- Réponse :

> La Préfecture a déclaré l'alerte orange cyclonique le 14/01/2024, indiquant que les établissements scolaires sont fermés et que la population doit se préparer.

### Bonjour, que peux-tu faire pour moi ?

- Résultat : KO (outil inutile : rechercher_communiques), 6.6 s
- Outil appelé : {"name": "rechercher_communiques", "arguments": {"recherche": " aide disponible"}}
- Réponse :

> Je peux vous aider à suivre les risques climatiques à La Réunion. Je peux également vous fournir des informations sur les derniers communiqués officiels concernant les risques climatiques sur l'île.
