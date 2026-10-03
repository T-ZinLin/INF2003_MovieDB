# TMDB dataset inspection report

Movie Industry Intelligence Platform · INF2003 Database Systems · inspected 23 September 2026

## Dataset and inspection scope

**TMDB_movie_dataset_v11.csv** contains **1,500,883 data records × 24 columns**, excluding its header. File size: **662,247,208 bytes** (662.247 MB; 631.568 MiB).

This is inspection only. No source values were edited, no rows were deleted, no database objects were created, and no ETL pipeline was started. Observations below describe this local file; recommendations are proposals for later approval.

### Principal findings

- **Movie identity needs review:** 1,017 distinct IDs repeat, involving 2,381 records and 1,364 extra occurrences. Of those IDs, 977 have conflicting field values; 40 have identical records only. There are also 384 additional exact duplicate rows. `id` is non-null but cannot yet be enforced as a primary key.
- **Financial coverage is sparse:** budget is zero in 94.12% of rows and revenue in 98.30%; only 18,416 records have both positive. There is one negative revenue (-12) and one negative runtime (-28). Zeros must not automatically be treated as known amounts.
- **Dates and titles need validation:** 355,784 release dates are missing. All nonempty dates parse, but the range is 1800-01-01 through 2099-12-31. There are 20 empty titles plus five whitespace-only titles, and a targeted heuristic finds 143 potentially spam-like service titles.
- **Normalization is feasible but lossy labels are a blocker to reliable entity identity:** all 19 planned Movie attributes are present (id maps to movie_id), plus the five expected multi-valued columns. Company/keyword delimiter ambiguity, repeated labels, casing and whitespace require a reviewed parsing policy.
- **Main ERD recommendations:** resolve conflicting IDs before enforcing the Movie key; accommodate revenue beyond 32-bit integer range and titles beyond 255 characters; distinguish original-language codes from spoken-language labels; use project lookup keys only with a documented identity policy and reviewed junction uniqueness.

### Methods and definitions

- Read the entire source with Python’s strict CSV parser and strict UTF-8 decoding (accepting an optional BOM); preserve quoted commas and embedded line breaks. Profile 25,000 records per pandas batch. Retain exact distinct-value sets and compact numeric arrays for exact unique counts and medians; the full table is never loaded into one DataFrame. Memory grows with distinct values rather than being strictly constant.
- “Null” means a zero-length decoded CSV field. Whitespace-only values and literal strings such as `NA`, `null`, and `None` are reported separately and are not silently converted to null. Non-null distinct counts use exact raw strings, exclude empty fields, and preserve case and whitespace. CSV itself has no native SQL NULL datatype.
- Detected types reflect all nonempty values. Integer/decimal checks examine raw numeric syntax; dates require valid calendar dates in `YYYY-MM-DD` format. Lengths are exact maximum Unicode character counts from the full scan, not byte counts or sample estimates. Numeric statistics include zeros and exclude empty or invalid/nonfinite values. Zero percentages use all data records as denominator.
- Duplicate IDs mean repeated nonempty raw IDs; integer formatting is checked separately. Duplicate rows compare all decoded field values; 128-bit hashes identify candidates and any candidates are verified by exact field equality. Counts distinguish duplicated keys/groups from additional rows beyond the first occurrence.
- For provisional multi-value inspection only, split on the observed comma-plus-space sequence `, `, then trim token edges in memory. Token cardinalities are estimates of entities because embedded delimiters are not escaped. No parsed lookup/junction data is saved.
- Deterministic sample: reservoir sampling using Python `random.Random(20260923)`, up to 1,000 records, sorted back into source record order. The same source order and algorithm reproduce the sample. Every field stays a string with its exact decoded value; CSV quoting and line terminators may differ. The saved sample was re-read and every field matched the selected raw records.
- SHA-256 before and after inspection matched: `e3e1f3239facab5e00a28d680b97efbcc696aa7a58a40ba7640b0848baaf20f8`.

## Full column profile (original order)

| # | Column | Detected type | Non-null | Null | Null % | Unique non-null | Max characters |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | id | integer | 1,500,883 | 0 | 0.0000% | 1,499,519 | 7 |
| 2 | title | text | 1,500,863 | 20 | 0.0013% | 1,271,195 | 324 |
| 3 | vote_average | decimal | 1,500,883 | 0 | 0.0000% | 5,025 | 5 |
| 4 | vote_count | integer | 1,500,883 | 0 | 0.0000% | 3,598 | 5 |
| 5 | status | text | 1,500,883 | 0 | 0.0000% | 6 | 15 |
| 6 | release_date | date (YYYY-MM-DD) | 1,145,099 | 355,784 | 23.7050% | 43,910 | 10 |
| 7 | revenue | integer | 1,500,883 | 0 | 0.0000% | 14,741 | 10 |
| 8 | runtime | integer | 1,500,883 | 0 | 0.0000% | 838 | 5 |
| 9 | adult | boolean | 1,500,883 | 0 | 0.0000% | 2 | 5 |
| 10 | backdrop_path | text | 366,379 | 1,134,504 | 75.5891% | 361,558 | 32 |
| 11 | budget | integer | 1,500,883 | 0 | 0.0000% | 6,845 | 9 |
| 12 | homepage | text | 153,545 | 1,347,338 | 89.7697% | 143,267 | 1,088 |
| 13 | imdb_id | text | 688,059 | 812,824 | 54.1564% | 681,984 | 10 |
| 14 | original_language | text | 1,500,883 | 0 | 0.0000% | 179 | 2 |
| 15 | original_title | text | 1,500,863 | 20 | 0.0013% | 1,310,471 | 255 |
| 16 | overview | text | 1,151,567 | 349,316 | 23.2740% | 1,109,476 | 1,000 |
| 17 | popularity | decimal | 1,500,883 | 0 | 0.0000% | 20,227 | 18 |
| 18 | poster_path | text | 953,595 | 547,288 | 36.4644% | 946,521 | 32 |
| 19 | tagline | text | 210,184 | 1,290,699 | 85.9960% | 200,416 | 256 |
| 20 | genres | text | 826,903 | 673,980 | 44.9056% | 15,562 | 173 |
| 21 | production_companies | text | 629,474 | 871,409 | 58.0598% | 244,870 | 708 |
| 22 | production_countries | text | 758,703 | 742,180 | 49.4496% | 11,302 | 3,023 |
| 23 | spoken_languages | text | 788,178 | 712,705 | 47.4857% | 7,740 | 177 |
| 24 | keywords | text | 364,038 | 1,136,845 | 75.7451% | 211,941 | 6,738 |

### Representative raw values for every column

The first five distinct nonempty values in source order are shown; columns with fewer distinct values show all available values. These illustrate structure, not the population distribution. JSON quotes/escapes delimit the raw strings and make line breaks visible.

**id**

- "27205"
- "157336"
- "155"
- "19995"
- "24428"

**title**

- "Inception"
- "Interstellar"
- "The Dark Knight"
- "Avatar"
- "The Avengers"

**vote_average**

- "8.364"
- "8.417"
- "8.512"
- "7.573"
- "7.71"

**vote_count**

- "34495"
- "32571"
- "30619"
- "29815"
- "29166"

**status**

- "Released"
- "Planned"
- "Post Production"
- "In Production"
- "Rumored"

**release_date**

- "2010-07-15"
- "2014-11-05"
- "2008-07-16"
- "2009-12-15"
- "2012-04-25"

**revenue**

- "825532764"
- "701729206"
- "1004558444"
- "2923706026"
- "1518815515"

**runtime**

- "148"
- "169"
- "152"
- "162"
- "143"

**adult**

- "False"
- "True"

**backdrop_path**

- "/8ZTVqvKDQ8emSGUEMjsS4yHAwrp.jpg"
- "/pbrkL804c8yAv3zBZR4QPEafpAR.jpg"
- "/nMKdUUepR0i5zn0y1T4CsSB5chy.jpg"
- "/vL5LR6WdxWPjLPFRLe133jXWsh5.jpg"
- "/9BBTo63ANSmhC4e6r62OJFuK2GL.jpg"

**budget**

- "160000000"
- "165000000"
- "185000000"
- "237000000"
- "220000000"

**homepage**

- "https://www.warnerbros.com/movies/inception"
- "http://www.interstellarmovie.net/"
- "https://www.warnerbros.com/movies/dark-knight/"
- "https://www.avatar.com/movies/avatar"
- "https://www.marvel.com/movies/the-avengers"

**imdb_id**

- "tt1375666"
- "tt0816692"
- "tt0468569"
- "tt0499549"
- "tt0848228"

**original_language**

- "en"
- "ko"
- "fr"
- "ja"
- "it"

**original_title**

- "Inception"
- "Interstellar"
- "The Dark Knight"
- "Avatar"
- "The Avengers"

**overview**

- "Cobb, a skilled thief who commits corporate espionage by infiltrating the subconscious of his targets is offered a chance to regain his old life as payment for a task considered to be impossible: \"inception\", the implantation of another person's idea into a target's subconscious."
- "The adventures of a group of explorers who make use of a newly discovered wormhole to surpass the limitations on human space travel and conquer the vast distances involved in an interstellar voyage."
- "Batman raises the stakes in his war on crime. With the help of Lt. Jim Gordon and District Attorney Harvey Dent, Batman sets out to dismantle the remaining criminal organizations that plague the streets. The partnership proves to be effective, but they soon find themselves prey to a reign of chaos unleashed by a rising criminal mastermind known to the terrified citizens of Gotham as the Joker."
- "In the 22nd century, a paraplegic Marine is dispatched to the moon Pandora on a unique mission, but becomes torn between following orders and protecting an alien civilization."
- "When an unexpected enemy emerges and threatens global safety and security, Nick Fury, director of the international peacekeeping agency known as S.H.I.E.L.D., finds himself in need of a team to pull the world back from the brink of disaster. Spanning the globe, a daring recruitment effort begins!"

**popularity**

- "83.952"
- "140.241"
- "130.643"
- "79.932"
- "98.082"

**poster_path**

- "/oYuLEt3zVCKq57qu2F8dT7NIa6f.jpg"
- "/gEU2QniE6E77NI6lCU6MxlNBvIx.jpg"
- "/qJ2tW6WMUDux911r6m7haRef0WH.jpg"
- "/kyeqWdyUXW608qlYkRqosgbbJyK.jpg"
- "/RYMX2wcKCBAr24UyPD7xwmjaTn.jpg"

**tagline**

- "Your mind is the scene of the crime."
- "Mankind was born on Earth. It was never meant to die here."
- "Welcome to a world without rules."
- "Enter the world of Pandora."
- "Some assembly required."

**genres**

- "Action, Science Fiction, Adventure"
- "Adventure, Drama, Science Fiction"
- "Drama, Action, Crime, Thriller"
- "Action, Adventure, Fantasy, Science Fiction"
- "Science Fiction, Action, Adventure"

**production_companies**

- "Legendary Pictures, Syncopy, Warner Bros. Pictures"
- "Legendary Pictures, Syncopy, Lynda Obst Productions"
- "DC Comics, Legendary Pictures, Syncopy, Isobel Griffiths, Warner Bros. Pictures"
- "Dune Entertainment, Lightstorm Entertainment, 20th Century Fox, Ingenious Media"
- "Marvel Studios"

**production_countries**

- "United Kingdom, United States of America"
- "United States of America, United Kingdom"
- "United States of America"
- "Canada, United States of America"
- "New Zealand, United States of America"

**spoken_languages**

- "English, French, Japanese, Swahili"
- "English"
- "English, Mandarin"
- "English, Spanish"
- "English, Hindi, Russian"

**keywords**

- "rescue, mission, dream, airplane, paris, france, virtual reality, kidnapping, philosophy, spy, allegory, manipulation, car crash, heist, memory, architecture, los angeles, california, dream world, subconscious"
- "rescue, future, spacecraft, race against time, artificial intelligence (a.i.), nasa, time warp, dystopia, expedition, space travel, wormhole, famine, black hole, quantum mechanics, family relationships, space, robot, astronaut, scientist, single father, farmer, space station, curious, space adventure, time paradox, thoughtful, time-manipulation, father daughter relationship, 2060s, cornfield, time manipulation, complicated"
- "joker, sadism, chaos, secret identity, crime fighter, superhero, anti hero, scarecrow, based on comic, vigilante, organized crime, tragic hero, anti villain, criminal mastermind, district attorney, super power, super villain, neo-noir"
- "future, society, culture clash, space travel, space war, space colony, tribe, romance, alien, futuristic, space, alien planet, marine, soldier, battle, love affair, nature, anti war, power relations, joyful"
- "new york city, superhero, shield, based on comic, alien invasion, superhero team, aftercreditsstinger, duringcreditsstinger, marvel cinematic universe (mcu)"

## Movie ID and duplicate records

| Check | Observation |
| --- | --- |
| `id` exists | True |
| Empty IDs | 0 |
| Distinct nonempty IDs | 1,499,519 |
| Distinct duplicated IDs | 1,017 |
| Rows carrying duplicated IDs | 2,381 |
| Additional duplicate-ID rows | 1,364 |
| ID minimum / maximum | 2 / 1,777,361 |
| Invalid numeric / fractional / negative / zero IDs | 0 / 0 / 0 / 0 |
| Distinct duplicate full-row groups | 362 |
| Additional duplicate full rows | 384 |

**Recommendation:** `id` is not currently a safe primary key without a reviewed resolution policy for the issues above.

Duplicate ID examples (occurrence count, ID):
- [4, "1525030"]
- [4, "1268961"]
- [4, "1267870"]
- [4, "1267427"]
- [4, "1266993"]
- [4, "1266487"]
- [4, "1265968"]
- [4, "1265581"]
- [4, "1265043"]
- [4, "1264514"]

Duplicate row examples:
- {"id": "1192952", "count": 2}
- {"id": "1214170", "count": 2}
- {"id": "1226029", "count": 2}
- {"id": "1236071", "count": 2}
- {"id": "1199990", "count": 2}
- {"id": "1220680", "count": 2}
- {"id": "1260267", "count": 2}
- {"id": "1260267", "count": 2}
- {"id": "1416805", "count": 2}
- {"id": "1417433", "count": 2}

Of the duplicated IDs, **977 have conflicting records** and **40 have identical records only**. IDs with noncanonical integer formatting (such as leading zeros): **0**. Thus converting IDs to integers introduces no additional identity collisions in this snapshot.

Fields that differ within a duplicate-ID group (number of ID groups):

| Field | Conflicting ID groups |
| --- | --- |
| vote_average | 42 |
| vote_count | 41 |
| popularity | 869 |
| release_date | 634 |
| runtime | 248 |
| backdrop_path | 221 |
| budget | 21 |
| original_language | 256 |
| poster_path | 573 |
| tagline | 96 |
| genres | 560 |
| production_countries | 416 |
| production_companies | 402 |
| keywords | 159 |
| spoken_languages | 405 |
| homepage | 46 |
| overview | 314 |
| adult | 11 |
| title | 146 |
| original_title | 75 |
| revenue | 5 |
| status | 120 |
| imdb_id | 10 |

Concrete conflict examples:
- {"id": "1560161", "occurrences": 2, "differing_fields": ["vote_average", "vote_count", "popularity"], "values": {"vote_average": ["0.0", "4.25"], "vote_count": ["0", "4"], "popularity": ["0.0", "0.3929"]}}
- {"id": "1398836", "occurrences": 2, "differing_fields": ["vote_average", "vote_count", "release_date", "runtime", "backdrop_path", "budget", "original_language", "popularity", "poster_path", "tagline", "genres", "production_countries"], "values": {"vote_average": ["0.0", "10.0"], "vote_count": ["0", "3"], "release_date": ["", "2024-12-03"], "runtime": ["1", "2"], "backdrop_path": ["", "/32eOtdUgmvMsHrPhzrL0KXhZbkY.jpg"], "budget": ["0", "36"], "original_language": ["en", "xx"], "popularity": ["0.0", "1.4"], "poster_path": ["", "/aybY1LOwQbGvvRgwfhbcva0xgG.jpg"], "tagline": ["", "Coffee"], "genres": ["", "Mystery"], "production_countries": ["", "Italy"]}}
- {"id": "1426233", "occurrences": 2, "differing_fields": ["vote_average", "vote_count", "release_date", "backdrop_path", "popularity", "poster_path", "genres", "production_companies", "production_countries", "keywords"], "values": {"vote_average": ["0.0", "8.0"], "vote_count": ["0", "2"], "release_date": ["", "2024-11-28"], "backdrop_path": ["", "/zCosYWStdhCIJw5IFaE7HQ4Vjt.jpg"], "popularity": ["0.0", "1.4"], "poster_path": ["", "/yxy5MM57VtusTCrinBfHuMQHcnO.jpg"], "genres": ["", "Crime"], "production_companies": ["", "Nine-Tailed Productions, STUDIO:219"], "production_countries": ["", "United Kingdom"], "keywords": ["", "british noir"]}}

**Recommendation:** Review a source-of-truth policy before imposing the primary key. Removing identical rows alone does not resolve conflicting IDs. The CSV has no per-record update timestamp that establishes which conflicting value is newer; source order must not be assumed to be chronology.

## Numeric fields

| Column | Minimum | Maximum | Median | Mean | Zero count | Zero % | Negative | Invalid nonempty |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| budget | 0 | 999,999,999 | 0 | 229,754.241335 | 1,412,561 | 94.1153% | 0 | 0 |
| revenue | -12 | 4,999,999,999 | 0 | 606,590.356667 | 1,475,421 | 98.3035% | 1 | 0 |
| runtime | -28 | 14,400 | 15 | 43.096632 | 475,550 | 31.6847% | 1 | 0 |
| popularity | 0 | 2,994.357 | 0.6 | 0.957296 | 276,423 | 18.4174% | 0 | 0 |
| vote_average | 0 | 10 | 0 | 1.483152 | 1,140,214 | 75.9695% | 0 | 0 |
| vote_count | 0 | 34,495 | 0 | 14.298249 | 1,139,937 | 75.9511% | 0 | 0 |

### Outlier review

The following thresholds are inspection heuristics, not proof of invalidity. A valid parseable number may still be a bad real-world value. No value has been corrected. Currency units are not supplied as a CSV column and must not be invented. Runtime is treated provisionally as minutes for this review; confirm source semantics before analysis.

| Column | Review threshold | Rows above threshold | Positive-only median | Fractional values |
| --- | --- | --- | --- | --- |
| budget | > 1,000,000,000 | 0 | 2,500 | 0 |
| revenue | > 5,000,000,000 | 0 | 590,000 | 0 |
| runtime | > 600 | 831 | 60 | 0 |
| popularity | > 1,000 | 11 | 0.6 | 1,223,937 |
| vote_average | > 10 | 0 | 6 | 179,422 |
| vote_count | > 100,000 | 0 | 2 | 0 |

- `budget` maximum record: {"id": "1381066", "title": "In Whose Name?", "value": "999999999"}; minimum record: {"id": "372058", "title": "Your Name.", "value": "0"}.
- `revenue` maximum record: {"id": "1407985", "title": "babben: the movie", "value": "4999999999"}; minimum record: {"id": "339294", "title": "Some Bears", "value": "-12"}.
- `runtime` maximum record: {"id": "251800", "title": "Modern Times Forever", "value": "14400"}; minimum record: {"id": "1238160", "title": "An Eye For An Eye", "value": "-28"}.
- `popularity` maximum record: {"id": "565770", "title": "Blue Beetle", "value": "2994.357"}; minimum record: {"id": "1601982", "title": "Firenze, canzone triste (Volume I)", "value": "0.0"}.
- `vote_average` maximum record: {"id": "495686", "title": "What's New Scooby-Doo? Vol. 4: Merry Scary Holiday", "value": "10.0"}; minimum record: {"id": "479352", "title": "Winter Hunt", "value": "0.0"}.
- `vote_count` maximum record: {"id": "27205", "title": "Inception", "value": "34495"}; minimum record: {"id": "1345358", "title": "Red Planet Blue", "value": "0"}.

Additional cross-field checks: **593** rows have zero votes but a positive rating; **870** have positive votes but a zero rating. **18,416** rows (1.2270%) have both positive budget and positive revenue.

**Recommendations:** Preserve financial zeros in the raw source and decide explicitly whether they mean unknown for future financial analysis. Do not interpret the all-row medians as typical known production costs or earnings. Investigate extreme budgets, revenues and runtimes individually; do not delete them solely because they exceed a heuristic. Treat negative values, fractional counts and ratings outside 0–10 as validation failures if such values occur. Popularity is a score, not a percentage, and values above 100 are not automatically invalid.

**Specific suspicious observations:** revenue `-12` for ID `339294` and runtime `-28` for ID `1238160` violate their expected nonnegative meanings. Budget `999999999` for ID `1381066` and revenue `4999999999` for ID `1407985` have conspicuous repeated-nine values and deserve manual validation, even though they sit just below the broad review thresholds. Runtime `14400` for ID `251800` is an extreme, not proof of an error. Revenue exceeds both signed and unsigned 32-bit integer capacity; use a wider integer type. No negative budget, popularity, vote average or vote count was observed, and every vote average is in 0–10.

## Release dates

| Check | Observation |
| --- | --- |
| missing | 355,784 |
| valid | 1,145,099 |
| invalid | 0 |
| earliest | 1800-01-01 |
| latest | 2099-12-31 |
| future | 1,896 |
| before_1888 | 96 |

“Future” means after 2026-09-23. “Before 1888” is a historical review flag, not an automatic invalid-date rule. Strict calendar validation accepts years outside pandas’ usual nanosecond timestamp range.

Malformed/unparseable date examples:
- None found.

Earliest-date records:
- {"record": 595104, "id": "1294302", "title": "בראול סטארס בחיים האמיתיים-אלון קאט", "release_date": "1800-01-01", "status": "Released"}
- {"record": 771750, "id": "1492510", "title": "Juliet and Romeo - 1231 ☆*: .｡. o(≧▽≦)o .｡.:*☆ UwU", "release_date": "1800-01-01", "status": "Released"}

Latest-date records:
- {"record": 739428, "id": "1711051", "title": "100 Years", "release_date": "2099-12-31", "status": "Planned"}
- {"record": 800756, "id": "1501817", "title": "Jar Media The Movie - Part 3 - Alive Reckoning", "release_date": "2099-12-31", "status": "In Production"}

**Recommendation:** Use a nullable SQL `DATE` after validating source dates. Retain missing dates as unknown. Future dates may describe planned releases; compare them with `status` before judging validity. Unusually early or distant future dates require source review.

## Multi-valued fields

**Observed representation:** the outer file is a quoted CSV. Inside each of these five fields, labels are flattened into plain text commonly joined by `, `. They are not arrays of `{id, name}` objects and supply no entity IDs or per-item escaping. Outer CSV quotes protect the field boundary but cannot recover inner item boundaries. The scan below tests alternate punctuation, delimiter anomalies, whitespace and repeated tokens across the full file.

| Raw column | Empty | Empty % | Estimated unique labels | Max token characters | Rows with multiple tokens |
| --- | --- | --- | --- | --- | --- |
| genres | 673,980 | 44.9056% | 19 | 15 | 304,508 |
| production_companies | 871,409 | 58.0598% | 196,464 | 217 | 153,319 |
| production_countries | 742,180 | 49.4496% | 250 | 44 | 52,539 |
| spoken_languages | 712,705 | 47.4857% | 186 | 23 | 64,444 |
| keywords | 1,136,845 | 75.7451% | 74,815 | 244 | 235,874 |

### genres

Ten unmodified raw field examples (record numbers exclude the header):

- {"record": 1, "id": "27205", "value": "Action, Science Fiction, Adventure"}
- {"record": 2, "id": "157336", "value": "Adventure, Drama, Science Fiction"}
- {"record": 3, "id": "155", "value": "Drama, Action, Crime, Thriller"}
- {"record": 4, "id": "19995", "value": "Action, Adventure, Fantasy, Science Fiction"}
- {"record": 5, "id": "24428", "value": "Science Fiction, Action, Adventure"}
- {"record": 6, "id": "293660", "value": "Action, Adventure, Comedy"}
- {"record": 7, "id": "299536", "value": "Adventure, Action, Science Fiction"}
- {"record": 8, "id": "550", "value": "Drama"}
- {"record": 9, "id": "118340", "value": "Action, Science Fiction, Adventure"}
- {"record": 10, "id": "680", "value": "Thriller, Crime"}

Provisional split results: **19 distinct trimmed labels**, 19 distinct untrimmed tokens, 1,258,972 token occurrences. Empty fields: 673,980; additional whitespace-only fields: 0.

| Check | Affected records |
| --- | --- |
| comma_without_following_space | 0 |
| token_edge_whitespace | 0 |
| empty_token | 0 |
| duplicate_tokens | 159 |
| casefold_duplicate_tokens | 159 |
| semicolon | 0 |
| pipe | 0 |
| brackets_or_braces | 0 |
| quote | 0 |
| linebreak | 0 |

Unicode casefold-equivalent variants across distinct trimmed labels: **0 groups**. Casefolding includes case differences and equivalences such as German ß/ss; these are not all strictly casing errors. Examples:
- None found.

Evidence — duplicate_tokens:
- {"id": "144430", "value": "Animation, Animation"}
- {"id": "83972", "value": "Drama, Thriller, Crime, Drama"}
- {"id": "587469", "value": "Comedy, Family, Drama, Romance, Family, Comedy, Drama"}

Most frequent provisional labels (label, occurrence count):
- ["Drama", 271305]
- ["Documentary", 206496]
- ["Comedy", 164738]
- ["Animation", 69667]
- ["Horror", 67900]
- ["Romance", 62031]
- ["Music", 58887]
- ["Thriller", 57523]
- ["Action", 52125]
- ["Crime", 38944]

**Parsing recommendation:** The short, finite observed vocabulary can support a reviewed delimiter rule. Validate every token against the observed genre vocabulary before creating junction rows.

### production_companies

Ten unmodified raw field examples (record numbers exclude the header):

- {"record": 1, "id": "27205", "value": "Legendary Pictures, Syncopy, Warner Bros. Pictures"}
- {"record": 2, "id": "157336", "value": "Legendary Pictures, Syncopy, Lynda Obst Productions"}
- {"record": 3, "id": "155", "value": "DC Comics, Legendary Pictures, Syncopy, Isobel Griffiths, Warner Bros. Pictures"}
- {"record": 4, "id": "19995", "value": "Dune Entertainment, Lightstorm Entertainment, 20th Century Fox, Ingenious Media"}
- {"record": 5, "id": "24428", "value": "Marvel Studios"}
- {"record": 6, "id": "293660", "value": "20th Century Fox, The Donners' Company, Genre Films"}
- {"record": 7, "id": "299536", "value": "Marvel Studios"}
- {"record": 8, "id": "550", "value": "Regency Enterprises, Fox 2000 Pictures, Taurus Film, Atman Entertainment, Knickerbocker Films, The Linson Company, 20th Century Fox"}
- {"record": 9, "id": "118340", "value": "Marvel Studios"}
- {"record": 10, "id": "680", "value": "Miramax, A Band Apart, Jersey Films"}

Provisional split results: **196,464 distinct trimmed labels**, 196,471 distinct untrimmed tokens, 891,120 token occurrences. Empty fields: 871,409; additional whitespace-only fields: 0.

| Check | Affected records |
| --- | --- |
| comma_without_following_space | 427 |
| token_edge_whitespace | 30 |
| empty_token | 0 |
| duplicate_tokens | 384 |
| casefold_duplicate_tokens | 401 |
| semicolon | 7 |
| pipe | 3,048 |
| brackets_or_braces | 260 |
| quote | 1,308 |
| linebreak | 0 |

Unicode casefold-equivalent variants across distinct trimmed labels: **964 groups**. Casefolding includes case differences and equivalences such as German ß/ss; these are not all strictly casing errors. Examples:
- ["11:11 STUDIOS", "11:11 Studios"]
- ["13 Productions", "13 productions"]
- ["1895 FILMS", "1895 Films"]
- ["18Hz Productions", "18hz Productions"]
- ["1905 Films", "1905 films"]
- ["24FPS", "24fps"]
- ["27 FILMS", "27 films"]
- ["2D Studio", "2d Studio"]
- ["2Entertain", "2entertain"]
- ["3 Emme Cinematografica", "3 emme cinematografica"]

Evidence — comma_without_following_space:
- {"id": "524087", "value": "Dear Studio Production, Warner Bros. Pictures, MediaLink Entertainment, Comic Communication Co. ,Ltd"}
- {"id": "531368", "value": "Wanda Film and Television Media Co.,Ltd., Wanda Pictures (Hong Kong) Co., Limited, Media Asia Film Production Limited"}
- {"id": "350845", "value": "Alpha TV, OTE TV, Plus Productions,"}

Evidence — token_edge_whitespace:
- {"id": "53245", "value": "Snow Demon Productions, Reel One Entertainment,  Braeburn Entertainment, American World Pictures (AWP), Daniel Grodnik Productions"}
- {"id": "453807", "value": "Chasing Butterflies Pictures, Splash House Pictures,  Check Entertainment, JLE Cinema Group, Revolution Film Group, Samera Entertainment"}
- {"id": "27906", "value": "Call of the Wild Productions, Braeburn Entertainment,  Check Entertainment, 21st Century 3D"}

Evidence — duplicate_tokens:
- {"id": "341174", "value": "Universal Pictures, Perfect World Pictures, Michael De Luca Productions, dentsu, Fuji Television Network, Perfect World Pictures"}
- {"id": "540901", "value": "Annapurna Pictures, Annapurna Pictures, Gloria Sanchez Productions, STX Films, Nuyorican Productions"}
- {"id": "398173", "value": "Zentropa Entertainments, Copenhagen Film Fund, Copenhagen Film Fund, Slot Machine, Film i Väst, Zentropa International Sweden, Zentropa International France, Zentropa International Köln"}

Evidence — semicolon:
- {"id": "1467379", "value": "MEC - Ministério da Educação e Cultura; Programa Nacional de Teleducação -, Prontel; INC - Instituto Nacional de Cinema"}
- {"id": "578953", "value": "Celanese; Hartley Productions"}
- {"id": "722945", "value": "The Public Theater (Oskar Eustis, Artistic Director; Patrick Willingham, Executive Director), The Public Theatre"}

Evidence — pipe:
- {"id": "128216", "value": "ONF | NFB"}
- {"id": "49565", "value": "Société Radio-Canada, CBC, ONF | NFB"}
- {"id": "11139", "value": "Alliance Films, Canal+, CNC, Flach Film, La Ministre de la Culture et de la Communication, La Societe de Radio-Television Quebec, Les Productions du Verseau, ONF | NFB, PROCIREP, Super Écran, Téléfilm Canada"}

Evidence — brackets_or_braces:
- {"id": "24546", "value": "Aries [jp], Destination Films, Franchise Pictures, Kundali Entertainment, Steamroller Productions"}
- {"id": "270403", "value": "Playtime, Israel Film Fund, DBG / deux beaux garçons, Elzévir & Cie, Mini Traité Franco Allemand [fr], Canal+, ARTE France Cinéma, Riva Film"}
- {"id": "20360", "value": "Blockbuster Movie Entertainers, Studio 18, Ultra Media & Entertainment [IN]"}

Most frequent provisional labels (label, occurrence count):
- ["BBC", 3606]
- ["Warner Bros. Pictures", 3363]
- ["Evil Angel", 3293]
- ["ARTE", 3037]
- ["Columbia Pictures", 3000]
- ["ONF | NFB", 2937]
- ["Metro-Goldwyn-Mayer", 2903]
- ["Universal Pictures", 2832]
- ["Paramount", 2658]
- ["ZDF", 2478]

Embedded corporate-suffix comma evidence: 2,151 records match `, Inc.`, `, Ltd.`, `, LLC` or `, Co.,`. This is a diagnostic count, not a count of all ambiguous records. Examples:
- {"record": 1495, "id": "37247", "title": "The Graduate", "release_date": "1967-12-21", "status": "Released", "production_companies": "Lawrence Turman Films, Inc., AVCO Embassy Pictures"}
- {"record": 2010, "id": "13597", "title": "Labyrinth", "release_date": "1986-06-27", "status": "Released", "production_companies": "Henson Associates, Inc., Lucasfilm Ltd., The Jim Henson Company, Delphi V Productions, Henson Organisation, TriStar Pictures"}
- {"record": 2017, "id": "277217", "title": "Descendants", "release_date": "2015-07-31", "status": "Released", "production_companies": "Bad Angels Productions, Ltd., 5678 Productions"}

Splitting `Lawrence Turman Films, Inc., AVCO Embassy Pictures` on `, ` yields `Inc.` as a standalone token. Also, `ONF | NFB` shows a pipe inside a company label; parentheses can contain comma-separated role names. A universal split on all punctuation is unsafe.

**Parsing recommendation:** Company names can contain punctuation and corporate suffixes. A comma-plus-space inside a name is indistinguishable from a separator here. Neither a comma split nor a comma-space split guarantees true company identity. Preserve the raw value and resolve ambiguous names before assigning lookup keys.

### production_countries

Ten unmodified raw field examples (record numbers exclude the header):

- {"record": 1, "id": "27205", "value": "United Kingdom, United States of America"}
- {"record": 2, "id": "157336", "value": "United Kingdom, United States of America"}
- {"record": 3, "id": "155", "value": "United Kingdom, United States of America"}
- {"record": 4, "id": "19995", "value": "United States of America, United Kingdom"}
- {"record": 5, "id": "24428", "value": "United States of America"}
- {"record": 6, "id": "293660", "value": "United States of America"}
- {"record": 7, "id": "299536", "value": "United States of America"}
- {"record": 8, "id": "550", "value": "United States of America"}
- {"record": 9, "id": "118340", "value": "United States of America"}
- {"record": 10, "id": "680", "value": "United States of America"}

Provisional split results: **250 distinct trimmed labels**, 250 distinct untrimmed tokens, 828,777 token occurrences. Empty fields: 742,180; additional whitespace-only fields: 0.

| Check | Affected records |
| --- | --- |
| comma_without_following_space | 0 |
| token_edge_whitespace | 0 |
| empty_token | 0 |
| duplicate_tokens | 7 |
| casefold_duplicate_tokens | 7 |
| semicolon | 0 |
| pipe | 0 |
| brackets_or_braces | 0 |
| quote | 0 |
| linebreak | 0 |

Unicode casefold-equivalent variants across distinct trimmed labels: **0 groups**. Casefolding includes case differences and equivalences such as German ß/ss; these are not all strictly casing errors. Examples:
- None found.

Evidence — duplicate_tokens:
- {"id": "631534", "value": "Belgium, Congo, Congo, Germany"}
- {"id": "1410755", "value": "Afghanistan, Albania, Algeria, American Samoa, US Virgin Islands, Andorra, Angola, Anguilla, Antarctica, Antigua and Barbuda, Argentina, Armenia, Aruba, Australia, Azerbaijan, Bahamas, Bahrain, Bangladesh, Barbados, Belgium, Belize, Belarus, Benin, Bermuda, Bhutan, Bolivia, Bosnia and Herzegovina, Botswana, Bouvet Island, Brazil, British Indian Ocean Territory, British Virgin Islands, Brunei Darussalam, Bulgaria, Burkina Faso, Burma, Burundi, Cook Islands, Czechoslovakia, Chad, Montenegro, Czech Republic, China, Denmark, Dominica, Dominican Republic, Djibouti, East Germany, East Timor, Egypt, Ecuador, Eritrea, Estonia, Ethiopia, Faeroe Islands, Falkland Islands, Fiji, Philippines, Finland, France, French Guiana, French Southern Territories, French Polynesia, Gabon, Gambia, Ghana, Gibraltar, Grenada, Greenland, Georgia, Guadaloupe, Guam, Guatemala, Guinea, Guinea-Bissau, Guyana, Haiti, Heard and McDonald Islands, Honduras, Hong Kong, Chile, Croatia, India, Indonesia, Iraq, Iran, Ireland, Iceland, Italy, Israel, Jamaica, Japan, Yemen, South Africa, South Georgia and the South Sandwich Islands, South Korea, South Sudan, Jordan, Cayman Islands, Cambodia, Cameroon, Canada, Cape Verde, Qatar, Kazakhstan, Kenya, Kiribati, Cocos  Islands, Colombia, Comoros, Congo, Congo, Kosovo, Costa Rica, Cuba, Kuwait, Cyprus, Kyrgyz Republic, Lao People's Democratic Republic, Lesotho, Lebanon, Liberia, Libyan Arab Jamahiriya, Liechtenstein, Lithuania, Latvia, Luxembourg, Macao, Madagascar, Hungary, Macedonia, Malaysia, Malawi, Maldives, Mali, Malta, Morocco, Marshall Islands, Martinique, Mauritius, Mauritania, Mayotte, United States Minor Outlying Islands, Mexico, Micronesia, Moldova, Monaco, Mongolia, Montserrat, Mozambique, Myanmar, Namibia, Nauru, Germany, Nepal, Niger, Nigeria, Nicaragua, Niue, Netherlands Antilles, Netherlands, Norfolk Island, Norway, Northern Ireland, New Caledonia, New Zealand, Oman, Pakistan, Palau, Palestinian Territory, Panama, Papua New Guinea, Paraguay, Peru, Pitcairn Island, Cote D'Ivoire, Poland, Puerto Rico, Portugal, Austria, Reunion, Equatorial Guinea, Romania, Russia, Rwanda, Greece, St. Pierre and Miquelon, El Salvador, Samoa, San Marino, Saudi Arabia, Senegal, Serbia and Montenegro, North Korea, Northern Mariana Islands, Seychelles, Sierra Leone, Singapore, Slovakia, Slovenia, Somalia, Soviet Union, United Arab Emirates, United States of America, Serbia, Sri Lanka, Central African Republic, Sudan, Suriname, St. Helena, St. Lucia, St. Kitts and Nevis, Sao Tome and Principe, St. Vincent and the Grenadines, Swaziland, Syrian Arab Republic, Solomon Islands, Spain, Svalbard & Jan Mayen Islands, Sweden, Switzerland, Tajikistan, Tanzania, Thailand, Taiwan, Togo, Tokelau, Tonga, Trinidad and Tobago, Tunisia, Turkey, Turkmenistan, Turks and Caicos Islands, Tuvalu, Uganda, Ukraine, Uruguay, Uzbekistan, Christmas Island, Vanuatu, Holy See, United Kingdom, Venezuela, Vietnam, Timor-Leste, Wallis and Futuna Islands, Yugoslavia, Zaire, Zambia, Western Sahara, Zimbabwe"}
- {"id": "1239477", "value": "Congo, Congo"}

Most frequent provisional labels (label, occurrence count):
- ["United States of America", 220829]
- ["Japan", 55924]
- ["France", 52600]
- ["United Kingdom", 50544]
- ["Germany", 49044]
- ["Canada", 27859]
- ["India", 24628]
- ["Brazil", 22552]
- ["Italy", 21594]
- ["Spain", 18374]

The observed vocabulary contains historical/alternate labels including `Soviet Union`, `Czechoslovakia`, `Burma`, `Myanmar`, `East Timor` and `Timor-Leste`. These are observations of labels, not a claim that each is a current sovereign state or that all are interchangeable. `Congo` repeats within anomalous long country lists, so a name-only key cannot prove country identity. Two records have country fields longer than 1,000 characters (IDs `1410755` and `1469713`); one reaches 3,023 characters. Review these records before treating their links as trustworthy.

**Parsing recommendation:** Treat labels as source country names, not ISO codes. Review unusual labels and punctuation before generating local country keys. Do not infer missing country codes or company origin countries.

### spoken_languages

Ten unmodified raw field examples (record numbers exclude the header):

- {"record": 1, "id": "27205", "value": "English, French, Japanese, Swahili"}
- {"record": 2, "id": "157336", "value": "English"}
- {"record": 3, "id": "155", "value": "English, Mandarin"}
- {"record": 4, "id": "19995", "value": "English, Spanish"}
- {"record": 5, "id": "24428", "value": "English, Hindi, Russian"}
- {"record": 6, "id": "293660", "value": "English"}
- {"record": 7, "id": "299536", "value": "English, Xhosa"}
- {"record": 8, "id": "550", "value": "English"}
- {"record": 9, "id": "118340", "value": "English"}
- {"record": 10, "id": "680", "value": "English, Spanish, French"}

Provisional split results: **186 distinct trimmed labels**, 186 distinct untrimmed tokens, 873,960 token occurrences. Empty fields: 712,705; additional whitespace-only fields: 0.

| Check | Affected records |
| --- | --- |
| comma_without_following_space | 0 |
| token_edge_whitespace | 0 |
| empty_token | 0 |
| duplicate_tokens | 1 |
| casefold_duplicate_tokens | 1 |
| semicolon | 218 |
| pipe | 0 |
| brackets_or_braces | 0 |
| quote | 0 |
| linebreak | 0 |

Unicode casefold-equivalent variants across distinct trimmed labels: **0 groups**. Casefolding includes case differences and equivalences such as German ß/ss; these are not all strictly casing errors. Examples:
- None found.

Evidence — duplicate_tokens:
- {"id": "974547", "value": "Ndebele, Ndebele, Shona, Sotho, Tswana"}

Evidence — semicolon:
- {"id": "17654", "value": "Afrikaans, Chichewa; Nyanja, Sotho, Xhosa, Zulu, English"}
- {"id": "505642", "value": "English, French, Haitian; Haitian Creole, Spanish, Xhosa"}
- {"id": "491480", "value": "Chichewa; Nyanja, English"}

Most frequent provisional labels (label, occurrence count):
- ["English", 322101]
- ["French", 58873]
- ["Japanese", 56871]
- ["Spanish", 55985]
- ["German", 44701]
- ["No Language", 36645]
- ["Portuguese", 28009]
- ["Russian", 25047]
- ["Italian", 23262]
- ["Mandarin", 21471]

Semicolons occur inside labels such as `Chichewa; Nyanja` and `Haitian; Haitian Creole`; do not split these automatically. The duplicate `Ndebele` label for ID `974547` may be repeated data or flattened distinct identities; the CSV contains no language entity IDs to resolve that ambiguity.

**Parsing recommendation:** Treat these as language display names. Do not join them directly to the codes in original_language without a verified mapping. Review punctuation and empty-token anomalies before normalization.

### keywords

Ten unmodified raw field examples (record numbers exclude the header):

- {"record": 1, "id": "27205", "value": "rescue, mission, dream, airplane, paris, france, virtual reality, kidnapping, philosophy, spy, allegory, manipulation, car crash, heist, memory, architecture, los angeles, california, dream world, subconscious"}
- {"record": 2, "id": "157336", "value": "rescue, future, spacecraft, race against time, artificial intelligence (a.i.), nasa, time warp, dystopia, expedition, space travel, wormhole, famine, black hole, quantum mechanics, family relationships, space, robot, astronaut, scientist, single father, farmer, space station, curious, space adventure, time paradox, thoughtful, time-manipulation, father daughter relationship, 2060s, cornfield, time manipulation, complicated"}
- {"record": 3, "id": "155", "value": "joker, sadism, chaos, secret identity, crime fighter, superhero, anti hero, scarecrow, based on comic, vigilante, organized crime, tragic hero, anti villain, criminal mastermind, district attorney, super power, super villain, neo-noir"}
- {"record": 4, "id": "19995", "value": "future, society, culture clash, space travel, space war, space colony, tribe, romance, alien, futuristic, space, alien planet, marine, soldier, battle, love affair, nature, anti war, power relations, joyful"}
- {"record": 5, "id": "24428", "value": "new york city, superhero, shield, based on comic, alien invasion, superhero team, aftercreditsstinger, duringcreditsstinger, marvel cinematic universe (mcu)"}
- {"record": 6, "id": "293660", "value": "superhero, anti hero, mercenary, based on comic, aftercreditsstinger, duringcreditsstinger"}
- {"record": 7, "id": "299536", "value": "sacrifice, magic, superhero, based on comic, space, battlefield, genocide, magical object, super power, aftercreditsstinger, marvel cinematic universe (mcu), cosmic"}
- {"record": 8, "id": "550", "value": "dual identity, rage and hate, based on novel or book, nihilism, fight, support group, dystopia, insomnia, alter ego, breaking the fourth wall, split personality, quitting a job, dissociative identity disorder, self destructiveness"}
- {"record": 9, "id": "118340", "value": "spacecraft, based on comic, space, orphan, adventurer, aftercreditsstinger, duringcreditsstinger, marvel cinematic universe (mcu)"}
- {"record": 10, "id": "680", "value": "drug dealer, boxer, massage, stolen money, briefcase, crime boss, redemption, heirloom, dance competition, los angeles, california, theft, nonlinear timeline, multiple storylines, neo-noir, hilarious"}

Provisional split results: **74,815 distinct trimmed labels**, 74,819 distinct untrimmed tokens, 1,186,679 token occurrences. Empty fields: 1,136,845; additional whitespace-only fields: 0.

| Check | Affected records |
| --- | --- |
| comma_without_following_space | 14 |
| token_edge_whitespace | 565 |
| empty_token | 0 |
| duplicate_tokens | 1,875 |
| casefold_duplicate_tokens | 1,876 |
| semicolon | 4 |
| pipe | 4 |
| brackets_or_braces | 4 |
| quote | 17 |
| linebreak | 0 |

Unicode casefold-equivalent variants across distinct trimmed labels: **2 groups**. Casefolding includes case differences and equivalences such as German ß/ss; these are not all strictly casing errors. Examples:
- ["fussball", "fußball"]
- ["preussen", "preußen"]

Evidence — comma_without_following_space:
- {"id": "502610", "value": "metal, chilean,"}
- {"id": "1602882", "value": "cult,肢解"}
- {"id": "1398070", "value": "hypnotic ,human, nature, authentic ,degeneration,"}

Evidence — token_edge_whitespace:
- {"id": "603", "value": "man vs machine, martial arts, dream, artificial intelligence (a.i.), saving the world, hacker, self sacrifice, virtual reality, fight, prophecy, truth, philosophy, dystopia, insurgence, simulated reality , cyberpunk, dream world, woman director, messiah, action hero, gnosticism, complex"}
- {"id": "37165", "value": "paranoia, dystopia, suspicion, video surveillance, deception, hidden camera, simulated reality , television producer, tv show in film, make believe"}
- {"id": "127585", "value": "1970s, mutant, time travel, based on comic, superhuman, storm, political intrigue , extinction, beast, claws, aftercreditsstinger, changing the past or future"}

Evidence — duplicate_tokens:
- {"id": "1771", "value": "new york city, nazi, superhero, world war ii, heroism, shield, based on comic, super soldier, period drama, brooklyn, new york city, aftercreditsstinger, marvel cinematic universe (mcu), origin story, soldiers, war"}
- {"id": "496243", "value": "dark comedy, private lessons, birthday party, con artist, working class, psychological thriller, class differences, housekeeper, tutor, family, crime family, unemployed, satirical, desperate, wealthy family, complex, south korea, seoul, south korea, critical, egotistical, hilarious, intense, baffled, callous, dubious, farcical, mean spirited, straightforward, urgent"}
- {"id": "424", "value": "factory, hero, based on novel or book, nazi, concentration camp, ss (nazi schutzstaffel), holocaust (shoah), world war ii, ghetto, jew persecution, kraków, poland, defense industry, auschwitz-birkenau concentration camp, biography, based on true story, industrialist, historical fiction, black and white, train, poland, weapons manufacturer, absurd"}

Evidence — semicolon:
- {"id": "37806", "value": "schotland; kasteel; spook; mcbrokkenpap, fan film"}
- {"id": "1457889", "value": "downtrodden; delusional; prison; side hustle"}
- {"id": "1073814", "value": "himalaya mountain range, pakistan, mountain climbing, mountaineering, sherpa, alpinism, mountain guide, goat climber, k2 summit, محمد علی سدپارہ;"}

Evidence — pipe:
- {"id": "1221405", "value": "based on video game, action/adventure | chase/escape, horror, horror | supernatural"}
- {"id": "1320133", "value": "religion and supernatural, supernatural, psychological thriller, found footage, teen adventure, supernatural horror, teen horror, found footage film, action/adventure | chase/escape, horror, horror | supernatural, urban adventure, supernatural thriller"}
- {"id": "1301840", "value": "documental | ii guerra mundial. años 40. documental sobre historia"}

Evidence — brackets_or_braces:
- {"id": "1125557", "value": "short film, visual music, [ctrl], at your own pace, saint remy, cl0ud, sigma ulterna, the great big ben"}
- {"id": "1230270", "value": "ator udachi candeiras, faicontec estudios, joão e o pé de feij]ao"}
- {"id": "1647917", "value": "détective dubois - l'affaire michel boulon [court-metrage], micro sur la moustache"}

Most frequent provisional labels (label, occurrence count):
- ["short film", 30630]
- ["gay pornography", 17357]
- ["woman director", 16114]
- ["based on novel or book", 6671]
- ["anal sex", 6257]
- ["compilation", 5457]
- ["concert", 5376]
- ["lgbt", 5321]
- ["murder", 5014]
- ["biography", 4131]

Additional delimiter evidence: `warhammer 40,000: darktide` contains a comma without a following space, while `simulated reality ` has trailing whitespace. Semicolon-joined phrases and trailing commas also occur. These cases require different handling, so neither splitting every comma nor splitting on every punctuation mark is a safe universal rule.

**Parsing recommendation:** Phrases can contain commas: the observed first record includes `paris, france` and `los angeles, california`. The CSV alone cannot establish whether these are one phrase or multiple keywords. Provisional token counts therefore cannot establish true keyword cardinality; preserve ambiguous raw values for review.

## ERD assessment

### A. Columns directly supported by the dataset

| Planned Movie field | Raw column | Recommended SQL family / evidence |
| --- | --- | --- |
| movie_id | id | INT (observed range); consider BIGINT for future growth |
| title | title | TEXT; size from observed lengths |
| original_title | original_title | VARCHAR(255+) with growth allowance |
| release_date | release_date | DATE, nullable |
| runtime | runtime | INT; review outliers |
| overview | overview | TEXT; size from observed lengths |
| tagline | tagline | TEXT; size from observed lengths |
| status | status | VARCHAR(15+) with growth allowance |
| adult | adult | BOOLEAN (explicitly map True/False) |
| budget | budget | BIGINT; keep unknown-zero policy separate |
| revenue | revenue | BIGINT; keep unknown-zero policy separate |
| popularity | popularity | DECIMAL or DOUBLE; fractional score |
| vote_average | vote_average | DECIMAL; fractional rating |
| vote_count | vote_count | INT; nonnegative count |
| original_language | original_language | VARCHAR(2+) with growth allowance |
| imdb_id | imdb_id | VARCHAR(10+) with growth allowance |
| homepage | homepage | TEXT; size from observed lengths |
| poster_path | poster_path | VARCHAR(32+) with growth allowance |
| backdrop_path | backdrop_path | VARCHAR(32+) with growth allowance |

Length suggestions are lower bounds from this snapshot, not final DDL. Use Unicode-capable storage. SQL `TEXT` limits may be byte-based; review exceptionally long UTF-8 values before selecting a specific text type. `imdb_id` is text because its values include a prefix. Asset paths and homepage URLs are text, not image/file blobs.

### B. Multi-valued columns requiring normalization

| Raw column | Lookup table | Junction table | What the source supplies |
| --- | --- | --- | --- |
| genres | Genre | Movie_Genre | Names/labels only; no entity IDs |
| production_companies | Production_Company | Movie_Company | Names/labels only; no entity IDs |
| production_countries | Country | Movie_Country | Names/labels only; no entity IDs |
| spoken_languages | Language | Movie_Language | Names/labels only; no entity IDs |
| keywords | Keyword | Movie_Keyword | Names/labels only; no entity IDs |

**Recommendation:** The observed multi-valued fields support movie-to-lookup many-to-many relationships conceptually. Empty source fields should represent unknown/no supplied links, not a synthetic empty lookup record. After reviewed parsing, avoid repeated `(movie_id, lookup_id)` pairs. Any locally generated lookup keys would be project surrogate keys, not recovered TMDB entity IDs.

### C. ERD discrepancies

- **Planned Movie fields absent from the raw CSV:** none after mapping raw `id` to planned `movie_id`. There is no literal `movie_id` column; this is a rename, not missing movie identity.
- **Unaccounted raw columns:** none. The dataset’s 24 fields are accounted for by 19 Movie fields and five fields feeding lookup/junction tables.
- **Lookup attributes not supplied:** no genre/company/country/language/keyword entity IDs, company-country relationships, country ISO codes, or mapping from original-language codes to spoken-language names. These must not be invented from the flattened labels.
- **Datatype recommendations:** use numeric integers for IDs/counts/runtime; a sufficiently wide integer for finances; fractional numeric types for ratings/popularity; a boolean for adult; a nullable date for release_date; and Unicode text widths based on the complete profile. The prompt did not include existing SQL datatypes, so these are recommendations rather than claims that specific existing types are wrong.
- **Language relationship:** `original_language` stores a single code while `spoken_languages` supplies multiple display names. If both use Language, distinguish the original-language foreign key from the spoken-language junction and obtain a verified code-to-name mapping. The CSV alone does not prove that original language always appears among spoken languages.
- **Company and country relationship:** production countries describe the movie’s production countries; they do not establish where each listed company is incorporated. Do not add Company → Country facts from co-occurrence.
- **Identity and deduplication:** lookup labels are not guaranteed unique entity identities. Case/whitespace variants need a reviewed policy; database collation may merge labels that the raw exact distinct counts keep separate. Repeated provisional tokens show why junction uniqueness must be considered after resolving parsing ambiguity.
- **Movie primary key is not ready:** 977 repeated IDs carry conflicting data. Agree on conflict resolution before enforcing `movie_id` uniqueness. IMDb IDs are also missing in 812,824 rows and should not be assumed to be an alternative mandatory key.
- **Fields that may be optional:** homepage, tagline, poster_path and backdrop_path can be omitted from a narrowly analytical application if the team agrees. Their sparsity and maximum lengths are evidence for that decision; they are not intrinsically invalid. Titles, overview and original title can still support search and display. Do not store derived profit/ROI/year simply because they can be computed; none is supplied in this CSV.
- **Feasibility:** the planned Movie plus five lookup/junction pairs is feasible at the level of attributes and relationship shape. Reliable company/keyword entities remain conditional on resolving the lossy list representation. No redesigned ERD or database implementation is included.

## Data-quality audit

| Check | Observation |
| --- | --- |
| Completely empty rows | 0 |
| Blank physical records | 0 |
| Wrong field count | 0 |
| Additional duplicate full rows | 384 |
| Additional duplicate-ID rows | 1364 |
| Missing/whitespace-only titles | 25 |
| Strict UTF-8 decoding failures | 0; complete file decoded successfully |
| Replacement-character cells | 47 |
| Possible mojibake marker cells | 321 |
| Control-character cells (excluding tab/CR/LF) | 1 |
| Leading/trailing whitespace cells | 2013 |
| Whitespace-only cells | 1397 |
| Literal null-marker strings | 2361 |

Encoding markers are heuristic evidence, not proof that text can be repaired. Valid UTF-8 may already encode corrupted characters. No original values were decoded with replacement or repaired.

### Suspicious records and apparent length caps

A targeted title heuristic matching `car rental` followed by `customer`/`service`, or `customer…service…phone`/`number`, flags **143 records**. This is a limited scan for suspected service spam, not an exhaustive invalid-movie count. Examples below are quoted raw data, not verified contact information or recommendations.

- {"record": 280457, "id": "1619798", "title": "online fix issue all Zelle Customer Service Numbers for bloking password recover", "release_date": "", "status": "Released"}
- {"record": 616450, "id": "1660950", "title": "Kraken Customer Service ☎️ +1-858-423-8635 Phone Number, Email, Help Center", "release_date": "", "status": "Released"}
- {"record": 618031, "id": "1658749", "title": "Complete List Of Kraken® Customer Service™ USA Numbers Support 2026", "release_date": "", "status": "Released"}

There are **155 overviews exactly 1,000 characters long**, which is also the observed maximum; this suggests a possible upstream length cap but does not prove truncation. Two original titles are exactly 255 characters long, also that field’s maximum. Ten titles are exactly 255 characters long, while title itself reaches 324. Do not infer or reconstruct omitted content.

Literal null-marker detection is deliberately only a flag. For example, `original_language` contains the raw code `na` once; it must not be erased merely because some CSV readers treat `NA`-like strings as missing.

### Categorical values

**adult**

| Raw value | Rows |
| --- | --- |
| "False" | 1,352,383 |
| "True" | 148,500 |

**status**

| Raw value | Rows |
| --- | --- |
| "Released" | 1,442,809 |
| "Planned" | 12,843 |
| "Post Production" | 17,405 |
| "In Production" | 26,523 |
| "Rumored" | 917 |
| "Canceled" | 386 |

Original-language raw vocabulary (code, count):

{"en": 824873, "ko": 16295, "fr": 86210, "ja": 69541, "it": 29891, "es": 77447, "pl": 9169, "pt": 46694, "hi": 9236, "tr": 10371, "da": 6327, "de": 65898, "cn": 5462, "id": 6437, "zh": 47323, "sv": 10515, "el": 6069, "ru": 29566, "sr": 1758, "fa": 5504, "th": 4288, "ar": 10850, "no": 3462, "nb": 637, "fi": 4089, "te": 3318, "la": 60, "nl": 11629, "hu": 4653, "he": 3196, "is": 1433, "ro": 2682, "gl": 463, "uk": 3777, "eu": 384, "et": 1494, "bs": 414, "bn": 4178, "xx": 8234, "sh": 1959, "km": 343, "cs": 12935, "tn": 10, "ml": 4584, "mk": 850, "ga": 147, "hy": 624, "ku": 506, "ka": 1296, "ta": 5643, "kn": 1863, "tl": 7640, "vi": 1642, "ca": 2012, "dz": 47, "sw": 133, "wo": 70, "kk": 809, "sk": 2955, "mi": 39, "lv": 1841, "bo": 104, "ps": 62, "mn": 576, "lt": 1169, "ur": 923, "sl": 1196, "sc": 7, "af": 461, "hr": 1517, "se": 81, "iu": 54, "ms": 1659, "bm": 36, "mr": 1382, "bg": 1335, "cy": 108, "am": 290, "lo": 49, "xh": 23, "qu": 60, "yi": 96, "yo": 66, "sq": 727, "pa": 856, "eo": 28, "gu": 312, "zu": 156, "st": 21, "ne": 530, "ak": 18, "mt": 41, "as": 216, "rw": 27, "ay": 12, "ln": 16, "mo": 56, "si": 325, "ff": 14, "so": 42, "ky": 185, "ik": 1, "kl": 32, "az": 959, "ab": 95, "jv": 198, "sn": 12, "li": 6, "fo": 40, "su": 11, "my": 400, "tg": 63, "ks": 17, "ht": 81, "lb": 77, "tk": 69, "rm": 13, "ha": 30, "sa": 18, "sm": 13, "fy": 14, "om": 5, "or": 1137, "ny": 12, "bi": 6, "gd": 51, "be": 140, "mg": 70, "uz": 308, "cr": 22, "tw": 11, "ia": 4, "gn": 34, "nn": 24, "co": 5, "mh": 7, "ig": 16, "ug": 17, "tt": 23, "os": 3, "nv": 5, "ty": 8, "dv": 55, "ie": 4, "sd": 9, "ba": 16, "oc": 7, "sg": 7, "nd": 3, "kw": 12, "ti": 13, "aa": 2, "ki": 4, "gv": 2, "av": 5, "lg": 11, "to": 8, "hz": 3, "ch": 3, "fj": 6, "ss": 4, "nr": 1, "an": 2, "ho": 1, "na": 1, "oj": 6, "ve": 2, "ee": 1, "ce": 8, "br": 7, "ng": 2, "ii": 1, "ts": 1, "cv": 2, "rn": 1, "za": 2, "kj": 1, "kv": 1, "kg": 1}

Strange boolean values (anything other than exact `True`, `False`, or empty): {}

### Text widths and whitespace

| Column | Max characters | Rows >255 chars | Rows >65,535 UTF-8 bytes | Edge whitespace | Whitespace only | Longest-value movie ID |
| --- | --- | --- | --- | --- | --- | --- |
| title | 324 | 11 | 0 | 80 | 5 | 622274 |
| status | 15 | 0 | 0 | 0 | 0 | 43217 |
| backdrop_path | 32 | 0 | 0 | 0 | 0 | 27205 |
| homepage | 1,088 | 110 | 0 | 30 | 25 | 1511947 |
| imdb_id | 10 | 0 | 0 | 0 | 0 | 634649 |
| original_language | 2 | 0 | 0 | 0 | 0 | 27205 |
| original_title | 255 | 0 | 0 | 101 | 0 | 1743825 |
| overview | 1,000 | 457,044 | 0 | 1,686 | 1,367 | 512019 |
| poster_path | 32 | 0 | 0 | 0 | 0 | 27205 |
| tagline | 256 | 14 | 0 | 6 | 0 | 266000 |
| genres | 173 | 0 | 0 | 0 | 0 | 1321708 |
| production_companies | 708 | 205 | 0 | 12 | 0 | 74639 |
| production_countries | 3,023 | 8 | 0 | 0 | 0 | 1410755 |
| spoken_languages | 177 | 0 | 0 | 0 | 0 | 725480 |
| keywords | 6,738 | 2,254 | 0 | 98 | 0 | 1672375 |

**Recommendation:** VARCHAR(100) or VARCHAR(255) is unsafe wherever the observed maximum exceeds that limit. Keep overview and long free-text/URL fields in an appropriate text type; choose explicit growth allowance for the remaining text fields. SQL byte limits and Unicode encoding must be considered separately from character counts.

### Examples: whitespace_only

Values in this audit subsection are limited to the first 500 characters for readability.

- {"record": 11399, "id": "596601", "column": "homepage", "value": " "}
- {"record": 144072, "id": "272089", "column": "homepage", "value": " "}
- {"record": 157212, "id": "64798", "column": "overview", "value": " "}
- {"record": 263070, "id": "1338657", "column": "overview", "value": " "}
- {"record": 294554, "id": "1169535", "column": "overview", "value": " "}

### Examples: edge_whitespace

Values in this audit subsection are limited to the first 500 characters for readability.

- {"record": 11399, "id": "596601", "column": "homepage", "value": " "}
- {"record": 15611, "id": "63892", "column": "overview", "value": "The widow Barny lives in Nazi-occupied France, looking after her half-Jewish daughter in a small village. When the Germans arrive, she decides to baptize her and chooses priest Léon Morin to do so. After spending some time with him, the relationship with her confessor turns into a confrontation with both God and her own repressed desire. "}
- {"record": 21510, "id": "809733", "column": "overview", "value": "Antoine, a history teacher in his early 50s, learns that he has become very hard of hearing. Unable to own up to his handicap, he resigns himself to living in his bubble, even though his entourage finds his behavior increasingly odd. His encounter with Claire, widow and mother of a young girl who has stopped speaking, will lead him to open up to the world. "}
- {"record": 23405, "id": "105945", "column": "overview", "value": "Memorial Day, 1993. When 13-year-old Kyle Vogel discovers the World War II footlocker belonging to his grandfather, Bud, everyone tells Kyle to put it back. Luckily, he ignores them. Although Bud has never talked about the war, he finds himself striking a deal with his grandson: Kyle can pick any three souvenirs, and Bud will tell him the stories behind each one. Memorial Day not only takes us on a journey into Bud's complicated wartime past, but also into Kyle's wartime future. As the two men s"}
- {"record": 1748, "id": "403119", "column": "keywords", "value": "sibling relationship, diving, shark attack, cage, creature, shark, trapped underwater "}

### Examples: replacement_character

Values in this audit subsection are limited to the first 500 characters for readability.

- {"record": 238074, "id": "431197", "column": "overview", "value": "Should we believe everything we hear on the news? Can we trust the national media? Are we being fed the truth or an agenda?  The 60 Minutes Deception takes you behind the scenes of one of America's most popular and longest running news magazine shows and reveals a shocking web of deceit!  In The 60 Minutes Deception you will witness firsthand:  How a dedicated and courageous journalist was viciously smeared by \"60 Minutes\" at the request of the White House.  How Mike Wallace, the host of \"60 Min"}
- {"record": 306160, "id": "1490256", "column": "title", "value": "� (i'm sorry i couldn't be there yesterday, )"}
- {"record": 306160, "id": "1490256", "column": "original_title", "value": "� (i'm sorry i couldn't be there yesterday, )"}
- {"record": 306160, "id": "1490256", "column": "overview", "value": "neuro  _ pharmacology, route saturation,  salt like city is so nice. �"}
- {"record": 315372, "id": "260010", "column": "overview", "value": "Priyamani stars as Suhani, who�s too scared to lead a normal life. She works in a Software company where everyone takes her for granted. One fateful night, she rescues Krishna Prasad (Tanikella Bharani) who�s injured after a car accident. When he wakes up, the two have a conversation where Suhani tells him how she�s scared about everything, of everyone. Having understood her anger and frustration, he �gifts� her, a revolver with one bullet and tells her to take revenge on that one person she hat"}

### Examples: possible_mojibake

Values in this audit subsection are limited to the first 500 characters for readability.

- {"record": 52756, "id": "35647", "column": "overview", "value": "The film tells the true story of French clown Miloud Oukili from his arrival in Romania in 1992 (three years after the fall of Ceausescu) to his encounter with the street children of Bucharest, known as Â«boskettariÂ» who live in the streets and sleep in Bucharest's sewers, eking a living out of petty crime, begging, and prostitution."}
- {"record": 73277, "id": "187448", "column": "overview", "value": "David begins experiencing cloudy memories of a long-lost life amidst the violent Cortello family in Sicily Ã¢â'¬Â¦ a family he ultimately betrayed. And the wages of sin are deadly."}
- {"record": 88260, "id": "71871", "column": "overview", "value": "Pat Metheny is one of the most original and distinctive guitarists of modern times. Together with long time collaborator and keyboards player Lyle Mays he founded the Pat Metheny Group in 1978. Instantly successful, they have established themselves at the forefront of jazz-rock fusion with a succession of best selling albums and sell out world tours. This new DVD, filmed in late 2005, features the full concert version of his most recent album \"The Way Up\", which earned Pat Metheny Group their 10"}
- {"record": 106980, "id": "409705", "column": "overview", "value": "Alice Nellis's small-scale debut tragicomedy spotlights small-town elections. The protagonist, a university student name Jana (Theodora RemundovÃ¡) who is trying to solve a troubled relationship with a married man, takes her mother's place on the election commission. In the meantime the mother (Iva JanzurovÃ¡) is going through her own small domestic crisis with her husband (Leos SucharÃ­pa). Thanks to excellent acting performances and restrained direction, the film convincingly outlines interper"}
- {"record": 133122, "id": "381126", "column": "title", "value": "Taego Ãwa"}

### Examples: control_character

Values in this audit subsection are limited to the first 500 characters for readability.

- {"record": 1131665, "id": "229718", "column": "overview", "value": "A young man meets a mysterious cyberspace personality and complicaons arise when a virus is released and a top secret project is uncovered."}

### Examples: literal_null_marker

Values in this audit subsection are limited to the first 500 characters for readability.

- {"record": 92406, "id": "812665", "column": "tagline", "value": "none"}
- {"record": 164151, "id": "384717", "column": "original_title", "value": "Nan"}
- {"record": 263139, "id": "1776806", "column": "backdrop_path", "value": "None"}
- {"record": 264825, "id": "1776594", "column": "backdrop_path", "value": "None"}
- {"record": 267256, "id": "1776621", "column": "backdrop_path", "value": "None"}

## Deliverables and validation

- `dataset_inspection_report.md`: this report, with full-file findings and recommendations.
- `column_profile.csv`: one row per original column, retaining header order, with exact counts, detected types, text lengths and sample strings.
- `tmdb_sample_1000.csv`: deterministic raw-value sample, original column order, with valid CSV quoting and UTF-8 encoding.

Validation: 24 profile rows; 1,000 sample records; sample write/read field equality passed; date categories reconcile to all 1,500,883 records; source SHA-256 matches before/after. The sample is intended for structural inspection, not as a substitute for full-file statistics.

Inspection ends here. Database creation, cleaning, deduplication and ETL remain pending the team’s approval of these findings.
