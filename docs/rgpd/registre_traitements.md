# Registre des traitements de données personnelles — NAMI

Registre tenu au titre de l'article 30 du RGPD. Il recense les traitements de données
personnelles de la base NAMI, leurs durées de conservation et les procédures de tri
qui les appliquent.

Dernière mise à jour : 02/12/2026.

## 1. Inventaire des données de la base

| Domaine | Tables | Données personnelles ? |
|---|---|---|
| Référentiel géographique | commune, refuge, route_risque, traverser | Non |
| Cyclones | cyclone, position_cyclone | Non |
| Prévisions météo | run_prevision, echeance_prevision, prevision_commune | Non |
| Communiqués de la Préfecture | communique, mentionner | Non : documents publics, publiés par l'État. Les noms d'autorités qu'ils peuvent citer sont déjà publics |
| Organismes | organisme | Non : personnes morales |
| Comptes des agents | utilisateur | **Oui** : nom, prénom, adresse e-mail professionnelle |
| Journal des accès à l'API | journal_acces | **Oui** : adresse IP, et lien vers le compte |

Seules les tables utilisateur et journal_acces relèvent donc du RGPD. Elles forment les
deux traitements ci-dessous.

## 2. Traitement n°1 — Gestion des comptes des agents

| Rubrique | Contenu |
|---|---|
| Responsable du traitement | Porteur du projet NAMI (projet de formation) |
| Finalité | Donner accès à l'API NAMI aux agents des organismes partenaires (PIROI, services de l'État, collectivités, secours) et gérer leurs droits (rôles ADMIN, OPERATEUR, LECTEUR) |
| Base légale | Intérêt légitime : l'accès est réservé à des professionnels de la gestion de crise |
| Personnes concernées | Agents des organismes partenaires. Pas de grand public, pas de mineurs |
| Données collectées | Nom, prénom, adresse e-mail professionnelle, empreinte du mot de passe (bcrypt, jamais en clair), rôle, organisme, dates de création et de dernière connexion |
| Données exclues | Aucune donnée sensible (article 9), pas de téléphone, pas d'adresse personnelle |
| Destinataires | Administrateurs NAMI uniquement |
| Transfert hors UE | Aucun |
| Durée de conservation | Compte actif tant qu'il est utilisé. **Désactivé après 12 mois** sans connexion, **supprimé après 24 mois** sans connexion |

## 3. Traitement n°2 — Journal des accès à l'API

| Rubrique | Contenu |
|---|---|
| Responsable du traitement | Porteur du projet NAMI (projet de formation) |
| Finalité | Sécurité de l'API : traçabilité des accès, détection des usages anormaux |
| Base légale | Intérêt légitime (sécurité du système d'information) |
| Personnes concernées | Agents connectés et visiteurs de l'API |
| Données collectées | Date, méthode HTTP, ressource appelée, code de retour, adresse IP, compte à l'origine de l'accès |
| Destinataires | Administrateurs NAMI uniquement |
| Transfert hors UE | Aucun |
| Durée de conservation | **6 mois** (recommandation CNIL pour les journaux de connexion) |

## 4. Mesures de sécurité

- **Minimisation** : seules les données nécessaires sont collectées (voir « Données exclues »).
- **Mots de passe** : seule l'empreinte bcrypt est stockée.
- **Accès à la base** : identifiants dans le fichier .env, jamais versionné. Base non exposée publiquement.
- **Anonymisation** : à la suppression d'un compte, ses journaux restants sont détachés automatiquement (clé étrangère ON DELETE SET NULL).
- **Repérage dans le schéma** : chaque colonne personnelle porte un commentaire « Donnée personnelle (RGPD) » dans sql/init_schema.sql.

## 5. Procédures de tri des données personnelles

Le script src/database/rgpd_purge.py applique les durées de conservation. Ses trois
règles s'exécutent dans une seule transaction : soit tout est appliqué, soit rien.

| Règle | Données | Condition | Action |
|---|---|---|---|
| 1 | journal_acces | Accès de plus de 6 mois | Suppression |
| 2 | utilisateur | Aucune connexion depuis 24 mois | Suppression. Les journaux restants du compte sont anonymisés |
| 3 | utilisateur | Aucune connexion depuis 12 mois | Désactivation (actif = faux) |

La suppression passe avant la désactivation : un compte à supprimer n'est pas compté deux fois.

Un compte qui ne s'est jamais connecté est jugé sur sa date de création.

**Fréquence : une fois par mois**, le 1er du mois, par une tâche planifiée. Exemple de
ligne cron sur le serveur :

```
0 3 1 * * cd /opt/nami && uv run python -m src.database.rgpd_purge >> logs/rgpd_purge.log 2>&1
```

**Contrôle avant application** : l'option --dry-run compte les lignes concernées sans
rien modifier.

```
uv run python -m src.database.rgpd_purge --dry-run
```

Chaque exécution écrit dans son journal le nombre de lignes traitées par règle. Ce
journal sert de preuve que les durées de conservation sont respectées.

## 6. Droits des personnes

Un agent peut exercer ses droits auprès de l'administrateur NAMI :

- **Accès et portabilité** : export de son compte et de ses journaux d'accès.
- **Rectification** : correction du nom, du prénom ou de l'adresse e-mail.
- **Effacement** : suppression immédiate du compte, sans attendre la purge. Les
  journaux restants sont anonymisés de la même façon.
- **Opposition** : désactivation du compte.

Délai de réponse : un mois au plus (article 12 du RGPD).
