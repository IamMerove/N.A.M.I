-- Données initiales de la base NAMI (Source 4)
-- Exécuté après init_schema.sql. Idempotent grâce à ON CONFLICT / NOT EXISTS.

-- 1. Les 24 communes de La Réunion (codes INSEE officiels)
-- Les contours (geom) seront importés plus tard depuis un fichier IGN (ADMIN EXPRESS).
INSERT INTO communes_reunion (insee_code, nom_commune, code_departement) VALUES
    ('97401', 'Les Avirons', '974'),
    ('97402', 'Bras-Panon', '974'),
    ('97403', 'Entre-Deux', '974'),
    ('97404', 'L''Étang-Salé', '974'),
    ('97405', 'Petite-Île', '974'),
    ('97406', 'La Plaine-des-Palmistes', '974'),
    ('97407', 'Le Port', '974'),
    ('97408', 'La Possession', '974'),
    ('97409', 'Saint-André', '974'),
    ('97410', 'Saint-Benoît', '974'),
    ('97411', 'Saint-Denis', '974'),
    ('97412', 'Saint-Joseph', '974'),
    ('97413', 'Saint-Leu', '974'),
    ('97414', 'Saint-Louis', '974'),
    ('97415', 'Saint-Paul', '974'),
    ('97416', 'Saint-Pierre', '974'),
    ('97417', 'Saint-Philippe', '974'),
    ('97418', 'Sainte-Marie', '974'),
    ('97419', 'Sainte-Rose', '974'),
    ('97420', 'Sainte-Suzanne', '974'),
    ('97421', 'Salazie', '974'),
    ('97422', 'Le Tampon', '974'),
    ('97423', 'Les Trois-Bassins', '974'),
    ('97424', 'Cilaos', '974')
ON CONFLICT (insee_code) DO NOTHING;

-- 2. Axes routiers à risque (tracés simplifiés, coordonnées approximatives en WGS84)
INSERT INTO axes_routiers_risque (nom_route, niveau_risque, zone_critique, geom_trace)
SELECT v.nom_route, v.niveau_risque, v.zone_critique, ST_GeomFromText(v.wkt, 4326)
FROM (VALUES
    ('RN1 Route du Littoral', 'ELEVE', 'Falaise entre Saint-Denis et La Possession (chutes de blocs, houle)',
     'LINESTRING(55.445 -20.876, 55.400 -20.890, 55.360 -20.920, 55.335 -20.935)'),
    ('RD48 Route de Salazie', 'ELEVE', 'Gorges de la Rivière du Mât (éboulements)',
     'LINESTRING(55.650 -20.960, 55.600 -20.990, 55.540 -21.030, 55.520 -21.065)'),
    ('RN5 Route de Cilaos', 'ELEVE', 'Route aux 400 virages (éboulements, fortes pluies)',
     'LINESTRING(55.410 -21.280, 55.430 -21.220, 55.460 -21.170, 55.470 -21.135)'),
    ('RN3 Route des Plaines', 'MOYEN', 'Col de Bellevue (brouillard, ravines)',
     'LINESTRING(55.480 -21.340, 55.570 -21.230, 55.630 -21.130, 55.710 -21.030)')
) AS v(nom_route, niveau_risque, zone_critique, wkt)
WHERE NOT EXISTS (SELECT 1 FROM axes_routiers_risque a WHERE a.nom_route = v.nom_route);

-- 3. Refuges sécurisés : DONNÉES FICTIVES de démonstration (à remplacer par la liste officielle
--    des centres d'hébergement d'urgence de la Préfecture)
INSERT INTO refuges_securises (nom_refuge, capacite_accueil, commune, statut, geom_point)
SELECT v.nom_refuge, v.capacite, v.commune, v.statut, ST_SetSRID(ST_MakePoint(v.lon, v.lat), 4326)
FROM (VALUES
    ('Refuge démo - Saint-Denis centre', 250, 'Saint-Denis', 'OPERATIONNEL', 55.451, -20.882),
    ('Refuge démo - Saint-Pierre', 180, 'Saint-Pierre', 'OPERATIONNEL', 55.478, -21.339),
    ('Refuge démo - Saint-Paul', 150, 'Saint-Paul', 'OPERATIONNEL', 55.270, -21.010),
    ('Refuge démo - Salazie', 60, 'Salazie', 'OPERATIONNEL', 55.540, -21.028),
    ('Refuge démo - Cilaos', 80, 'Cilaos', 'FERME', 55.472, -21.134),
    ('Refuge démo - Saint-Benoît', 120, 'Saint-Benoît', 'EN_TRAVAUX', 55.713, -21.034)
) AS v(nom_refuge, capacite, commune, statut, lon, lat)
WHERE NOT EXISTS (SELECT 1 FROM refuges_securises r WHERE r.nom_refuge = v.nom_refuge);
