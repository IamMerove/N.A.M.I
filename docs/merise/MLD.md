# Modèle logique de données (MLD) — NAMI

Obtenu à partir du MCD (voir mcd.png et dictionnaire_donnees.md).

Notation : clé primaire en **gras**, clé étrangère précédée de #.

## Règles de passage appliquées

| N° | Règle | Application |
|---|---|---|
| R1 | Chaque entité devient une table, son identifiant devient la clé primaire | 11 entités -> 11 tables (+ 3 tables d'association par R5 = 14 tables) |
| R2 | Association (1,1)-(0,n) : clé étrangère côté (1,1) | SITUER, APPARTENIR |
| R3 | Association (0,1)-(0,n) : clé étrangère nullable côté (0,1) | GENERER |
| R4 | Identification relative : la clé étrangère entre dans la clé primaire | SUIVRE, CONTENIR |
| R5 | Association (0,n)/(1,n)-(0,n)/(1,n) : nouvelle table, clé primaire = clés étrangères | TRAVERSER, MENTIONNER, PREVOIR |

## Schéma relationnel

### Territoire
- commune (**insee_code**, nom_commune, code_departement, latitude, longitude, contour)
- refuge (**refuge_id**, nom_refuge, capacite_accueil, statut, position_gps, #insee_code)
- route_risque (**route_id**, nom_route, niveau_risque, zone_critique, trace)
- traverser (**#route_id, #insee_code**)

### Cyclones
- cyclone (**cyclone_id**, nom_cyclone)
- position_cyclone (**#cyclone_id, date_observation**, type_systeme, latitude, longitude, vent_max_kt, rafales_kt, pression_hpa)

### Prévisions
- run_prevision (**run_id**, date_run_utc, date_collecte)
- echeance_prevision (**#run_id, echeance_h**, prevision_utc, ile_temperature_moy_c, ile_rafale_max_kmh, ile_pluie_cumul_max_mm, ile_pression_min_hpa, depression_latitude, depression_longitude, depression_pression_hpa)
- prevision_commune (**#(run_id, echeance_h), #insee_code**, nb_points_grille, temperature_moy_c, humidite_moy_pct, vent_moy_kmh, vent_direction_deg, rafale_max_kmh, pression_min_hpa, nebulosite_moy_pct, pluie_cumul_mm, pluie_intervalle_mm)

### Communiqués
- communique (**communique_id**, url, titre, date_publication, contenu, est_meteo, date_collecte)
- mentionner (**#communique_id, #insee_code**)

### Utilisateurs
- organisme (**organisme_id**, nom_organisme, type_organisme)
- utilisateur (**utilisateur_id**, nom, prenom, email, mot_de_passe_hash, role, actif, date_creation, date_derniere_connexion, #organisme_id)
- journal_acces (**acces_id**, date_acces, methode, ressource, code_retour, adresse_ip, #utilisateur_id)

## Contraintes complémentaires

| Table | Contrainte | Raison |
|---|---|---|
| communique | url unique | Évite les doublons quand le scraper repasse sur les mêmes pages |
| utilisateur | email unique | Un compte par adresse |
| journal_acces | utilisateur_id nullable | Anonymisation des journaux d'un compte supprimé (RGPD) |
| refuge | capacite_accueil > 0 | Cohérence métier |
| refuge, route_risque, utilisateur | statut, niveau_risque, role limités à une liste de valeurs | Cohérence métier |
| echeance_prevision | echeance_h entre 3 et 48, multiple de 3 | Échéances AROME-OM collectées |

## Contraintes non exprimables dans le MLD

- Cardinalité minimale 1 de TRAVERSER côté ROUTE_RISQUE (une route traverse au moins une commune) : garantie par le script d'import.
- Cardinalité minimale 1 de CONTENIR et PREVOIR (un run a des échéances, une échéance a des prévisions par commune) : garantie par le script d'import, qui insère un run complet dans une seule transaction.

## Données calculées (non stockées)

Les indicateurs du jeu de données C3 (nombre de refuges et de routes à risque par commune, climatologie des cyclones, nombre de communiqués récents) ne sont pas stockés : ils se déduisent des tables. Une vue SQL reconstruit le jeu agrégé, ce qui évite les incohérences (3e forme normale).