"""Single-document, read-only MongoDB movie profiles."""

import re

from bson import Int64
from pymongo import timeout

from .db import get_mongodb
from .catalogue import eligible_mongo


class InvalidMovieId(ValueError):
    """Invalid public identifier, detected before opening a connection."""


def get_movie_profile(movie_id):
    # Canonical positive ASCII integer, bounded before conversion (also protects
    # against arbitrarily long numeric strings). MongoDB IDs are signed Int64.
    if not re.fullmatch(r"[1-9][0-9]{0,18}", movie_id):
        raise InvalidMovieId
    identity = int(movie_id)
    if identity > 2**63 - 1:
        raise InvalidMovieId
    with timeout(3):
        return get_mongodb().movies.find_one(
            {"_id": Int64(identity), **eligible_mongo()}, max_time_ms=2000)
