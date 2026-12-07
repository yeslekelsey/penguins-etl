# Palmer Penguins ETL Pipeline

A containerized ETL (extract, transform, load) pipeline for DS 2022 Data Project 1.
It reads the Palmer Penguins CSV, cleans it, converts body mass from grams to
kilograms, and saves the **average body mass by species and island**, along with
the cleaned rows and run metrics. Everything runs inside one Docker container,
and the results are written to a folder mounted from the host, so they remain
after the container exits. Optionally, the results are also loaded into a
MongoDB Atlas database.

## Architecture

![Architecture diagram](assets/architecture.png)

| Stage | Module | What it does |
|---|---|---|
| Extract | `src/penguins_etl/extract.py` | Reads the CSV with pandas, treats `NA` as missing, and checks that all 8 required columns are present. |
| Transform | `src/penguins_etl/transform.py` | 1. fixes data types (numbers; nullable integers for grams, flipper length, year) 2. removes duplicate rows 3. **rejects** rows whose species, island, or body mass is missing or whose body mass is not a positive number 4. fills a missing `sex` with `"unknown"` 5. adds `body_mass_kg` = `body_mass_g` / 1000 6. averages mass and counts penguins for each species and island |
| Load | `src/penguins_etl/load.py` | Writes each result to CSV in the output folder, creating the folder if it does not exist. |
| Load (optional) | `src/penguins_etl/load_db.py` | If MongoDB Atlas credentials are set, replaces the `penguins_clean` and `mass_by_species_island` collections in database `penguins_etl` with the same rows. |
| Orchestration | `src/penguins_etl/pipeline.py` | Runs the three stages in order, logs progress, and writes `run_metrics.json`. |

## Data source

- **File:** `data/penguins.csv`: 344 penguins, 8 columns (`species, island, bill_length_mm, bill_depth_mm, flipper_length_mm, body_mass_g, sex, year`). Missing values are written as `NA`.
- **Downloaded from:** <https://raw.githubusercontent.com/allisonhorst/palmerpenguins/main/inst/extdata/penguins.csv>
- **Dataset page:** <https://allisonhorst.github.io/palmerpenguins/>
- **License:** CC0 1.0 (public domain).

The sample is committed to this repository, so the pipeline needs no network access or accounts.

## Requirements

Only [Docker](https://docs.docker.com/get-docker/) is needed. The basic run needs no
configuration. Loading into MongoDB is optional and needs three environment variables;
see [Optional: also load into MongoDB Atlas](#optional-also-load-into-mongodb-atlas) and `.env.example`.

## Build, run, and test

Run these commands from the repository root.

**1. Build the image**
```bash
docker build -t penguins-etl .
```

**2. Run the complete pipeline on the sample data**
```bash
mkdir -p output
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$PWD/data:/app/data:ro" \
  -v "$PWD/output:/app/output" \
  penguins-etl
```
- `data/` is mounted **read-only** at `/app/data`; the pipeline reads `/app/data/penguins.csv`.
- `output/` is mounted at `/app/output`; results are written there and **stay in `./output/` on the host** after the container exits.
- `--user "$(id -u):$(id -g)"` makes the output files belong to you and avoids permission errors on Linux.
- To use a different input file inside `data/`, add arguments after the image name, for example:
  `penguins-etl --input /app/data/other.csv --output-dir /app/output`.

**3. Run all automated tests inside the container**
```bash
docker run --rm --entrypoint pytest penguins-etl -v
```
This prints PASSED or FAILED for each test and exits with a nonzero status if any test fails.

**Run the published image without building** (GitHub Container Registry)

The image is published as `ghcr.io/yeslekelsey/penguins-etl:0.2.0` for both
`linux/amd64` (Intel/AMD) and `linux/arm64` (Apple chip). From the repository root,
which provides the `data/` folder:
```bash
mkdir -p output
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$PWD/data:/app/data:ro" \
  -v "$PWD/output:/app/output" \
  ghcr.io/yeslekelsey/penguins-etl:0.2.0
```
Run the tests from the published image:
```bash
docker run --rm --entrypoint pytest ghcr.io/yeslekelsey/penguins-etl:0.2.0 -v
```
The registry's record of the image (digest and platforms) is saved in
[`docs/ghcr-image.txt`](docs/ghcr-image.txt). The image was built and pushed with:
```bash
docker buildx create --name multiarch --driver docker-container
docker buildx build --builder multiarch --platform linux/amd64,linux/arm64 \
  -t ghcr.io/yeslekelsey/penguins-etl:0.2.0 --push .
```

**Optional: run locally without Docker** (requires [uv](https://docs.astral.sh/uv/))
```bash
uv sync
uv run python -m penguins_etl.pipeline   # writes to ./output
uv run pytest -v
```

## Optional: also load into MongoDB Atlas

In addition to the CSV files, the pipeline can load both results into MongoDB
Atlas (database `penguins_etl`, collections `penguins_clean` and
`mass_by_species_island`). It does this only when the credentials below are set;
without them it logs `MONGODB_ATLAS_URL not set: skipping the MongoDB load` and
writes only the CSV files. Each run **replaces** the two collections, so running
the pipeline again does not create duplicates.

**Configuration.** Credentials are read only from environment variables
(`src/penguins_etl/load_db.py`); they are never stored in the code or the image.

| Variable | Example |
|---|---|
| `MONGODB_ATLAS_URL` | `mongodb+srv://cluster0.xxxxx.mongodb.net` (no user or password in it) |
| `MONGODB_ATLAS_USER` | your Atlas database user |
| `MONGODB_ATLAS_PWD` | that user's password |

Your Atlas cluster's IP access list must allow your computer's IP address.

**Option A: from a `.env` file.** Copy the template and fill in your values
(`.env` is listed in `.gitignore` and `.dockerignore`, so it is never committed or copied into the image):
```bash
cp .env.example .env
mkdir -p output
docker run --rm --user "$(id -u):$(id -g)" --env-file .env \
  -v "$PWD/data:/app/data:ro" -v "$PWD/output:/app/output" \
  penguins-etl
```

**Option B: from variables already set in your shell** (for example in `~/.zshrc`, as in Lab 05).
`-e NAME` without a value passes the variable through from your shell:
```bash
docker run --rm --user "$(id -u):$(id -g)" \
  -e MONGODB_ATLAS_URL -e MONGODB_ATLAS_USER -e MONGODB_ATLAS_PWD \
  -v "$PWD/data:/app/data:ro" -v "$PWD/output:/app/output" \
  penguins-etl
```

**Evidence of a run with MongoDB.** [`docs/run_metrics_with_mongodb.json`](docs/run_metrics_with_mongodb.json)
shows `"mongodb_documents_written": {"penguins_clean": 342, "mass_by_species_island": 5}`, and
[`docs/mongodb-check.txt`](docs/mongodb-check.txt) shows the two collections read
back from Atlas by a separate query, with the same 5 summary rows as `expected/mass_by_species_island.csv`.

## Output

After a run, `./output/` contains:

| File | Contents |
|---|---|
| `mass_by_species_island.csv` | One row per species and island: `penguin_count`, `avg_body_mass_kg` (2 decimals) |
| `penguins_clean.csv` | The 342 valid penguins with the original columns plus `body_mass_kg` |
| `run_metrics.json` | Rows read, duplicates removed, rows rejected, rows written, and elapsed time |

**Expected result** (copies of both CSVs are in [`expected/`](expected/)):

`output/mass_by_species_island.csv`
```
species,island,penguin_count,avg_body_mass_kg
Adelie,Biscoe,44,3.71
Adelie,Dream,56,3.69
Adelie,Torgersen,51,3.71
Chinstrap,Dream,68,3.73
Gentoo,Biscoe,123,5.08
```

Console output and `output/run_metrics.json` for a run without MongoDB credentials (`elapsed_seconds` varies):
```json
{
  "input_file": "/app/data/penguins.csv",
  "rows_read": 344,
  "duplicates_removed": 0,
  "rows_rejected": 2,
  "rows_written": 342,
  "summary_rows_written": 5,
  "mongodb_documents_written": {},
  "elapsed_seconds": 0.014
}
```
Two penguins (one Adelie from Torgersen and one Gentoo from Biscoe) have no
measurements and are rejected. Nine kept penguins with no recorded sex are labeled `unknown`.

## Tests

15 tests: `tests/test_pipeline.py` holds 10 tests that use a fixed 7-row input,
`tests/fixtures/sample.csv`. The input includes a duplicate, a missing sex, a
missing body mass, and a non-numeric body mass (`heavy`).

| Required case | Tests |
|---|---|
| Extraction | 7 rows with all 8 columns; a missing file and a missing column each raise a clear error |
| Transformation | 3750 g becomes 3.75 kg; the duplicate is removed (4 rows kept); averages are Adelie 3.80 kg and Gentoo 5.10 kg |
| Invalid or missing data | A missing, text, or negative body mass is rejected; a missing sex becomes `unknown` |
| Loading | The saved CSV has the expected columns and values, and missing folders are created |
| Complete pipeline | Extract through load on the sample matches `tests/fixtures/expected_summary.csv`; metrics show 7 read, 1 duplicate, 2 rejected, 4 written |

`tests/test_load_db.py` holds 5 tests for the optional MongoDB load. They use a
fake client, so they need no network or credentials: settings are read from
environment variables, a missing password raises a clear error, missing values
become `None`, and running the load twice replaces the documents instead of duplicating them.

## Project structure

```
├── Dockerfile
├── pyproject.toml, uv.lock    dependencies (pandas, pymongo; pytest for tests)
├── .env.example               template for the optional MongoDB credentials
├── src/penguins_etl/          extract.py, transform.py, load.py, load_db.py, pipeline.py
├── data/penguins.csv          sample input
├── expected/                  expected output for the sample input
├── tests/                     test_pipeline.py, test_load_db.py, fixtures/
├── assets/                    architecture.png and make_diagram.py (draws it)
├── docs/                      GHCR image record and MongoDB run evidence
└── output/                    created at run time (not committed)
```

## Credits

- **Data:** Horst AM, Hill AP, Gorman KB (2020). *palmerpenguins: Palmer Archipelago (Antarctica) penguin data.* R package version 0.1.0. <https://allisonhorst.github.io/palmerpenguins/>. Data originally collected by Dr. Kristen Gorman and the Palmer Station Long Term Ecological Research Program: Gorman KB, Williams TD, Fraser WR (2014), *PLoS ONE* 9(3): e90081.
- **Tools:** Python, pandas, pymongo, pytest, uv, Docker, and MongoDB Atlas. The Dockerfile pattern follows DS 2022 Lab 09.
- **Code:** written by Kelsey McIntyre with help from Claude Code (Anthropic), as the course assignment requires.

## License

The code is released under the MIT License (see [LICENSE](LICENSE)). The data is CC0.
