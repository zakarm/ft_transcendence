# Data written by one major version can't be read by another, so the version is fixed.
ARG POSTGRES_VERSION=17
FROM postgres:${POSTGRES_VERSION}

COPY ./database.sql /docker-entrypoint-initdb.d/
