-- =====================================================================
-- NAMI - Données initiales (référentiel Source 4)
-- Exécuté après init_schema.sql. Idempotent grâce à ON CONFLICT.
-- Les données collectées (cyclones, prévisions, communiqués) sont
-- chargées par le script d'import, pas ici.
-- =====================================================================

-- 1. Les 24 communes (codes INSEE officiels, coordonnées approximatives du centre-ville)
--    Les contours (contour) seront importés plus tard depuis l'IGN (ADMIN EXPRESS).
INSERT INTO commune (insee_code, nom_commune, code_departement, latitude, longitude) VALUES
    ('97401', 'Les Avirons',             '974', -21.240, 55.339),
    ('97402', 'Bras-Panon',              '974', -20.998, 55.678),
    ('97403', 'Entre-Deux',              '974', -21.247, 55.471),
    ('97404', 'L''Étang-Salé',           '974', -21.266, 55.366),
    ('97405', 'Petite-Île',              '974', -21.354, 55.565),
    ('97406', 'La Plaine-des-Palmistes', '974', -21.135, 55.629),
    ('97407', 'Le Port',                 '974', -20.937, 55.293),
    ('97408', 'La Possession',           '974', -20.926, 55.336),
    ('97409', 'Saint-André',             '974', -20.963, 55.651),
    ('97410', 'Saint-Benoît',            '974', -21.034, 55.713),
    ('97411', 'Saint-Denis',             '974', -20.882, 55.451),
    ('97412', 'Saint-Joseph',            '974', -21.378, 55.619),
    ('97413', 'Saint-Leu',               '974', -21.170, 55.288),
    ('97414', 'Saint-Louis',             '974', -21.286, 55.411),
    ('97415', 'Saint-Paul',              '974', -21.010, 55.270),
    ('97416', 'Saint-Pierre',            '974', -21.339, 55.478),
    ('97417', 'Saint-Philippe',          '974', -21.358, 55.767),
    ('97418', 'Sainte-Marie',            '974', -20.897, 55.549),
    ('97419', 'Sainte-Rose',             '974', -21.129, 55.796),
    ('97420', 'Sainte-Suzanne',          '974', -20.906, 55.607),
    ('97421', 'Salazie',                 '974', -21.028, 55.540),
    ('97422', 'Le Tampon',               '974', -21.278, 55.518),
    ('97423', 'Les Trois-Bassins',       '974', -21.104, 55.298),
    ('97424', 'Cilaos',                  '974', -21.134, 55.472)
ON CONFLICT (insee_code) DO NOTHING;

-- 2. Routes à risque (tracés simplifiés, coordonnées approximatives en WGS84)
INSERT INTO route_risque (nom_route, niveau_risque, zone_critique, trace)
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
ON CONFLICT (nom_route) DO NOTHING;

-- 3. Communes traversées par chaque route (association TRAVERSER)
INSERT INTO traverser (route_id, insee_code)
SELECT r.route_id, c.insee_code
FROM (VALUES
    ('RN1 Route du Littoral', 'Saint-Denis'),
    ('RN1 Route du Littoral', 'La Possession'),
    ('RD48 Route de Salazie', 'Saint-André'),
    ('RD48 Route de Salazie', 'Salazie'),
    ('RN5 Route de Cilaos',   'Saint-Louis'),
    ('RN5 Route de Cilaos',   'Cilaos'),
    ('RN3 Route des Plaines', 'Le Tampon'),
    ('RN3 Route des Plaines', 'La Plaine-des-Palmistes'),
    ('RN3 Route des Plaines', 'Saint-Benoît')
) AS v(nom_route, nom_commune)
JOIN route_risque r ON r.nom_route = v.nom_route
JOIN commune c      ON c.nom_commune = v.nom_commune
ON CONFLICT DO NOTHING;

-- 4. Refuges : DONNÉES FICTIVES de démonstration (à remplacer par la liste officielle
--    des centres d'hébergement d'urgence de la Préfecture)
--    Le code INSEE est retrouvé par jointure sur le nom de la commune.
INSERT INTO refuge (nom_refuge, capacite_accueil, statut, position_gps, insee_code)
SELECT v.nom_refuge, v.capacite, v.statut,
       ST_SetSRID(ST_MakePoint(v.lon, v.lat), 4326), c.insee_code
FROM (VALUES
    ('Refuge démo - Saint-Denis centre', 250, 'Saint-Denis',  'OPERATIONNEL', 55.451, -20.882),
    ('Refuge démo - Saint-Pierre',       180, 'Saint-Pierre', 'OPERATIONNEL', 55.478, -21.339),
    ('Refuge démo - Saint-Paul',         150, 'Saint-Paul',   'OPERATIONNEL', 55.270, -21.010),
    ('Refuge démo - Salazie',             60, 'Salazie',      'OPERATIONNEL', 55.540, -21.028),
    ('Refuge démo - Cilaos',              80, 'Cilaos',       'FERME',        55.472, -21.134),
    ('Refuge démo - Saint-Benoît',       120, 'Saint-Benoît', 'EN_TRAVAUX',   55.713, -21.034)
) AS v(nom_refuge, capacite, nom_commune, statut, lon, lat)
JOIN commune c ON c.nom_commune = v.nom_commune
ON CONFLICT (nom_refuge) DO NOTHING;

-- 5. Organismes utilisateurs (démonstration, aucune donnée personnelle)
--    Les comptes agents seront créés avec l'API (C5), mots de passe hachés.
INSERT INTO organisme (nom_organisme, type_organisme) VALUES
    ('PIROI - Croix-Rouge française', 'ONG'),
    ('Préfecture de La Réunion',      'ETAT'),
    ('SDIS 974',                      'SECOURS')
ON CONFLICT (nom_organisme) DO NOTHING;