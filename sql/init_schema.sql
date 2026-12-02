-- =====================================================================
-- NAMI - Modèle physique de données (MPD) - PostgreSQL 16 / PostGIS 3.4
-- Traduction du MLD (docs/merise/MLD.md). Exécuté au premier démarrage
-- du conteneur nami_db (volume vide).
-- =====================================================================

CREATE EXTENSION IF NOT EXISTS postgis;

-- ---------------------------------------------------------------------
-- 1. Territoire (Source 4)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS commune (
    insee_code        VARCHAR(5)   PRIMARY KEY,
    nom_commune       VARCHAR(100) NOT NULL,
    code_departement  VARCHAR(3)   NOT NULL DEFAULT '974',
    latitude          DOUBLE PRECISION,
    longitude         DOUBLE PRECISION,
    contour           GEOMETRY(MultiPolygon, 4326),
    CONSTRAINT ck_commune_insee CHECK (insee_code ~ '^974[0-9]{2}$')
);

CREATE TABLE IF NOT EXISTS refuge (
    refuge_id         SERIAL       PRIMARY KEY,
    nom_refuge        VARCHAR(150) NOT NULL UNIQUE,
    capacite_accueil  INTEGER      NOT NULL CHECK (capacite_accueil > 0),
    statut            VARCHAR(20)  NOT NULL
        CHECK (statut IN ('OPERATIONNEL', 'FERME', 'SATURE', 'EN_TRAVAUX')),
    position_gps           GEOMETRY(Point, 4326),
    insee_code        VARCHAR(5)   NOT NULL
        REFERENCES commune (insee_code) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS route_risque (
    route_id          SERIAL       PRIMARY KEY,
    nom_route         VARCHAR(150) NOT NULL UNIQUE,
    niveau_risque     VARCHAR(20)  NOT NULL
        CHECK (niveau_risque IN ('FAIBLE', 'MOYEN', 'ELEVE')),
    zone_critique     VARCHAR(150),
    trace             GEOMETRY(LineString, 4326)
);

-- Association TRAVERSER (n-n) : règle R5
CREATE TABLE IF NOT EXISTS traverser (
    route_id          INTEGER      NOT NULL REFERENCES route_risque (route_id) ON DELETE CASCADE,
    insee_code        VARCHAR(5)   NOT NULL REFERENCES commune (insee_code) ON DELETE CASCADE,
    PRIMARY KEY (route_id, insee_code)
);

-- ---------------------------------------------------------------------
-- 2. Cyclones (Source 2)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS cyclone (
    cyclone_id        VARCHAR(12)  PRIMARY KEY,
    nom_cyclone       VARCHAR(50)
);

-- Identification relative (règle R4) : la clé étrangère entre dans la clé primaire
CREATE TABLE IF NOT EXISTS position_cyclone (
    cyclone_id        VARCHAR(12)  NOT NULL REFERENCES cyclone (cyclone_id) ON DELETE CASCADE,
    date_observation  TIMESTAMPTZ  NOT NULL,
    type_systeme      VARCHAR(50),
    latitude          DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude         DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    vent_max_kt       REAL,
    rafales_kt        REAL,
    pression_hpa      REAL,
    PRIMARY KEY (cyclone_id, date_observation)
);

-- ---------------------------------------------------------------------
-- 3. Prévisions AROME-OM (Sources 1 et 5, agrégation C3)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS run_prevision (
    run_id            VARCHAR(10)  PRIMARY KEY CHECK (run_id ~ '^[0-9]{10}$'),
    date_run_utc      TIMESTAMPTZ  NOT NULL,
    date_collecte     TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS echeance_prevision (
    run_id                  VARCHAR(10) NOT NULL REFERENCES run_prevision (run_id) ON DELETE CASCADE,
    echeance_h              SMALLINT    NOT NULL CHECK (echeance_h BETWEEN 3 AND 48 AND echeance_h % 3 = 0),
    prevision_utc           TIMESTAMPTZ NOT NULL,
    ile_temperature_moy_c   REAL,
    ile_rafale_max_kmh      REAL,
    ile_pluie_cumul_max_mm  REAL,
    ile_pression_min_hpa    REAL,
    depression_latitude     DOUBLE PRECISION,
    depression_longitude    DOUBLE PRECISION,
    depression_pression_hpa REAL,
    PRIMARY KEY (run_id, echeance_h)
);

-- Association PREVOIR (n-n, porteuse de données) : règle R5
CREATE TABLE IF NOT EXISTS prevision_commune (
    run_id              VARCHAR(10) NOT NULL,
    echeance_h          SMALLINT    NOT NULL,
    insee_code          VARCHAR(5)  NOT NULL REFERENCES commune (insee_code) ON DELETE CASCADE,
    nb_points_grille    INTEGER     NOT NULL CHECK (nb_points_grille > 0),
    temperature_moy_c   REAL,
    humidite_moy_pct    REAL CHECK (humidite_moy_pct BETWEEN 0 AND 100),
    vent_moy_kmh        REAL CHECK (vent_moy_kmh >= 0),
    vent_direction_deg  REAL CHECK (vent_direction_deg BETWEEN 0 AND 360),
    rafale_max_kmh      REAL CHECK (rafale_max_kmh >= 0),
    pression_min_hpa    REAL,
    nebulosite_moy_pct  REAL CHECK (nebulosite_moy_pct BETWEEN 0 AND 100),
    pluie_cumul_mm      REAL CHECK (pluie_cumul_mm >= 0),
    pluie_intervalle_mm REAL CHECK (pluie_intervalle_mm >= 0),
    PRIMARY KEY (run_id, echeance_h, insee_code),
    FOREIGN KEY (run_id, echeance_h)
        REFERENCES echeance_prevision (run_id, echeance_h) ON DELETE CASCADE
);

-- ---------------------------------------------------------------------
-- 4. Communiqués de la Préfecture (Source 3, corpus du futur assistant RAG)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS communique (
    communique_id     SERIAL       PRIMARY KEY,
    url               VARCHAR(500) NOT NULL UNIQUE,
    titre             VARCHAR(300) NOT NULL,
    date_publication  DATE,
    contenu           TEXT,
    est_meteo         BOOLEAN      NOT NULL DEFAULT FALSE,
    date_collecte     TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- Association MENTIONNER (n-n) : règle R5
CREATE TABLE IF NOT EXISTS mentionner (
    communique_id     INTEGER      NOT NULL REFERENCES communique (communique_id) ON DELETE CASCADE,
    insee_code        VARCHAR(5)   NOT NULL REFERENCES commune (insee_code) ON DELETE CASCADE,
    PRIMARY KEY (communique_id, insee_code)
);

-- ---------------------------------------------------------------------
-- 5. Utilisateurs (données personnelles, voir docs/rgpd/)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS organisme (
    organisme_id      SERIAL       PRIMARY KEY,
    nom_organisme     VARCHAR(150) NOT NULL UNIQUE,
    type_organisme    VARCHAR(30)  NOT NULL
        CHECK (type_organisme IN ('ONG', 'ETAT', 'COLLECTIVITE', 'SECOURS'))
);

CREATE TABLE IF NOT EXISTS utilisateur (
    utilisateur_id           SERIAL       PRIMARY KEY,
    nom                      VARCHAR(100) NOT NULL,
    prenom                   VARCHAR(100) NOT NULL,
    email                    VARCHAR(255) NOT NULL UNIQUE,
    mot_de_passe_hash        VARCHAR(255) NOT NULL,
    role                     VARCHAR(20)  NOT NULL DEFAULT 'LECTEUR'
        CHECK (role IN ('ADMIN', 'OPERATEUR', 'LECTEUR')),
    actif                    BOOLEAN      NOT NULL DEFAULT TRUE,
    date_creation            TIMESTAMPTZ  NOT NULL DEFAULT now(),
    date_derniere_connexion  TIMESTAMPTZ,
    organisme_id             INTEGER      NOT NULL
        REFERENCES organisme (organisme_id) ON DELETE RESTRICT
);

-- GENERER (0,1) : SET NULL = anonymisation des journaux d'un compte supprimé (RGPD)
CREATE TABLE IF NOT EXISTS journal_acces (
    acces_id          BIGSERIAL    PRIMARY KEY,
    date_acces        TIMESTAMPTZ  NOT NULL DEFAULT now(),
    methode           VARCHAR(10)  NOT NULL,
    ressource         VARCHAR(255) NOT NULL,
    code_retour       SMALLINT     NOT NULL,
    adresse_ip        VARCHAR(45),
    utilisateur_id    INTEGER
        REFERENCES utilisateur (utilisateur_id) ON DELETE SET NULL
);

COMMENT ON COLUMN utilisateur.nom IS 'Donnée personnelle (RGPD)';
COMMENT ON COLUMN utilisateur.prenom IS 'Donnée personnelle (RGPD)';
COMMENT ON COLUMN utilisateur.email IS 'Donnée personnelle (RGPD) - adresse professionnelle';
COMMENT ON COLUMN utilisateur.mot_de_passe_hash IS 'Empreinte du mot de passe (bcrypt), jamais en clair';
COMMENT ON COLUMN journal_acces.adresse_ip IS 'Donnée personnelle (RGPD) - conservée 6 mois maximum';

-- ---------------------------------------------------------------------
-- 6. Index
-- ---------------------------------------------------------------------
-- Clés étrangères (non indexées automatiquement par PostgreSQL)
CREATE INDEX IF NOT EXISTS idx_refuge_commune        ON refuge (insee_code);
CREATE INDEX IF NOT EXISTS idx_traverser_commune     ON traverser (insee_code);
CREATE INDEX IF NOT EXISTS idx_prevision_commune     ON prevision_commune (insee_code);
CREATE INDEX IF NOT EXISTS idx_mentionner_commune    ON mentionner (insee_code);
CREATE INDEX IF NOT EXISTS idx_utilisateur_organisme ON utilisateur (organisme_id);
CREATE INDEX IF NOT EXISTS idx_journal_utilisateur   ON journal_acces (utilisateur_id);

-- Filtres fréquents
CREATE INDEX IF NOT EXISTS idx_commune_departement   ON commune (code_departement);
CREATE INDEX IF NOT EXISTS idx_refuge_statut         ON refuge (statut);
CREATE INDEX IF NOT EXISTS idx_communique_date       ON communique (date_publication);
CREATE INDEX IF NOT EXISTS idx_journal_date          ON journal_acces (date_acces);  -- purge RGPD

-- Spatial
CREATE INDEX IF NOT EXISTS idx_commune_contour       ON commune USING GIST (contour);
CREATE INDEX IF NOT EXISTS idx_refuge_position       ON refuge USING GIST (position_gps);
CREATE INDEX IF NOT EXISTS idx_route_trace           ON route_risque USING GIST (trace);