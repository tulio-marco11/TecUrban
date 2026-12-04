-- ============================================================================
-- LINA PostgreSQL Bootstrap Script (Manual / Local Setup)
-- ============================================================================
-- Run this connected as the PostgreSQL administrator (`postgres`), NEVER from
-- the application itself.
-- Replace 'CHANGE_ME_STRONG_PASSWORD' before executing.

-- 1. Create dedicated least-privilege role (no superuser, no createdb, no createrole)
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'lina_app') THEN
        CREATE ROLE lina_app LOGIN PASSWORD 'CHANGE_ME_STRONG_PASSWORD'
            NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
    END IF;
END
$$;

-- 2. Create database owned by lina_app (run outside transaction block if needed)
-- CREATE DATABASE lina_db OWNER lina_app ENCODING 'UTF8';

-- 3. After connecting to `lina_db`, grant strict least-privilege permissions:
REVOKE ALL ON DATABASE lina_db FROM PUBLIC;
GRANT CONNECT ON DATABASE lina_db TO lina_app;
GRANT USAGE, CREATE ON SCHEMA public TO lina_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO lina_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO lina_app;
