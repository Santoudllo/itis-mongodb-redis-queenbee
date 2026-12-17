-- Etape 1 du nouveau TP : structure PostgreSQL, sans donnees de demonstration.
-- Ce script est rejouable ; il ne remplace pas un outil de migration.
BEGIN;

CREATE TABLE IF NOT EXISTS utilisateurs (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nom TEXT NOT NULL CHECK (btrim(nom) <> ''),
    email TEXT NOT NULL UNIQUE CHECK (btrim(email) <> ''),
    cree_le TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sites (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code TEXT NOT NULL UNIQUE CHECK (btrim(code) <> ''),
    nom TEXT NOT NULL CHECK (btrim(nom) <> ''),
    pays TEXT NOT NULL CHECK (btrim(pays) <> ''),
    latitude DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    utilisateur_id BIGINT NOT NULL REFERENCES utilisateurs(id) ON DELETE RESTRICT,
    cree_le TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ruches (
    -- Meme valeur que ruche_id dans MongoDB et dans les alertes Redis.
    code TEXT PRIMARY KEY CHECK (btrim(code) <> ''),
    site_id BIGINT NOT NULL REFERENCES sites(id) ON DELETE RESTRICT,
    espece TEXT NOT NULL DEFAULT 'Apis mellifera' CHECK (btrim(espece) <> ''),
    actif BOOLEAN NOT NULL DEFAULT TRUE,
    tags TEXT[] NOT NULL DEFAULT '{}',
    latitude DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    cree_le TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- PostgreSQL ne cree pas automatiquement d'index sur les cles etrangeres.
CREATE INDEX IF NOT EXISTS idx_sites_utilisateur_id ON sites(utilisateur_id);
CREATE INDEX IF NOT EXISTS idx_ruches_site_id ON ruches(site_id);

-- Conservation du contrat normalise et de sa provenance, y compris sur un volume existant.
ALTER TABLE utilisateurs ADD COLUMN IF NOT EXISTS document JSONB;
ALTER TABLE sites ADD COLUMN IF NOT EXISTS document JSONB;
ALTER TABLE ruches ADD COLUMN IF NOT EXISTS document JSONB;
CREATE UNIQUE INDEX IF NOT EXISTS idx_utilisateurs_email_normalise ON utilisateurs (lower(email));

COMMIT;
