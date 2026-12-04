#!/bin/sh
set -eu

# Executed automatically by the official PostgreSQL Docker image on first boot.
# Creates a dedicated least-privilege application role for the LINA backend.
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    DO \$\$
    BEGIN
        IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '${LINA_APP_USER}') THEN
            EXECUTE format('CREATE ROLE %I LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT', '${LINA_APP_USER}', '${LINA_APP_PASSWORD}');
        END IF;
    END
    \$\$;

    REVOKE ALL ON DATABASE ${POSTGRES_DB} FROM PUBLIC;
    GRANT CONNECT ON DATABASE ${POSTGRES_DB} TO ${LINA_APP_USER};
    GRANT USAGE, CREATE ON SCHEMA public TO ${LINA_APP_USER};
    ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO ${LINA_APP_USER};
    ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO ${LINA_APP_USER};
EOSQL
