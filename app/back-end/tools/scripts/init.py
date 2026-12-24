# This script is not for django, it is a custom script to check if the database is available and
# then prepare it for the services: migrations, first rows and rights. The services start after it [Kolchi moujtahid, m3ndnach m3a lkousala]

import socket
import time
import os
import subprocess
import logging
import psycopg2
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ft_transcendence.vault import load_secrets

load_secrets()

POSTGRES_HOST = os.getenv("POSTGRES_HOST", "data-base")
POSTGRES_PORT = os.getenv("POSTGRES_PORT", "5432")
POSTGRES_USER = os.getenv("POSTGRES_USER", "postgres")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")
POSTGRES_DB = os.getenv("POSTGRES_DB", "postgres")


def ping_postgres():
    try:
        conn = psycopg2.connect(
            host=POSTGRES_HOST,
            port=POSTGRES_PORT,
            user=POSTGRES_USER,
            password=POSTGRES_PASSWORD,
            dbname=POSTGRES_DB,
        )
        conn.close()
        logging.info("Connection to %s successful", POSTGRES_HOST)
        time.sleep(3)
        return True
    except psycopg2.OperationalError:
        logging.info("Connection to %s failed", POSTGRES_HOST)
        return False


def database_connection():
    while True:
        try:
            POSTGRES_HOST = os.getenv("POSTGRES_HOST", "data-base")
            POSTGRES_PORT = os.getenv("POSTGRES_PORT", "5432")
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(1)
                s.connect((POSTGRES_HOST, int(POSTGRES_PORT)))
                logging.info("%s container is available", POSTGRES_HOST)
                while not ping_postgres():
                    time.sleep(1)
                break
        except (socket.timeout, ConnectionRefusedError):
            print(f"{POSTGRES_HOST} container is not available")
            time.sleep(1)


def prepare_database():
    logging.info("Applying migrations...")
    migrate_cmd = "python manage.py migrate"
    subprocess.run(migrate_cmd.split(), check=True)
    create_superuser()
    create_achievements()
    logging.info("Setting the rights of the services...")
    subprocess.run("python tools/scripts/service_rights.py".split(), check=True)


def create_superuser():
    email = os.getenv("DJANGO_SUPERUSER_EMAIL")
    username = os.getenv("DJANGO_SUPERUSER_USERNAME")
    conn = psycopg2.connect(
        host=POSTGRES_HOST,
        port=POSTGRES_PORT,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD,
        dbname=POSTGRES_DB,
    )
    cursor = conn.cursor()
    query = "SELECT COUNT(*) FROM authentication_users WHERE email = %s"
    cursor.execute(query, (email,))
    user_count = cursor.fetchone()[0]
    if user_count == 0:
        create_superuser_cmd = "python3 manage.py createsuperuser --noinput"
        subprocess.run(create_superuser_cmd.split(), text=True, check=True)
        time.sleep(0.3)
        query = "UPDATE authentication_users SET username = %s, display_name = %s WHERE email = %s"
        cursor.execute(query, (username, username, email))
        conn.commit()
    else:
        logging.info("Superuser already exists in the database")
    cursor.close()
    conn.close()


def create_achievements():
    cmd = "python3 tools/scripts/achievements.py --noinput"
    subprocess.run(cmd.split(), check=True)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    database_connection()
    prepare_database()
