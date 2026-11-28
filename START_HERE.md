# MovieDB source submission · Group 16

If you cloned the GitHub repository, obtain the source submission ZIP for the original and cleaned datasets. If you already extracted the ZIP, the data is included.

Open [the user manual](docs/user_manual.md) for the environment, configuration, launch modes, and application walkthrough. Run the PowerShell commands from the extracted `INF2003_MovieDB` folder containing `run_app.py`. The absolute paths in older project notes refer to the development machine.

## What is included

The original 24-column TMDB snapshot is `TMDB_movie_dataset_v11.csv`. Its SHA-256 is `e3e1f3239facab5e00a28d680b97efbcc696aa7a58a40ba7640b0848baaf20f8`. The ten cleaned CSVs in `data/processed` and the company-parsing and reconciliation records in `data/audit` are ready for the supplied database loaders. The cleaned snapshot contains 1,499,494 movies. [ETL and data dictionary](README_ETL.md) · [Dataset source and fingerprint](data/inspection/dataset_inspection_report.md)

## Configure the application

Follow sections 1–2 of the manual to install the four Python dependencies in a fresh Python 3.12 virtual environment and copy `.env.example` to `.env`. The two catalogues require MySQL and MongoDB server installations. Use credentials specific to your machine. The setup below is for new, empty database targets; for an existing populated MovieDB installation, use [the restart instructions](docs/live_integration_recovery.md#repeatable-powershell-startup).

### MySQL catalogue on a fresh server

1. Install MySQL Server 8.4 and its command-line client. Use a database operator for the import. In addition to rights on the catalogue schema, the supplied SQL sets restricted session variables and needs `SESSION_VARIABLES_ADMIN` or equivalent DBA privileges. A schema-only import account encounters error 1227. The application reader keeps its separate SELECT-only account. The bulk load requires `local_infile=ON` on the target during import. Record its original setting and restore it afterwards.
2. Build the import files from the supplied cleaned CSVs, then follow [the SQL creation, import, and validation steps](docs/database_import.md#running-later-on-windows). The preparation command is:

   ```powershell
   & .\.venv\Scripts\python.exe src/database/prepare_import.py
   ```

   Run the documented `run_sql.py` actions in order: `create`, `schema-check`, `import`, and `validate`. Pass your client path, user, host, and port. Check for the commit message, zero load diagnostics, and the expected counts across all nine tables. The total is 5,544,613 rows.
3. From the extracted root, open the MySQL client on the same target. Install the five historical views with `SOURCE sql/views/analytics_views.sql`. For a fresh local reader account on MySQL 8.4, a database administrator can run the following and store the generated password privately:

   ```sql
   CREATE USER 'movie_app'@'localhost' IDENTIFIED BY RANDOM PASSWORD;
   GRANT SELECT ON movie_industry_db.* TO 'movie_app'@'localhost';
   ```

   Set the catalogue host, port, schema, reader username and password in your extracted copy's `.env`.

### MongoDB catalogue on a fresh server

1. Start MongoDB Community Server 8.0 with a new data directory and loopback binding. Install `mongosh`. In the PowerShell session used for loading, set `$env:MONGODB_URI` to your new catalogue instance. The loader reads this process variable. Set `MONGODB_URI` in the app's `.env` to the same endpoint. The default catalogue port is 27017.
2. Prepare the full BSON stream, then import it into a new staging collection. Each command must succeed before continuing. Use a fresh work directory and staging name on a retry. [MongoDB loader and validation](docs/mongodb_loader.md)

   ```powershell
   & .\.venv\Scripts\python.exe src/database/load_mongodb.py prepare --full --expected-count 1499494 --work-dir data/mongodb/submission
   & .\.venv\Scripts\python.exe src/database/load_mongodb.py load --allow-full --work-dir data/mongodb/submission --database movie_industry_db --collection movies_stage_submission
   ```

3. Verify the preparation manifest has status `READY` and the latest load report has status `COMPLETE`, with 1,499,494 expected, acknowledged, and stored documents. For this snapshot the prepared BSON SHA-256 is `469d3c5acaa72d58335de4c72cd32729dec7b4ae968f52bca4876b191e6730fd`. The following read-only check fingerprints the complete staged collection in ID order against that published value.

   ```powershell
   @'
   import hashlib, os
   from bson.codec_options import CodecOptions
   from bson.raw_bson import RawBSONDocument
   from pymongo import MongoClient
   with MongoClient(os.environ["MONGODB_URI"]) as client:
       docs = client.movie_industry_db.movies_stage_submission
       raw = docs.with_options(codec_options=CodecOptions(document_class=RawBSONDocument))
       digest = hashlib.sha256()
       count = 0
       with raw.find({}).sort("_id", 1).batch_size(1000) as cursor:
           for document in cursor:
               digest.update(document.raw)
               count += 1
       if count != 1499494 or digest.hexdigest() != "469d3c5acaa72d58335de4c72cd32729dec7b4ae968f52bca4876b191e6730fd":
           raise SystemExit("Staging verification failed")
       print("Verified", count, "staged movie documents")
   '@ | & .\.venv\Scripts\python.exe -
   ```

4. After successful validation, connect `mongosh` to this same fresh instance. Publish using `db.getSiblingDB("movie_industry_db").movies_stage_submission.renameCollection("movies", false)`. The `false` argument protects an existing destination. From PowerShell, run `mongosh $env:MONGODB_URI --file mongodb/indexes/create_indexes.js` and confirm the three named secondary indexes and the default ID index. [Index definitions](mongodb/indexes/README.md)

### Launch and check

- For catalogue browsing, run `& .\.venv\Scripts\python.exe run_app.py`. Visit `http://127.0.0.1:5000/health` and check both connections. Search for `Inception` and open TMDB 27205. In Genre Trends, select Action with start year 2019 and exclusive end year 2020. Expect 1,496 releases and 42 rating contributors.
- For persistent Demo CRUD, first follow [the one-time Demo provisioning guide](docs/stage4d4_separate_demo.md#one-time-setup-after-approval) on your new targets. It covers the separate SQL schema and restricted accounts, dedicated authenticated MongoDB process, validator, privileges, and three private app settings. Then launch `run_app.py --demo` and use section 6 of the manual. Port 5000 must be free for either launch mode.
- From the extracted root, `& .\.venv\Scripts\python.exe -m unittest discover -s tests -v` runs the ordinary Python suite. If Node.js is installed, `node tests/test_mongodb_indexes.js` checks the index setup logic.
