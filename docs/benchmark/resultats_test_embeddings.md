# Résultats du test des embeddings (C7)

Test lancé le 04/12/2026 à 15:12 avec scripts/benchmark_embeddings.py,
sur les 10 communiqués de la Préfecture collectés le 30/11/2026 et 8 questions.

La marge est l'écart de similarité entre le bon communiqué et le meilleur des autres :
plus elle est grande, plus le modèle sépare nettement les sujets (négative = mauvais classement).

## Synthèse

| Modèle | Dimension | Top 1 | Top 3 | Rang moyen | Marge moyenne | Temps total (s) |
|---|---|---|---|---|---|---|
| gemini-embedding-2 (API) | 768 | 8/8 | 8/8 | 1.0 | 0.121 | 4.1 |
| bge-m3 (local, Ollama) | 1024 | 8/8 | 8/8 | 1.0 | 0.166 | 5.1 |
| nomic-embed-text (local, Ollama) | 768 | 6/8 | 7/8 | 1.5 | 0.049 | 4.9 |

## gemini-embedding-2 (API)

| Question | Rang du bon communiqué | Marge | Communiqué classé 1er |
|---|---|---|---|
| Quelles communes manquent d'eau en ce moment ? | 1 | 0.134 | Sécheresse : une ressource en eau toujours sous tension |
| Combien coûte le litre de diesel ce mois-ci ? | 1 | 0.117 | Baisse de 11 centimes du gazole, hausse du sans-plomb de 11 centimes |
| Un exercice de secours a-t-il été organisé à l'aéroport ? | 1 | 0.123 | Se préparer pour mieux faire face aux situations d’urgence |
| Qui est le nouveau secrétaire général pour les affaires régionales ? | 1 | 0.093 | Nomination de Madame Agathe Cury en qualité de SGAR de La Réunion |
| Que fait l'État contre un restaurant construit illégalement sur la plage ? | 1 | 0.022 | Planch’Alizé : les services de l’État ont constaté l’absence de démontage et poursuivent leur action |
| Les petits crédits à la consommation sont-ils mieux encadrés ? | 1 | 0.205 | Black Friday 2026 : attention aux paiements en plusieurs fois, de nouvelles règles vous protègent |
| Des passeurs de drogue ont-ils été arrêtés à l'arrivée des avions ? | 1 | 0.120 | Lutte contre le narcotrafic : les services de l’État maintiennent la pression à Roland-Garros |
| Comment un agriculteur peut-il faire reconnaître son projet ? | 1 | 0.158 | Appel à candidatures « Projets d'avenir agricole » |

## bge-m3 (local, Ollama)

| Question | Rang du bon communiqué | Marge | Communiqué classé 1er |
|---|---|---|---|
| Quelles communes manquent d'eau en ce moment ? | 1 | 0.201 | Sécheresse : une ressource en eau toujours sous tension |
| Combien coûte le litre de diesel ce mois-ci ? | 1 | 0.168 | Baisse de 11 centimes du gazole, hausse du sans-plomb de 11 centimes |
| Un exercice de secours a-t-il été organisé à l'aéroport ? | 1 | 0.120 | Se préparer pour mieux faire face aux situations d’urgence |
| Qui est le nouveau secrétaire général pour les affaires régionales ? | 1 | 0.112 | Nomination de Madame Agathe Cury en qualité de SGAR de La Réunion |
| Que fait l'État contre un restaurant construit illégalement sur la plage ? | 1 | 0.037 | Planch’Alizé : les services de l’État ont constaté l’absence de démontage et poursuivent leur action |
| Les petits crédits à la consommation sont-ils mieux encadrés ? | 1 | 0.275 | Black Friday 2026 : attention aux paiements en plusieurs fois, de nouvelles règles vous protègent |
| Des passeurs de drogue ont-ils été arrêtés à l'arrivée des avions ? | 1 | 0.180 | Lutte contre le narcotrafic : les services de l’État maintiennent la pression à Roland-Garros |
| Comment un agriculteur peut-il faire reconnaître son projet ? | 1 | 0.235 | Appel à candidatures « Projets d'avenir agricole » |

## nomic-embed-text (local, Ollama)

| Question | Rang du bon communiqué | Marge | Communiqué classé 1er |
|---|---|---|---|
| Quelles communes manquent d'eau en ce moment ? | 1 | 0.092 | Sécheresse : une ressource en eau toujours sous tension |
| Combien coûte le litre de diesel ce mois-ci ? | 1 | 0.012 | Baisse de 11 centimes du gazole, hausse du sans-plomb de 11 centimes |
| Un exercice de secours a-t-il été organisé à l'aéroport ? | 1 | 0.070 | Se préparer pour mieux faire face aux situations d’urgence |
| Qui est le nouveau secrétaire général pour les affaires régionales ? | 4 | -0.042 | Lutte contre le narcotrafic : les services de l’État maintiennent la pression à Roland-Garros |
| Que fait l'État contre un restaurant construit illégalement sur la plage ? | 1 | 0.066 | Planch’Alizé : les services de l’État ont constaté l’absence de démontage et poursuivent leur action |
| Les petits crédits à la consommation sont-ils mieux encadrés ? | 1 | 0.108 | Black Friday 2026 : attention aux paiements en plusieurs fois, de nouvelles règles vous protègent |
| Des passeurs de drogue ont-ils été arrêtés à l'arrivée des avions ? | 2 | -0.040 | Se préparer pour mieux faire face aux situations d’urgence |
| Comment un agriculteur peut-il faire reconnaître son projet ? | 1 | 0.129 | Appel à candidatures « Projets d'avenir agricole » |
