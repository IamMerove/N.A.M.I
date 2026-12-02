# Dictionnaire de données — NAMI

Types conceptuels : Texte(n), Entier, Réel, Date, DateHeure, Booléen.
Identifiants soulignés dans le MCD = notés **(id)** ici.

## Territoire

### COMMUNE
| Attribut | Type | Description |
|---|---|---|
| insee_code (id) | Texte(5) | Code INSEE officiel (97401 à 97424) |
| nom_commune | Texte(100) | Nom officiel |
| code_departement | Texte(3) | 974 pour La Réunion |
| latitude | Réel | Latitude du centre-ville (WGS84) |
| longitude | Réel | Longitude du centre-ville (WGS84) |
| contour | Géométrie | Contour administratif (MultiPolygon, import IGN ultérieur) |

### REFUGE
| Attribut | Type | Description |
|---|---|---|
| refuge_id (id) | Entier | Identifiant |
| nom_refuge | Texte(150) | Nom du refuge (données de démonstration) |
| capacite_accueil | Entier | Nombre de places (> 0) |
| statut | Texte(20) | OPERATIONNEL, FERME, SATURE, EN_TRAVAUX |
| position_gps  | Géométrie | Point GPS |

### ROUTE_RISQUE
| Attribut | Type | Description |
|---|---|---|
| route_id (id) | Entier | Identifiant |
| nom_route | Texte(150) | Ex. RN5 Route de Cilaos |
| niveau_risque | Texte(20) | FAIBLE, MOYEN, ELEVE |
| zone_critique | Texte(150) | Description du point dangereux |
| trace | Géométrie | Tracé simplifié (LineString) |

## Cyclones (historique 1987-2026)

### CYCLONE
| Attribut | Type | Description |
|---|---|---|
| cyclone_id (id) | Texte(12) | Identifiant Météo-France, ex. 01SWI1986 |
| nom_cyclone | Texte(50) | Nom baptisé (peut être vide) |

### POSITION_CYCLONE (identifiée relativement à CYCLONE)
| Attribut | Type | Description |
|---|---|---|
| date_observation (id relatif) | DateHeure | Date de l'observation (UTC) |
| type_systeme | Texte(50) | Ex. TEMPETE TROPICALE MODEREE |
| latitude | Réel | Position du centre |
| longitude | Réel | Position du centre |
| vent_max_kt | Réel | Vent moyen maximal (nœuds) |
| rafales_kt | Réel | Rafales (nœuds) |
| pression_hpa | Réel | Pression centrale |

## Prévisions AROME-OM

### RUN_PREVISION
| Attribut | Type | Description |
|---|---|---|
| run_id (id) | Texte(10) | AAAAMMJJHH, ex. 2026113000 |
| date_run_utc | DateHeure | Heure de lancement du modèle |
| date_collecte | DateHeure | Date de téléchargement par NAMI |

### ECHEANCE_PREVISION (identifiée relativement à RUN_PREVISION)
| Attribut | Type | Description |
|---|---|---|
| echeance_h (id relatif) | Entier | 3 à 48, pas de 3 h |
| prevision_utc | DateHeure | Instant prévu |
| ile_temperature_moy_c | Réel | Moyenne sur l'île (Spark) |
| ile_rafale_max_kmh | Réel | Maximum sur l'île |
| ile_pluie_cumul_max_mm | Réel | Maximum sur l'île |
| ile_pression_min_hpa | Réel | Minimum sur l'île |
| depression_latitude | Réel | Centre dépressionnaire le plus creux du domaine |
| depression_longitude | Réel | |
| depression_pression_hpa | Réel | |

### Association PREVOIR (COMMUNE — ECHEANCE_PREVISION), porteuse de données
| Attribut | Type | Description |
|---|---|---|
| nb_points_grille | Entier | Points AROME dans le rayon de la commune |
| temperature_moy_c | Réel | |
| humidite_moy_pct | Réel | |
| vent_moy_kmh | Réel | |
| vent_direction_deg | Réel | |
| rafale_max_kmh | Réel | |
| pression_min_hpa | Réel | |
| nebulosite_moy_pct | Réel | |
| pluie_cumul_mm | Réel | Cumul depuis le début du run |
| pluie_intervalle_mm | Réel | Pluie sur les 3 dernières heures |

## Communiqués (corpus du futur assistant RAG)

### COMMUNIQUE
| Attribut | Type | Description |
|---|---|---|
| communique_id (id) | Entier | Identifiant |
| url | Texte(500) | Adresse de la page (unique) |
| titre | Texte(300) | |
| date_publication | Date | |
| contenu | Texte long | Texte intégral |
| est_meteo | Booléen | Classé comme lié à la météo / aux risques naturels |
| date_collecte | DateHeure | |

## Utilisateurs (données personnelles — RGPD)

### ORGANISME
| Attribut | Type | Description |
|---|---|---|
| organisme_id (id) | Entier | |
| nom_organisme | Texte(150) | Ex. PIROI |
| type_organisme | Texte(30) | ONG, ETAT, COLLECTIVITE, SECOURS |

### UTILISATEUR
| Attribut | Type | Description |
|---|---|---|
| utilisateur_id (id) | Entier | |
| nom | Texte(100) | Donnée personnelle |
| prenom | Texte(100) | Donnée personnelle |
| email | Texte(255) | Adresse professionnelle, unique |
| mot_de_passe_hash | Texte(255) | Jamais le mot de passe en clair |
| role | Texte(20) | ADMIN, OPERATEUR, LECTEUR |
| actif | Booléen | Faux = compte désactivé |
| date_creation | DateHeure | |
| date_derniere_connexion | DateHeure | Sert à la purge des comptes inactifs |

### JOURNAL_ACCES
| Attribut | Type | Description |
|---|---|---|
| acces_id (id) | Entier | |
| date_acces | DateHeure | |
| methode | Texte(10) | GET, POST… |
| ressource | Texte(255) | Ex. /previsions/97416 |
| code_retour | Entier | Code HTTP |
| adresse_ip | Texte(45) | Donnée personnelle, conservée 6 mois max |

## Associations et cardinalités

| Association | Entité A (card.) | Entité B (card.) | Lecture |
|---|---|---|---|
| SITUER | REFUGE (1,1) | COMMUNE (0,n) | Un refuge est situé dans une seule commune |
| TRAVERSER | ROUTE_RISQUE (1,n) | COMMUNE (0,n) | Une route traverse une ou plusieurs communes |
| SUIVRE | POSITION_CYCLONE (1,1) | CYCLONE (1,n) | Identification relative |
| CONTENIR | ECHEANCE_PREVISION (1,1) | RUN_PREVISION (1,n) | Identification relative |
| PREVOIR | ECHEANCE_PREVISION (1,n) | COMMUNE (0,n) | Porte les mesures par commune |
| MENTIONNER | COMMUNIQUE (0,n) | COMMUNE (0,n) | Communes citées dans le texte |
| APPARTENIR | UTILISATEUR (1,1) | ORGANISME (0,n) | Un agent appartient à un organisme |
| GENERER | JOURNAL_ACCES (0,1) | UTILISATEUR (0,n) | 0,1 : le lien est coupé quand on anonymise un compte supprimé (RGPD) |