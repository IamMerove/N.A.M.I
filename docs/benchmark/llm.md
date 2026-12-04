# Benchmark des LLM (C7)

Grille utilisée : [criteres.md](criteres.md).
Informations relevées sur les pages officielles le 04/12/2026. Les prix sont en dollars US, par million de tokens.

## 1. Services étudiés

| Service | Modèle testé | Pourquoi il est retenu |
|---|---|---|
| Mistral AI (API) | Mistral Small 4 (mistral-small-latest) | Entreprise française, point d'accès en UE, bon en français (évalué sur dossier, non testé) |
| OpenAI (API) | GPT-6 Luna (gpt-6-luna) | Référence du marché pour l'appel d'outils (évalué sur dossier, non testé) |
| Google Gemini (API) | Gemini 3.5 Flash-Lite (gemini-3.5-flash-lite) | Offre gratuite via Google AI Studio |
| Ollama (local) | Llama 3.1 8B (llama3.1:8b) | Gratuit, données locales, fonctionne sans internet |

Remarques sur le choix des modèles :
- OpenAI : les modèles « mini » prévus au départ (gpt-4o-mini, gpt-5-mini) sont indiqués « Deprecated » (en fin de vie). GPT-6 Luna est le modèle actuel le moins cher.
- Gemini : la version Flash-Lite est retenue plutôt que Flash, car elle est moins chère et plus légère, et gère aussi l'appel d'outils.

## 2. Services non étudiés

| Service | Raison |
|---|---|
| Anthropic Claude | API uniquement payante, pas d'offre gratuite pour tester |
| DeepSeek (API) | Serveurs en Chine, contrainte RGPD non respectée |
| Grands modèles open source en local (70B…) | Trop lourds pour la machine (8 Go de mémoire graphique) |
| Groq, Hugging Face Inference | Hébergeurs de modèles, pas des modèles : autre accès possible aux modèles open source |
| Qwen3 8B (local) | Un seul modèle local est testé : Llama 3.1 8B, déjà installé. Qwen3 reste une alternative si Llama est insuffisant |

## 3. Fiches des services

### Mistral AI : Mistral Small 4

Sources :
- Modèle : https://docs.mistral.ai/models/mistral-small-4-0-26-03
- Tarifs : https://docs.mistral.ai/inference/pricing
- Appel d'outils : https://docs.mistral.ai/capabilities/function_calling/
- Hébergement régional : https://docs.mistral.ai/inference/regional-inference
- Utilisation des données : https://help.mistral.ai/en/articles/455207-can-i-opt-out-of-my-input-or-output-data-being-used-for-training
- Analyse de cycle de vie : https://mistral.ai/news/our-contribution-to-a-global-environmental-standard-for-ai

| Critère | Information trouvée | Note (0-3) |
|---|---|---|
| Appel d'outils | Pris en charge et documenté (choix auto, forcé ou désactivé, appels en parallèle). Non testé | 2 (estimé) |
| Français et sources | Entreprise française, modèle multilingue. Non testé | 2 (estimé) |
| Coût | 0,15 $ en entrée et 0,60 $ en sortie. L'offre gratuite de la console ne donne pas accès à l'API (constaté le 04/12/2026) : il faut acheter des crédits prépayés, 10 € minimum | 2 |
| RGPD et hébergement | Point d'accès UE (api.eu.mistral.ai, +10 %) compatible avec l'appel d'outils ; en offre gratuite, les données servent à l'entraînement par défaut, mais on peut le désactiver dans le panneau d'administration | 3 |
| Éco-responsabilité | Analyse de cycle de vie publiée en 2025 avec l'ADEME et Carbone 4, relue par des tiers : 1,14 g de CO2e et 45 mL d'eau par réponse de 400 tokens. Elle porte sur Mistral Large 2, un modèle plus gros que Small 4 | 2 |
| Intégration | SDK Python officiel (mistralai), documentation claire | 3 |
| Latence | Non mesurée | 2 (estimé) |
| Taille du contexte | 256 000 tokens | 3 |

Prérequis et contraintes : compte Mistral, clé API, crédits prépayés (10 € minimum) pour accéder à l'API, désactiver l'entraînement sur les données dans l'administration, utiliser le point d'accès UE en production. Modèle sous licence Apache 2.0 (poids publiés).

Mistral n'est pas testé : lors de l'essai, l'API a répondu « You need a subscription to access this API » (erreur 402). Le budget du projet ne permet pas d'acheter des crédits pour l'instant. Le script de test est prêt (option --service mistral) pour le tester plus tard. Les critères qui demandent un test sont notés 2, une note prudente.

### OpenAI : GPT-6 Luna

Sources :
- Modèles : https://developers.openai.com/api/docs/models
- Tarifs : https://developers.openai.com/api/docs/pricing
- Appel d'outils : https://developers.openai.com/api/docs/guides/function-calling
- Utilisation des données : https://developers.openai.com/api/docs/guides/your-data
- Hébergement en Europe : https://developers.openai.com/api/docs/guides/data-residency

| Critère | Information trouvée | Note (0-3) |
|---|---|---|
| Appel d'outils | Pris en charge et documenté ; OpenAI conseille moins de 20 outils à la fois (NAMI en a une dizaine). Non testé | 2 (estimé) |
| Français et sources | Modèle multilingue. Non testé | 2 (estimé) |
| Coût | Pas d'offre gratuite trouvée pour l'API (crédits payants) ; 0,10 $ en entrée et 0,50 $ en sortie, le moins cher des services payants étudiés | 2 |
| RGPD et hébergement | Données de l'API non utilisées pour l'entraînement par défaut, conservées jusqu'à 30 jours (surveillance des abus). Hébergement en Europe possible, mais réservé aux organisations éligibles (contact commercial) avec un surcoût de 10 % ; sinon données traitées aux États-Unis | 1 |
| Éco-responsabilité | Aucun chiffre officiel trouvé sur la consommation des modèles de l'API | 0 |
| Intégration | SDK Python officiel (openai), format devenu un standard repris par d'autres services | 3 |
| Latence | Non mesurée | 2 (estimé) |
| Taille du contexte | 1 050 000 tokens | 3 |

Prérequis et contraintes : compte OpenAI, carte bancaire et crédits prépayés, clé API.

OpenAI n'est pas testé : l'API n'a pas d'offre gratuite et le budget du projet ne prévoit pas de crédits. Les critères qui demandent un test (appel d'outils, français, latence) sont notés 2, une note prudente.

### Google Gemini : Gemini 3.5 Flash-Lite

Sources :
- Modèle : https://aistudio.google.com/docs/models/gemini-3.5-flash-lite
- Tarifs : https://aistudio.google.com/docs/pricing
- Conditions d'utilisation : https://aistudio.google.com/docs/terms
- Limites de requêtes : https://aistudio.google.com/docs/rate-limits
- Mesure environnementale : https://cloud.google.com/blog/products/infrastructure/measuring-the-environmental-impact-of-ai-inference

| Critère | Information trouvée | Note (0-3) |
|---|---|---|
| Appel d'outils | Test : 5 questions sur 5 réussies (bon outil, bons arguments, accents respectés, aucun outil inutile) | 3 |
| Français et sources | Test : réponses claires en bon français, la source est citée à chaque fois (nom de l'outil, titre et date du communiqué) | 3 |
| Coût | Gratuit pour tester ; 0,30 $ en entrée et 2,50 $ en sortie en payant. Les conditions imposent l'offre payante pour une application utilisée par des personnes dans l'Espace économique européen, ce qui est le cas de NAMI (La Réunion fait partie de l'UE) | 2 |
| RGPD et hébergement | En offre gratuite, les données servent à améliorer les produits Google, sauf pour les utilisateurs de l'Espace économique européen, à qui les règles de l'offre payante s'appliquent. Aucun hébergement en Europe garanti trouvé ; entreprise américaine | 1 |
| Éco-responsabilité | Google publie une mesure par requête : 0,24 Wh, 0,03 g de CO2e et 0,26 mL d'eau (requête médiane de l'application Gemini, mai 2025, non vérifiée par un tiers). Pas de chiffre propre à Flash-Lite | 2 |
| Intégration | SDK Python officiel, documentation complète | 3 |
| Latence | Test : 3,7 s en moyenne par question (deux appels au modèle quand un outil est utilisé) | 3 |
| Taille du contexte | 1 048 576 tokens | 3 |

Prérequis et contraintes : compte Google, clé API Google AI Studio, passage à l'offre payante pour la mise en service. Google réserve l'API à un usage professionnel, pas grand public, ce qui correspond à NAMI.

### Ollama (local) : Llama 3.1 8B

Sources :
- Modèle : https://ollama.com/library/llama3.1
- Appel d'outils dans Ollama : https://ollama.com/blog/tool-support
- Licence : https://www.llama.com/llama3_1/license/

| Critère | Information trouvée | Note (0-3) |
|---|---|---|
| Appel d'outils | Test : 3 questions sur 5 réussies. Erreurs : « Saint-Benoit » sans accent (la commune ne serait pas trouvée en base) et recherche inutile dans les communiqués pour un simple « Bonjour » | 1 |
| Français et sources | Test : bon français, mais sources vagues (« Selon les informations disponibles ») au lieu du nom de l'outil | 2 |
| Coût | Gratuit (seulement l'électricité de la machine) | 3 |
| RGPD et hébergement | Tout reste sur la machine, aucune donnée envoyée ; fonctionne sans internet | 3 |
| Éco-responsabilité | Petit modèle (8 milliards de paramètres), pas de centre de données ; consommation mesurable sur notre machine, mais aucun chiffre publié | 2 |
| Intégration | Bibliothèque Python ollama, et format compatible avec le SDK OpenAI | 3 |
| Latence | Test : 8,5 s en moyenne (16 s pour la première question, le temps de charger le modèle) | 2 |
| Taille du contexte | 128 000 tokens | 3 |

Prérequis et contraintes : Ollama installé, 4,9 Go à télécharger, carte graphique conseillée (RTX 4060 avec 8 Go sur la machine du projet). Licence Llama 3.1 Community : obligation d'afficher « Built with Llama » si l'application est diffusée. Lors du premier essai, le chargement du modèle a échoué par manque de mémoire (16 Go de RAM partagés avec le reste de la machine) ; il a fonctionné au deuxième essai.

## 4. Critères éliminatoires

Les quatre services gèrent l'appel d'outils, répondent en français, ont une bibliothèque Python et leurs conditions permettent notre usage. Aucun n'est éliminé.

## 5. Test d'appel d'outils

Script : [scripts/benchmark_llm.py](../../scripts/benchmark_llm.py). Résultats détaillés : [resultats_test_llm.md](resultats_test_llm.md).

Protocole :
- 5 questions en français posées à chaque modèle, avec 5 outils qui imitent l'API NAMI (prévisions, refuges, routes à risque, cyclones, communiqués) ;
- les outils renvoient des données fictives : le test ne dépend ni de la base ni de l'API ;
- on vérifie l'outil choisi et ses arguments, puis on lit la réponse finale (français, source citée) ;
- température 0 (réponses les plus stables possible), temps mesuré pour chaque question.

Barème des notes issues du test :
- Appel d'outils : 5/5 = 3, 4/5 = 2, 3/5 = 1, moins = 0 ;
- Latence : moins de 5 s = 3, de 5 à 10 s = 2, plus de 10 s = 1.

| Service | Bons appels d'outils | Temps moyen | Sources citées |
|---|---|---|---|
| Gemini 3.5 Flash-Lite | 5/5 | 3,7 s | Oui, à chaque réponse |
| Llama 3.1 8B (local) | 3/5 | 8,5 s | Non, formulation vague |

Limites du test : 5 questions seulement, une seule série, données fictives. Il suffit pour comparer, pas pour garantir la fiabilité en situation réelle : un jeu de questions plus large sera utilisé pour tester l'agent (C12).

## 6. Score final

Calcul : somme (poids × note) / 3, sur 100. « estimé » = service non testé, note prudente de 2.

| Critère (poids) | Gemini 3.5 Flash-Lite | Mistral Small 4 | Llama 3.1 8B (local) | GPT-6 Luna |
|---|---|---|---|---|
| Appel d'outils (25) | 3 | 2 (estimé) | 1 | 2 (estimé) |
| Français et sources (20) | 3 | 2 (estimé) | 2 | 2 (estimé) |
| Coût (15) | 2 | 2 | 3 | 2 |
| RGPD et hébergement (15) | 1 | 3 | 3 | 1 |
| Éco-responsabilité (10) | 2 | 2 | 2 | 0 |
| Intégration (5) | 3 | 3 | 3 | 3 |
| Latence (5) | 3 | 2 (estimé) | 2 | 2 (estimé) |
| Contexte (5) | 3 | 3 | 3 | 3 |
| **Score sur 100** | **81,7** | **75,0** | **71,7** | **58,3** |

Exemple pour Gemini : (25×3 + 20×3 + 15×2 + 15×1 + 10×2 + 5×3 + 5×3 + 5×3) / 3 = 245 / 3 = 81,7.

## 7. Conclusion et recommandation

**Services qui répondent au besoin**

| Service | Avantages | Inconvénients |
|---|---|---|
| Gemini 3.5 Flash-Lite | Meilleur résultat au test (5/5, sources citées), rapide, gratuit pour développer | Entreprise américaine, pas d'hébergement en UE garanti ; offre payante obligatoire pour la mise en service dans l'UE |
| Llama 3.1 8B (local) | Gratuit, aucune donnée ne sort, fonctionne sans internet | Moins fiable (3/5), sources vagues, demande une machine avec carte graphique et assez de mémoire |
| Mistral Small 4 | Entreprise française, point d'accès UE, analyse de cycle de vie publiée | Non testé : accès à l'API payant (10 € minimum) |

**Service qui couvre moins bien le besoin** : GPT-6 Luna (OpenAI). Il n'a pas d'offre gratuite, ne publie aucune donnée environnementale, et l'hébergement en Europe est réservé aux organisations éligibles. Il n'est pas retenu.

**Recommandation**

1. **Gemini 3.5 Flash-Lite comme LLM principal pour développer l'agent.** C'est le plus fiable au test et il est gratuit pendant le développement. Pour limiter le risque RGPD, l'agent n'envoie au modèle que des données publiques (prévisions, refuges, communiqués) et aucune donnée personnelle des agents. La mise en service passera par l'offre payante, où Google n'utilise pas les données.
2. **Llama 3.1 8B en local comme solution de secours**, si internet est coupé pendant un cyclone. Le code reste le même, puisque les deux services utilisent le même format d'API : on change seulement l'adresse et le nom du modèle.
3. **Mistral Small 4 à tester dès que le budget le permet.** C'est la meilleure option pour l'hébergement en UE. S'il obtient au test un résultat proche de Gemini, il deviendra le choix recommandé pour la mise en service.
