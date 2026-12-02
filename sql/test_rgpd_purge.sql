-- =====================================================================
-- NAMI - Jeu de test de la purge RGPD (src/database/rgpd_purge.py)
-- Comptes fictifs (domaine exemple.test), un par cas de figure.
-- A charger sur une base de développement uniquement.
-- =====================================================================

INSERT INTO utilisateur (nom, prenom, email, mot_de_passe_hash, role,
                         date_creation, date_derniere_connexion, organisme_id)
SELECT v.nom, 'Test', v.email, 'hash-fictif', 'LECTEUR',
       now() - v.creation, now() - v.connexion,
       (SELECT min(organisme_id) FROM organisme)
FROM (VALUES
    ('Actif',      'actif@exemple.test',      INTERVAL '36 months', INTERVAL '1 month'),   -- conservé
    ('Inactif13',  'inactif13@exemple.test',  INTERVAL '36 months', INTERVAL '13 months'), -- désactivé
    ('Inactif25',  'inactif25@exemple.test',  INTERVAL '36 months', INTERVAL '25 months'), -- supprimé
    ('JamaisVenu', 'jamaisvenu@exemple.test', INTERVAL '30 months', NULL)                  -- supprimé (date de création)
) AS v (nom, email, creation, connexion)
ON CONFLICT (email) DO NOTHING;

INSERT INTO journal_acces (date_acces, methode, ressource, code_retour, adresse_ip, utilisateur_id)
SELECT now() - v.age, 'GET', v.ressource, 200, '192.0.2.1',
       (SELECT utilisateur_id FROM utilisateur WHERE email = v.email)
FROM (VALUES
    (INTERVAL '1 month',  '/previsions/97416', 'actif@exemple.test'),     -- conservé
    (INTERVAL '7 months', '/previsions/97411', 'actif@exemple.test'),     -- supprimé (plus de 6 mois)
    (INTERVAL '5 months', '/communiques',      'inactif25@exemple.test')  -- conservé mais anonymisé
) AS v (age, ressource, email);

-- Vérification (à relancer après la purge) :
-- SELECT nom, actif FROM utilisateur WHERE email LIKE '%@exemple.test' ORDER BY nom;
-- SELECT date_acces::date, ressource, utilisateur_id FROM journal_acces ORDER BY date_acces;
