"""Reviewed surrogate Country IDs from the saved registry and live lookup table."""

# IDs are local database keys, not ISO numbers. Keep this explicit crosswalk.
# Unsupported/historical IDs must retain their name rather than borrow a flag.
COUNTRY_FLAGS = {
    238: ("United States of America", "us"),
    111: ("Japan", "jp"),
    77: ("France", "fr"),
    84: ("Germany", "de"),
    236: ("United Kingdom", "gb"),
}


def country_flag(country_id, name):
    entry = COUNTRY_FLAGS.get(country_id) if isinstance(country_id, int) else None
    # Fail closed if another dataset reassigns an ID. Names validate the ID;
    # a matching name alone never selects an asset.
    if entry is None or entry[0] != name:
        return None
    return f"flags/{entry[1]}.svg"
