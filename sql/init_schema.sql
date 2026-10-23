-- Activation de l'extension PostGIS pour la gestion spatiale--
CREATE EXTENSION IF NOT EXISTS postgis

-- 1. Table : Référentiel géographique des communes de la Réunion
CREATE TABLE IF NOT EXISTS communes_reunion (
    insee_code VARCHART(5) PRIMARY KEY,
    non_commune VARCHAR(100) NOT NULL,
    code_departement VARCHAR(3) NOT NULL DEFAULT '974',
    geom GEOMETRY(Polygon, 4326)
);
-- 2. Table : Cartographie des axes routiers à haut risque
CREATE TABLE IF NOT EXISTS axes_routiers_risque (
    route_id SERIAL PRIMARY KEY,
    nom_route VARCHAR(150) NOT NULL,
    niveau_risque VARCHAR(50) NOT NULL,
    zone_critique VARCHAR(150),
    geom_tracette GEOMETRY(LineString, 4326)
);
-- 3. Table : Localisation des refuges sécurisés
CREATE TABLE IF NOT EXISTS refuges_securises (
    refuge_id SERIAL PRIMARY KEY,
    non_refuge VARCHAR(150) NOT NULL,
    capacite_accueil INTEGER NOT NULL,
    commune VARCHAR(100) NOT NULL,
    statut VARCHAR(50) NOT NULL,
    geom_point GEOMETRY(Point, 4236)
);

-- Indexation poir optimiser les performances des requêtes spatiales et textuelles(C2)
CREATE INDEX IF NOT EXISTS idx_commune ON commune_reunion(code_departement);
CREATE INDEX IF NOT EXISTS idx_route_nom ON axes_routiers_risque(nom_route);
CREATE INDEX IF NOT EXISTS idx_refuges_statut ON refuges_securises(statut);
