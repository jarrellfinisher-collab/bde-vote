-- =====================================================================================================
-- BDE-Vote : séparation des privilèges PostgreSQL (moindre privilège)
-- À exécuter APRÈS `python manage.py migrate`, en super-utilisateur, sur la base de l'application :
--   psql -U postgres -d bde_vote -v app_pwd="'MOT_DE_PASSE_APP'" -v rapport_pwd="'MOT_DE_PASSE_RAPPORT'" -f scripts/postgres_roles.sql
-- À rejouer après chaque migration qui crée des tables.
--
-- Rôles :
--   bde_vote    propriétaire (migrations uniquement, pas utilisé en fonctionnement normal)
--   bde_app     rôle de l'application : lecture/écriture, MAIS bulletins immuables (ni UPDATE ni DELETE)
--   bde_rapport rôle de statistiques en lecture seule, SANS accès aux bulletins ni à la liste électorale,
--               ni aux mots de passe, secrets 2FA et sessions
-- =====================================================================================================
\set ON_ERROR_STOP on

DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'bde_app') THEN
    CREATE ROLE bde_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
  END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'bde_rapport') THEN
    CREATE ROLE bde_rapport LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
  END IF;
END $$;
ALTER ROLE bde_app PASSWORD :app_pwd;
ALTER ROLE bde_rapport PASSWORD :rapport_pwd;

-- Personne d'autre que les rôles listés ne se connecte ni ne lit le schéma
REVOKE ALL ON DATABASE bde_vote FROM PUBLIC;
GRANT CONNECT ON DATABASE bde_vote TO bde_vote, bde_app, bde_rapport;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO bde_app, bde_rapport;

-- Application : lecture / écriture ...
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO bde_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO bde_app;
-- ... mais un bulletin déposé ne peut ni être modifié ni supprimé, même par l'application (ou une faille SQL)
REVOKE UPDATE, DELETE, TRUNCATE ON vote_bulletin FROM bde_app;

-- Rapports : lecture seule, colonnes non sensibles uniquement
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM bde_rapport;
GRANT SELECT ON elections_election, campagnes_candidature, campagnes_membre, campagnes_programme TO bde_rapport;
GRANT SELECT (id, matricule, nom, prenom, filiere, role, is_active) ON comptes_utilisateur TO bde_rapport;
-- (vote_bulletin, elections_inscriptionelectorale, django_session, hachages et secrets 2FA : AUCUN accès)
