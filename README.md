# NAMI — Notre Alerte Météo Insulaire

NAMI est une application d'alerte météo pour La Réunion. Elle croise les prévisions
du modèle AROME-OM de Météo-France avec l'historique des cyclones, les communiqués
de la Préfecture et des données locales (communes, refuges, routes à risque) pour
informer la population, commune par commune, des dangers à venir.

Projet réalisé dans le cadre du titre professionnel « Développeur en intelligence
artificielle » (Simplon, référentiel 2023).

## Sources de données

| N° | Type de source | Contenu | Script |
|----|----------------|---------|--------|
| 1 | API REST | Prévisions AROME-OM Océan Indien (Météo-France), format GRIB2 | src/collector/api_meteo.py |
| 2 | Fichier | Trajectoires des cyclones du sud-ouest de l'océan Indien, 1987-2026 (CSV) | src/collector/csv_collector.py |
| 3 | Scraping | Communiqués de presse de la Préfecture de La Réunion | src/collector/scraper_vigilance.py |
| 4 | Base de données | Communes, refuges et routes à risque (PostgreSQL / PostGIS) | src/collector/db_collector.py |
| 5 | Big data | Historique des prévisions interrogé avec Apache Spark | src/collector/bigdata_collector.py |

Les 5 sources sont ensuite agrégées en un jeu de données unique
(src/aggregation/nami_aggregator.py) : une ligne par commune et par échéance de prévision.

## Prérequis

- **Python 3.12** et le gestionnaire de projet **uv** (https://docs.astral.sh/uv/)
- **Docker Desktop** pour la base PostgreSQL/PostGIS et le serveur Spark
- Un compte sur le **portail API de Météo-France** (https://portail-api.meteofrance.fr),
  abonné à l'API « Paquet AROME-OM »
- **Git**

Sous Windows, la bibliothèque de lecture des fichiers GRIB2 (eccodes) est installée
automatiquement avec les dépendances Python. Sous Linux ou macOS, installez-la avec
le gestionnaire de paquets du système (par exemple `sudo apt install libeccodes-dev`).

## Installation

1. Cloner le dépôt :

   ```bash
   git clone https://github.com/IamMerove/N.A.M.I.git
   cd N.A.M.I
   ```

2. Installer les dépendances (uv crée l'environnement virtuel `.venv`) :

   ```bash
   uv sync
   ```

3. Créer le fichier de configuration à partir du modèle :

   ```bash
   cp .env.example .env
   ```

   Sous PowerShell : `Copy-Item .env.example .env`

4. Renseigner le fichier `.env` :

   | Variable | Rôle |
   |----------|------|
   | NAMI_METEO_APPLICATION_ID | Identifiant d'application Météo-France (recommandé : un jeton neuf est généré à chaque exécution) |
   | NAMI_METEO_API_KEY | Clé API fixe, à utiliser seulement sans APPLICATION_ID |
   | POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB, POSTGRES_PORT | Accès à la base locale créée par Docker |
   | DATABASE_URL | Même accès, au format SQLAlchemy : postgresql+psycopg2://utilisateur:motdepasse@localhost:5432/base |
   | SPARK_REMOTE | Adresse du serveur Spark Connect (par défaut sc://localhost:15002) |
   | NAMI_JWT_SECRET | Clé secrète de signature des tokens de l'API. À générer avec : uv run python -c "import secrets; print(secrets.token_hex(32))" |

   Le fichier `.env` contient des secrets : il est exclu du dépôt par `.gitignore`
   et ne doit jamais être commité.

## Lancer l'infrastructure (Docker)

PostgreSQL/PostGIS et Spark tournent dans des conteneurs : aucune installation
locale n'est nécessaire en dehors de Docker Desktop.

```bash
docker compose up -d
docker compose ps
```

| Service | Conteneur | Port | Rôle |
|---------|-----------|------|------|
| db | nami_db | 5432 | Base PostgreSQL/PostGIS (Source 4) |
| spark | nami_spark | 15002 (Spark Connect), 4040 (interface web) | Système big data (Source 5) |

Au premier démarrage, la base est créée et remplie automatiquement par
`sql/init_schema.sql` puis `sql/seed_data.sql`. Ces scripts ne sont exécutés
que si le volume de données est vide : pour repartir d'une base neuve,
supprimer le volume avec `docker compose down -v`.

Le suivi des requêtes Spark est consultable sur http://localhost:4040.

Pour arrêter les services : `docker compose down`.

## Collecte des données (compétence C1)

Les commandes se lancent depuis la racine du projet. L'ordre compte : la Source 5
interroge les prévisions produites par la Source 1, et la Source 4 a besoin du
conteneur de base de données.

```bash
# Source 1 - API Météo-France : téléchargement du dernier run AROME-OM (16 échéances)
# puis conversion GRIB2 -> Parquet dans data/processed/meteo/
uv run python src/collector/api_meteo.py

# Source 2 - Fichier CSV des cyclones : nettoyage vers data/raw/cyclones_cleaned.csv
uv run python src/collector/csv_collector.py

# Source 3 - Scraping des communiqués de la Préfecture -> JSON horodaté dans data/raw/
uv run python src/collector/scraper_vigilance.py

# Source 4 - Base PostgreSQL/PostGIS (conteneur nami_db démarré)
uv run python src/collector/db_collector.py

# Source 5 - Requêtes Spark SQL sur l'historique Parquet (conteneur nami_spark démarré)
uv run python src/collector/bigdata_collector.py
```

| Source | Fichiers produits |
|--------|-------------------|
| 1 | data/processed/meteo/run=AAAAMMJJHH/echeance=XXXH/part-0.parquet |
| 2 | data/raw/cyclones_cleaned.csv |
| 3 | data/raw/prefecture_communiques_raw_AAAAMMJJ_HHMMSS.json |
| 4 | data/raw/communes_reunion.csv, refuge_securises.csv, routes_haut_risque.csv |
| 5 | data/raw/bigdata/*.csv (contrôle des runs, centres dépressionnaires, synthèse Réunion, alertes rafales) |

Les prévisions Parquet (environ 300 Mo par run) ne sont pas versionnées : elles se
régénèrent avec la Source 1. Les fichiers GRIB2 bruts sont supprimés après conversion.

Le scraper (Source 3) lit par défaut la première page de la liste, soit 10 communiqués.
Deux options permettent de récupérer davantage :

```bash
# Toute l'archive depuis 2016 (77 pages, environ 770 communiqués), 2 s entre deux requêtes
uv run python -m src.collector.scraper_vigilance --max-pages 77 --delay 2
```

En cas de coupure par le serveur, le scraper réessaie jusqu'à 5 fois en espaçant ses
tentatives. Si une page reste inaccessible, les communiqués déjà lus sont sauvegardés
avec le statut « partial ».

## Agrégation des données (compétence C3)

Le script fusionne les 5 sources en un jeu de données unique : **une ligne par
commune et par échéance de prévision** (24 communes x 16 échéances = 384 lignes).

```bash
# Dernier run disponible
uv run python src/aggregation/nami_aggregator.py

# Ou un run précis
uv run python src/aggregation/nami_aggregator.py --run 2026113000
```

Pré-requis : les 5 collectes ont été lancées pour le même run AROME-OM.

| Fichier produit (data/aggregated/) | Contenu |
|------------------------------------|---------|
| nami_dataset_run<run>.parquet | Jeu de données final (types conservés) |
| nami_dataset_run<run>.csv | Même contenu en CSV, lisible dans un tableur |
| rapport_qualite_run<run>.json | Lignes lues, rejetées (avec le motif) et retenues pour chaque source, contrôles du jeu final |

Traitements appliqués :

- **Suppression des entrées corrompues** : valeurs obligatoires manquantes, valeurs
  hors bornes physiques, positions hors bassin cyclonique, dates invalides, doublons.
- **Homogénéisation des formats** : dates en UTC et en heure locale (UTC+4), vitesses
  en km/h, codes INSEE sur 5 caractères, noms de communes comparés sans accents.
- **Contrôles bloquants** sur le jeu final : pas de doublon commune + échéance,
  nombre de lignes attendu, colonnes obligatoires remplies.

Les coordonnées des communes (data/reference/communes_coordonnees.csv) sont
approximatives, en attendant l'import des contours IGN dans PostGIS.

## Base de données (compétence C4)

### Choix du SGBD

Les données sont stockées dans **PostgreSQL 16 avec l'extension PostGIS** :

- **Relationnel** : les données sont structurées et liées entre elles (une prévision
  concerne une commune, un communiqué mentionne des communes). Les clés étrangères et
  les contraintes CHECK garantissent leur cohérence.
- **Géographique** : PostGIS stocke et interroge les positions des cyclones, des
  refuges et des routes (calculs de distance, appartenance à une zone).
- **Évolutif** : l'extension pgvector permettra de stocker, dans la même base, les
  vecteurs des communiqués pour l'assistant IA prévu dans la suite du projet.
- **Libre et gratuit**, et lancé en conteneur Docker : même environnement sur tous les postes.

### Modélisation (méthode Merise)

| Étape | Document |
|-------|----------|
| Dictionnaire de données | docs/merise/dictionnaire_donnees.md |
| Modèle conceptuel (MCD) | docs/merise/mcd.png (source modifiable : docs/merise/mcd.svg) |
| Modèle logique (MLD) et règles de passage | docs/merise/MLD.md |
| Modèle physique (MPD) | sql/init_schema.sql |

Le modèle compte 14 tables :

| Domaine | Tables |
|---------|--------|
| Référentiel géographique | commune, refuge, route_risque, traverser |
| Cyclones | cyclone, position_cyclone |
| Prévisions météo | run_prevision, echeance_prevision, prevision_commune |
| Communiqués | communique, mentionner |
| Utilisateurs | organisme, utilisateur, journal_acces |

### Import des données

Une fois les collectes (C1) et l'agrégation (C3) faites, le script d'import charge les
fichiers produits dans la base. Le conteneur nami_db doit être démarré.

```bash
# Les trois domaines
uv run python -m src.database.nami_importer

# Un seul domaine
uv run python -m src.database.nami_importer --only cyclones
uv run python -m src.database.nami_importer --only communiques

# Les prévisions d'un run précis (par défaut le plus récent)
uv run python -m src.database.nami_importer --only previsions --run 2026113000
```

| Domaine | Fichier lu | Tables alimentées |
|---------|------------|-------------------|
| cyclones | data/raw/cyclones_cleaned.csv | cyclone, position_cyclone |
| previsions | data/aggregated/nami_dataset_run*.parquet | run_prevision, echeance_prevision, prevision_commune |
| communiques | data/raw/prefecture_communiques_raw_*.json | communique, mentionner |

Le référentiel (communes, refuges, routes, organismes) est chargé au premier
démarrage du conteneur par sql/seed_data.sql.

- **Relançable sans doublon** : une ligne déjà présente est mise à jour au lieu
  d'être insérée une seconde fois.
- **Tout ou rien** : chaque domaine est importé dans une seule transaction. En cas
  d'erreur, rien n'est écrit pour ce domaine.
- **Lignes invalides** : elles sont écartées avant insertion, et leur nombre est
  affiché dans le journal avec le motif du rejet.

## Données personnelles (RGPD)

Seules deux tables contiennent des données personnelles : utilisateur (comptes des
agents des organismes partenaires) et journal_acces (adresses IP). Le registre des
traitements, les durées de conservation et les droits des personnes sont décrits dans
docs/rgpd/registre_traitements.md.

Les durées de conservation sont appliquées par un script de purge, à lancer **une
fois par mois** :

| Données | Règle |
|---------|-------|
| Journaux d'accès | Supprimés au-delà de 6 mois |
| Comptes sans connexion depuis 24 mois | Supprimés, leurs journaux restants sont anonymisés |
| Comptes sans connexion depuis 12 mois | Désactivés |

```bash
# Simulation : affiche le nombre de lignes concernées sans rien modifier
uv run python -m src.database.rgpd_purge --dry-run

# Application
uv run python -m src.database.rgpd_purge
```

Pour tester la purge sur une base de développement, sql/test_rgpd_purge.sql crée
quatre comptes fictifs, un par cas de figure :

```bash
docker exec -i nami_db psql -U nami_user -d nami_db < sql/test_rgpd_purge.sql
```

## API REST (compétence C5)

L'API met les données de la base à disposition des autres composants du projet.
Elle est développée avec FastAPI. Le conteneur nami_db doit être démarré.

```bash
uv run uvicorn src.api.main:app --reload
```

La documentation OpenAPI, générée automatiquement, est disponible sur
http://localhost:8000/docs. Elle permet aussi de tester chaque endpoint.

### Endpoints

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| POST | /token | Connexion (email + mot de passe), renvoie un token valable 30 minutes |
| GET | /moi | Compte de l'agent connecté |
| GET | /communes | Les 24 communes de La Réunion |
| GET | /communes/{insee_code}/previsions | Prévisions du dernier run pour une commune |
| GET | /refuges?commune=&ouverts= | Refuges sécurisés avec coordonnées GPS, filtres facultatifs sur la commune et les refuges opérationnels |
| GET | /routes-risque | Routes à risque avec les communes traversées |
| GET | /cyclones?nom= | Liste des cyclones, filtre facultatif sur le nom |
| GET | /cyclones/{cyclone_id}/positions | Trajectoire d'un cyclone |
| GET | /communiques?meteo=&limite= | Derniers communiqués de la Préfecture |
| GET | /communiques/{communique_id} | Un communiqué avec son texte complet |

### Authentification

L'API est réservée aux agents des organismes partenaires : tous les endpoints de
données exigent un token. Il n'y a pas d'inscription libre, un administrateur crée
les comptes :

```bash
uv run python -m src.api.creer_compte --email agent@piroi.test --nom Agent --prenom Test --organisme 1
```

Pour se connecter dans la documentation : bouton **Authorize**, email dans le champ
username, puis mot de passe.

### Sécurité

- **Mots de passe** : seule leur empreinte bcrypt est stockée, jamais le mot de passe.
- **Tokens JWT** : signés avec la clé NAMI_JWT_SECRET, ils expirent au bout de 30 minutes.
  Un compte désactivé ne peut plus accéder aux données.
- **Injection SQL** : les valeurs envoyées par l'utilisateur sont transmises en paramètres,
  jamais collées dans le texte des requêtes.
- **Messages d'erreur** : le même message pour un email inconnu ou un mauvais mot de
  passe, pour ne pas révéler quels comptes existent.
- **Paramètres contrôlés** : une valeur hors limites est refusée (erreur 422).
- **Journal des accès** : chaque appel est enregistré dans journal_acces (méthode,
  ressource, code de retour, adresse IP, agent). Ce journal est purgé au bout de
  6 mois (voir la section RGPD).

## Veille technique et réglementaire (compétence C6)

Le plan de veille (thématiques, sources, fiabilité, outils) est décrit dans
docs/veille/plan_de_veille.md.

- **Collecte automatique** : src/veille/collecte_rss.py lit 14 flux RSS (CNIL,
  Commission européenne, OWASP, Hugging Face, Mistral, LangGraph…), garde les
  articles des 7 derniers jours liés au projet (filtrage par mots-clés) et écrit
  une note hebdomadaire dans le coffre Obsidian (variable NAMI_OBSIDIAN_VAULT du .env).
- **Planification** : scripts/veille_hebdo.bat est lancé chaque vendredi à 10h45
  par le planificateur de tâches Windows, avant le créneau de veille de 11h à 12h.
  Les exécutions sont tracées dans logs/veille.log.
- **Partage** : une synthèse accessible par semaine dans docs/veille/syntheses/,
  rédigée à partir du modèle modele_synthese.md.

```bash
# Collecte manuelle (la note de la semaine n'est pas écrasée si elle existe)
uv run python -m src.veille.collecte_rss

# Sur 14 jours, en écrasant la note existante
uv run python -m src.veille.collecte_rss --jours 14 --forcer

# Création de la tâche planifiée (Git Bash)
MSYS_NO_PATHCONV=1 schtasks /Create /TN "NAMI veille hebdo" /TR "C:\chemin\vers\NAMI\scripts\veille_hebdo.bat" /SC WEEKLY /D FRI /ST 10:45
```

## Benchmark des services d'IA (compétence C7)

Avant de construire l'agent NAMI, trois choix ont été comparés : le LLM, le modèle
d'embeddings (pour la recherche dans les communiqués) et le framework d'agent.
Chaque benchmark suit la même démarche : besoin, options étudiées et écartées,
fiches tirées des pages officielles (datées), test pratique, score pondéré sur 100
et recommandation.

- **Critères communs** (contraintes, critères éliminatoires, grille pondérée) :
  docs/benchmark/criteres.md

| Benchmark | Test pratique | Choix retenu | Score |
|---|---|---|---|
| LLM (docs/benchmark/llm.md) | 5 questions en français avec appel d'outils | Gemini 3.5 Flash-Lite pour le développement, Llama 3.1 8B en local en secours | 81,7 et 71,7 / 100 |
| Embeddings (docs/benchmark/embeddings.md) | 8 questions reformulées sur les communiqués réels | bge-m3 en local (Ollama, 1024 dimensions) | 95,0 / 100 |
| Framework d'agent (docs/benchmark/frameworks.md) | Le même agent écrit de 3 façons, 4 questions | LangGraph, traces avec Langfuse | 88,3 / 100 |

Les résultats détaillés de chaque test sont dans les fichiers resultats_test_*.md du
même dossier. Le secours local par Ollama sert à garder l'agent utilisable si internet
est coupé pendant un cyclone.

Les scripts de test sont dans scripts/. Les bibliothèques testées ne sont pas ajoutées
au projet : elles sont installées seulement le temps du test.

```bash
# Benchmark des LLM (clé GEMINI_API_KEY dans le .env, Ollama démarré pour Llama)
uv run python scripts/benchmark_llm.py

# Benchmark des modèles d'embeddings
uv run python scripts/benchmark_embeddings.py

# Benchmark des frameworks d'agent
uv run --with langchain --with langchain-openai --with langchain-google-genai --with "crewai[google-genai]" python scripts/benchmark_frameworks.py
```

## Pilotage du projet (compétence C16)

Le projet est piloté en **Scrum allégé** : sprints de 2 semaines, tableau Kanban public
et rituels courts (planification, point hebdomadaire, revue, rétrospective).

- **Tableau de pilotage** : https://github.com/users/IamMerove/projects/2
- **Méthode** (rôles, rituels, définition de « terminé ») : docs/agile/methode.md
- **Notes de sprint** : docs/agile/sprints/

Chaque ticket est livré par une pull request qui le ferme automatiquement au merge.

## Tests

```bash
uv run pytest
```

Les tests vérifient :

- **agrégation** : sur des données volontairement corrompues, les lignes invalides et
  les doublons sont bien écartés ;
- **API** : accès refusé sans token, connexion refusée avec un mauvais mot de passe,
  réponses des endpoints, erreurs 404 et 422. Ces tests utilisent la base de
  développement : le conteneur nami_db doit être démarré.

## Arborescence du projet

```text
NAMI/
├── data/
│   ├── raw/                  # Données brutes collectées (sources 2 à 5)
│   │   └── bigdata/          # Extractions Spark SQL (source 5)
│   ├── processed/meteo/      # Prévisions AROME-OM en Parquet (non versionné)
│   ├── reference/            # Données de référence (coordonnées des communes)
│   └── aggregated/           # Jeu de données final et rapport qualité
├── docs/
│   ├── agile/                # Méthode de pilotage et notes de sprint
│   ├── benchmark/            # Benchmarks des services d'IA et résultats des tests
│   ├── merise/               # Dictionnaire de données, MCD, MLD
│   ├── rgpd/                 # Registre des traitements de données personnelles
│   └── veille/               # Plan de veille et synthèses hebdomadaires
├── scripts/                  # Lanceur de la veille (planificateur Windows) et scripts de benchmark
├── sql/
│   ├── init_schema.sql       # Modèle physique : création des 14 tables PostGIS
│   ├── seed_data.sql         # Référentiel (communes, routes, refuges, organismes)
│   └── test_rgpd_purge.sql   # Comptes fictifs pour tester la purge RGPD
├── src/
│   ├── collector/            # Un script par source de données
│   ├── aggregation/          # Agrégation des 5 sources
│   ├── database/             # Import en base et purge RGPD
│   ├── api/                  # API REST (FastAPI)
│   └── veille/               # Collecte des flux RSS de veille
├── tests/                    # Tests automatisés (pytest)
├── docker-compose.yml        # Services PostgreSQL/PostGIS et Spark
├── .env.example              # Modèle de configuration (à copier en .env)
└── pyproject.toml            # Dépendances Python (gérées par uv)
```

## Compétences couvertes

| Compétence | Réalisation |
|------------|-------------|
| C1 - Automatiser l'extraction de données | 5 collecteurs : API REST, fichier, scraping, base de données, big data |
| C2 - Développer des requêtes SQL d'extraction | Requêtes PostgreSQL (db_collector.py) et Spark SQL documentées et optimisées (bigdata_collector.py) |
| C3 - Agréger et nettoyer les données | nami_aggregator.py, rapport qualité, tests |
| C4 - Créer une base de données | Modélisation Merise (dictionnaire, MCD, MLD), PostgreSQL/PostGIS (14 tables), script d'import, registre RGPD et purge |
| C5 - Développer une API REST | API FastAPI (10 endpoints), documentation OpenAPI, authentification JWT, journal des accès, tests |
| C6 - Organiser une veille technique et réglementaire | Plan de veille, 14 sources qualifiées, collecte RSS automatique vers Obsidian, synthèses hebdomadaires accessibles |
| C7 - Identifier des services d'IA préexistants | Benchmarks LLM, embeddings et frameworks d'agent : critères pondérés, tests pratiques, recommandations (docs/benchmark/) |
| C16 - Coordonner la réalisation technique (agile) | Scrum allégé, tableau GitHub Projects public, méthode et notes de sprint dans docs/agile/ |

Ce tableau est complété au fil du projet.