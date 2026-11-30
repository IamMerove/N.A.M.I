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

## Tests

```bash
uv run pytest
```

Les tests vérifient, sur des données volontairement corrompues, que l'agrégation
écarte bien les lignes invalides et les doublons.

## Arborescence du projet

```text
NAMI/
├── data/
│   ├── raw/                  # Données brutes collectées (sources 2 à 5)
│   │   └── bigdata/          # Extractions Spark SQL (source 5)
│   ├── processed/meteo/      # Prévisions AROME-OM en Parquet (non versionné)
│   ├── reference/            # Données de référence (coordonnées des communes)
│   └── aggregated/           # Jeu de données final et rapport qualité
├── sql/
│   ├── init_schema.sql       # Création des tables PostGIS
│   └── seed_data.sql         # Données initiales (communes, routes, refuges)
├── src/
│   ├── collector/            # Un script par source de données
│   └── aggregation/          # Agrégation des 5 sources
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

Ce tableau est complété au fil du projet.