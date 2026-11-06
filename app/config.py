"""Repository-local development settings, overridden by explicit environment."""

import os
from pathlib import Path

from dotenv import dotenv_values

LOCAL_ENV_PATH = Path(__file__).resolve().parents[1] / ".env"


def environment_config(*, load_local=True):
    defaults = {
        "MYSQL_HOST": "127.0.0.1",
        "MYSQL_PORT": "3306",
        "MYSQL_DATABASE": "movie_industry_db",
        "MYSQL_USER": "",
        "MYSQL_PASSWORD": "",
        "MONGODB_URI": "mongodb://127.0.0.1:27017/?directConnection=true",
        "MONGODB_DATABASE": "movie_industry_db",
        "DEMO_MYSQL_WRITER_PASSWORD": "",
        "DEMO_MYSQL_SYNC_PASSWORD": "",
        "DEMO_MONGO_PORT": "27018",
        "DEMO_MONGO_SYNC_PASSWORD": "",
    }
    # Do not mutate os.environ or expand ${...} inside a password. Only this
    # repository's file is read, never a parent-directory .env or .flaskenv.
    local = dotenv_values(LOCAL_ENV_PATH, interpolate=False, encoding="utf-8-sig") if load_local else {}
    # Validate at connection time so a broken DB setting cannot break the homepage.
    for key in defaults:
        if local.get(key) is not None:
            defaults[key] = local[key]
        if key in os.environ:
            defaults[key] = os.environ[key]
    return defaults
