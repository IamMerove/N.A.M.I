# Benchmark des modèles d'embeddings (C7)

Grille de départ : [criteres.md](criteres.md), section 5.
Informations relevées sur les pages officielles le 04/12/2026. Les prix sont en dollars US, par million de tokens.

## 1. Besoin

L'agent NAMI doit retrouver les communiqués de la Préfecture qui répondent à une question (RAG). Chaque communiqué est transformé en vecteur par un modèle d'embeddings, puis stocké dans PostgreSQL avec l'extension pgvector. Une question est transformée de la même façon, et on cherche les communiqués aux vecteurs les plus proches.

Le modèle doit donc :
- bien comprendre le français, y compris quand la question n'utilise pas les mots du communiqué (« diesel » pour « gazole ») ;
- produire des vecteurs que pgvector peut indexer : **2 000 dimensions au maximum** pour le type vector avec un index HNSW ou IVFFlat ([documentation pgvector](https://github.com/pgvector/pgvector)) ;
- respecter les contraintes du projet : budget proche de zéro, RGPD, et si possible fonctionner sans internet.

Le même modèle doit servir à la fois pour les communiqués et pour les questions : changer de modèle oblige à recalculer tous les vecteurs.

## 2. Services étudiés

| Modèle | Type | Pourquoi il est retenu |
|---|---|---|
| gemini-embedding-2 | API Google | Même fournisseur que le LLM recommandé, gratuit pour tester, plus de 100 langues |
| bge-m3 | Local (Ollama) | Modèle multilingue open source de référence, plus de 100 langues |
| nomic-embed-text | Local (Ollama) | Très léger, déjà installé ; permet de voir si un modèle surtout anglais suffit |
| Mistral Embed | API Mistral | Entreprise française, point d'accès UE (évalué sur dossier, non testé) |
| OpenAI text-embedding-3-small | API OpenAI | Référence du marché (évalué sur dossier, non testé) |

## 3. Services non étudiés

| Service | Raison |
|---|---|
| Mistral Multimodal Embed | Repéré pendant la veille (semaine 49). Modèle image, vidéo et texte, prévu pour une carte graphique de serveur (H100 ou H200) : trop lourd, et la partie image et vidéo ne sert pas à NAMI |
| Cohere, Voyage AI | API payantes sans avantage particulier pour le français par rapport aux services étudiés |
| Grands modèles d'embeddings open source (plusieurs milliards de paramètres) | Trop lourds pour la machine du projet |

## 4. Fiches des services

### gemini-embedding-2 (Google)

Sources : https://aistudio.google.com/docs/embeddings, https://aistudio.google.com/docs/pricing, https://aistudio.google.com/docs/openai

| Critère | Information trouvée |
|---|---|
| Qualité en français | Plus de 100 langues annoncées. Test : 8/8 |
| Dimension | 3 072 par défaut, réductible (768 et 1 536 recommandés). **Réglée à 768** pour rester sous la limite de pgvector |
| Coût | Gratuit pour tester ; 0,20 $ par million de tokens en payant. Offre payante obligatoire pour la mise en service dans l'UE (même règle que pour le LLM) |
| RGPD et hébergement | Entreprise américaine, pas d'hébergement en UE garanti ; en offre gratuite, les données servent à améliorer les produits Google (sauf utilisateurs de l'Espace économique européen) |
| Éco-responsabilité | Pas de chiffre propre aux embeddings ; Google publie seulement une mesure par requête pour l'application Gemini |
| Prérequis | Clé API Google AI Studio ; formats de texte recommandés (« task: search result \| query: … » pour les questions) ; point d'accès compatible OpenAI encore en bêta |

### bge-m3 (BAAI, en local avec Ollama)

Sources : https://ollama.com/library/bge-m3, https://huggingface.co/BAAI/bge-m3

| Critère | Information trouvée |
|---|---|
| Qualité en français | Plus de 100 langues annoncées. Test : 8/8, meilleure marge des trois |
| Dimension | 1 024, directement compatible avec pgvector |
| Coût | Gratuit (licence MIT), seulement l'électricité de la machine |
| RGPD et hébergement | Tout reste sur la machine, fonctionne sans internet |
| Éco-responsabilité | 567 millions de paramètres, pas de centre de données ; aucun chiffre publié |
| Prérequis | Ollama installé, 1,2 Go à télécharger ; textes jusqu'à 8 000 tokens ; aucune consigne à ajouter aux questions |

### nomic-embed-text (Nomic, en local avec Ollama)

Sources : https://ollama.com/library/nomic-embed-text, https://huggingface.co/nomic-ai/nomic-embed-text-v1.5

| Critère | Information trouvée |
|---|---|
| Qualité en français | Modèle indiqué « English » sur sa fiche. Test : 6/8, deux erreurs (nomination du SGAR, narcotrafic à l'aéroport) |
| Dimension | 768, compatible avec pgvector |
| Coût | Gratuit (licence Apache 2.0) |
| RGPD et hébergement | Tout reste sur la machine, fonctionne sans internet |
| Éco-responsabilité | Le plus léger (274 Mo) ; aucun chiffre publié |
| Prérequis | Ollama installé ; préfixes obligatoires « search_document: » et « search_query: » ; contexte de 2 000 tokens dans Ollama, les longs communiqués sont coupés |

### Mistral Embed (évalué sur dossier)

Sources : https://docs.mistral.ai/inference/embeddings/text-embeddings, https://docs.mistral.ai/inference/pricing

| Critère | Information trouvée |
|---|---|
| Qualité en français | Entreprise française ; non testé |
| Dimension | 1 024, compatible avec pgvector |
| Coût | 0,10 $ par million de tokens ; pas d'accès gratuit à l'API (crédits prépayés, 10 € minimum) |
| RGPD et hébergement | Point d'accès UE disponible |
| Éco-responsabilité | Analyse de cycle de vie publiée pour Mistral Large 2, pas pour Mistral Embed |
| Prérequis | Compte, clé API, crédits prépayés |

### OpenAI text-embedding-3-small (évalué sur dossier)

Source : https://developers.openai.com/api/docs/guides/embeddings

| Critère | Information trouvée |
|---|---|
| Qualité en français | Non testé |
| Dimension | 1 536 par défaut (réductible), compatible avec pgvector |
| Coût | Pas d'offre gratuite ; prix non trouvé sur les pages consultées |
| RGPD et hébergement | Entreprise américaine ; hébergement en Europe réservé aux organisations éligibles |
| Éco-responsabilité | Aucun chiffre officiel trouvé |
| Prérequis | Compte, carte bancaire, crédits prépayés |

## 5. Test de recherche dans les communiqués

Script : [scripts/benchmark_embeddings.py](../../scripts/benchmark_embeddings.py). Résultats détaillés : [resultats_test_embeddings.md](resultats_test_embeddings.md).

Protocole :
- les 10 vrais communiqués de la Préfecture collectés le 30/11/2026 ;
- 8 questions formulées autrement que les titres (« diesel » au lieu de « gazole », « secrétaire général pour les affaires régionales » au lieu de « SGAR ») ;
- le corpus contient des pièges : deux communiqués sur le domaine public maritime, deux sur le narcotrafic, deux sur l'aéroport Roland-Garros ;
- pour chaque question, on regarde le rang du bon communiqué et la **marge** : l'écart de similarité entre le bon communiqué et le meilleur des autres.

| Modèle | Top 1 | Top 3 | Marge moyenne | Temps (18 textes) |
|---|---|---|---|---|
| gemini-embedding-2 (768) | 8/8 | 8/8 | 0,121 | 4,1 s |
| bge-m3 (1 024) | 8/8 | 8/8 | 0,166 | 5,1 s |
| nomic-embed-text (768) | 6/8 | 7/8 | 0,049 | 4,9 s |

Lecture : Gemini et bge-m3 trouvent tous les bons communiqués. bge-m3 les sépare le plus nettement, ce qui compte quand le corpus passera à environ 770 communiqués. nomic-embed-text, entraîné surtout en anglais, se trompe deux fois.

Limites : 10 communiqués et 8 questions seulement ; les marges de modèles différents ne se comparent qu'approximativement. Le test sera refait sur l'archive complète une fois collectée.

## 6. Score

Poids propres aux embeddings, à partir des critères de [criteres.md](criteres.md) : la qualité de recherche passe en premier, car un mauvais communiqué retrouvé donne une mauvaise réponse à l'agent.

Notes de 0 à 3. Score = somme (poids × note) / 3, sur 100. « estimé » = non testé, note prudente de 2.

| Critère (poids) | bge-m3 | Mistral Embed | gemini-embedding-2 | nomic-embed-text | OpenAI 3-small |
|---|---|---|---|---|---|
| Qualité en français (35) | 3 | 2 (estimé) | 3 | 1 | 2 (estimé) |
| Coût (20) | 3 | 2 | 2 | 3 | 1 |
| RGPD et hébergement (20) | 3 | 3 | 1 | 3 | 1 |
| Éco-responsabilité (15) | 2 | 2 | 2 | 2 | 0 |
| Compatibilité pgvector (10) | 3 | 3 | 2 | 3 | 3 |
| **Score sur 100** | **95,0** | **76,7** | **71,7** | **71,7** | **46,7** |

Barème qualité : 8/8 = 3, 7/8 = 2, 6/8 = 1. Compatibilité pgvector : 3 si la dimension par défaut est indexable, 2 s'il faut la réduire.

## 7. Conclusion et recommandation

**Modèles qui répondent au besoin**

| Modèle | Avantages | Inconvénients |
|---|---|---|
| bge-m3 (local) | Meilleure séparation des sujets, gratuit, aucune donnée ne sort, fonctionne sans internet, 1 024 dimensions compatibles avec pgvector | Ollama doit tourner sur le serveur ; un peu plus lent que l'API |
| gemini-embedding-2 | Aussi précis au test, rapide | Données envoyées à Google, offre payante pour la mise en service, dimension à réduire |

**Modèles qui couvrent moins bien le besoin** : nomic-embed-text (moins bon en français), et les API payantes non testées (Mistral Embed, OpenAI).

**Recommandation : bge-m3 en local.** Les communiqués sont publics, mais garder la recherche en local rend NAMI moins dépendant d'internet, ce qui compte pendant un cyclone. C'est cohérent avec le choix de Llama 3.1 en secours : Ollama sert déjà pour le LLM local. Le LLM (Gemini) et le modèle d'embeddings sont indépendants : l'agent peut utiliser Gemini pour répondre et bge-m3 pour chercher.

Prérequis pour la suite (C8, ticket #28) : une image Docker PostgreSQL avec PostGIS **et** pgvector, une colonne vector(1024) pour les communiqués, et Ollama accessible depuis l'API NAMI.
