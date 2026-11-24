"""Shared, reproducible eligibility policy for the imported catalogue.

Demo records and the original database snapshot are outside this policy.
Only trusted constants and internal aliases are interpolated into SQL.
"""

from datetime import date, datetime, time, timedelta, timezone

MIN_VOTES = 1_000
TOP_RATED_MIN_VOTES = 10_000
RELEASE_CUTOFF = date(2026, 11, 24)

# Materialise the small candidate ID set from an existing covering index before
# fetching wide Movie rows. DISTINCT prevents MySQL merging this back into a
# full table/junction scan; movie_id is already unique. No new index is needed.
CANDIDATE_CTE = f"""WITH catalogue_candidates AS (
    SELECT DISTINCT movie_id
    FROM Movie FORCE INDEX (idx_movie_rating_votes_id)
    WHERE vote_count >= {MIN_VOTES}
)
"""


def eligible_sql(alias="m"):
    return (f"{alias}.vote_count >= {MIN_VOTES} "
            f"AND {alias}.release_date <= '{RELEASE_CUTOFF.isoformat()}'")


def eligible_mongo():
    # Include the whole cutoff day in UTC, matching MySQL's DATE semantics.
    end = datetime.combine(RELEASE_CUTOFF + timedelta(days=1), time(), timezone.utc)
    return {"ratings.vote_count": {"$gte": MIN_VOTES},
            "release_date": {"$type": "date", "$lt": end}}


TEMPLATE_POLICY = {"catalogue_min_votes": MIN_VOTES,
                   "top_rated_min_votes": TOP_RATED_MIN_VOTES,
                   "catalogue_cutoff": RELEASE_CUTOFF}
