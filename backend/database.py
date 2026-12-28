import os

import psycopg


class DatabaseNotConfigured(Exception):
    pass


def connect(*, timeout=5):
    url = os.getenv("DATABASE_URL")
    if url:
        return psycopg.connect(url, connect_timeout=timeout)

    names = {
        "host": "POSTGRES_HOST",
        "port": "POSTGRES_PORT",
        "dbname": "POSTGRES_DB",
        "user": "POSTGRES_USER",
        "password": "POSTGRES_PASSWORD",
    }
    settings = {key: os.getenv(name) for key, name in names.items()}
    if not all(settings.values()):
        raise DatabaseNotConfigured
    return psycopg.connect(**settings, connect_timeout=timeout)
