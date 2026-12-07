# Palmer Penguins ETL Pipeline

A containerized ETL (extract, transform, load) pipeline for DS 2022 Data Project 1.
It reads the Palmer Penguins CSV, cleans it, converts body mass from grams to
kilograms, and saves the **average body mass by species and island**, along with
the cleaned rows and run metrics. Everything runs inside one Docker container,
and the results are written to a folder mounted from the host, so they remain
after the container exits.

## Architecture

![Architecture diagram](assets/architecture.png)

| Stage | Module | What it does |
|---|---|---|
| Extract | `src/penguins_etl/extract.py` | Reads the CSV with pandas, treats `NA` as missing, and checks that all 8 required columns are present. |
| Transform | `src/penguins_etl/transform.py` | 1. fixes data types (numbers; nullable integers for grams, flipper length, year) 2. removes duplicate rows 3. **rejects** rows whose species, island, or body mass is missing or whose body mass is not a positive number 4. fills a missing `sex` with `"unknown"` 5. adds `body_mass_kg` = `body_mass_g` / 1000 6. averages mass and counts penguins for each species and island |
| Load | `src/penguins_etl/load.py` | Writes each result to CSV in the output folder, creating the folder if it does not exist. |
| Orchestration | `src/penguins_etl/pipeline.py` | Runs the three stages in order, logs progress, and writes `run_metrics.json`. |

## Data source

- **File:** `data/penguins.csv`: 344 penguins, 8 columns (`species, island, bill_length_mm, bill_depth_mm, flipper_length_mm, body_mass_g, sex, year`). Missing values are written as `NA`.
- **Downloaded from:** <https://raw.githubusercontent.com/allisonhorst/palmerpenguins/main/inst/extdata/penguins.csv>
- **Dataset page:** <https://allisonhorst.github.io/palmerpenguins/>
- **License:** CC0 1.0 (public domain).

The sample is committed to this repository, so the pipeline needs no network access or accounts.

## Requirements

Only [Docker](https://docs.docker.com/get-docker/) is needed. No configuration or
environment variables are required, so there is no `.env.example`.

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

The image is published as `ghcr.io/yeslekelsey/penguins-etl:0.1.0` for both
`linux/amd64` (Intel/AMD) and `linux/arm64` (Apple chip). From the repository root,
which provides the `data/` folder:
```bash
mkdir -p output
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$PWD/data:/app/data:ro" \
  -v "$PWD/output:/app/output" \
  ghcr.io/yeslekelsey/penguins-etl:0.1.0
```
Run the tests from the published image:
```bash
docker run --rm --entrypoint pytest ghcr.io/yeslekelsey/penguins-etl:0.1.0 -v
```
The registry's record of the image (digest and platforms) is saved in
[`docs/ghcr-image.txt`](docs/ghcr-image.txt). The image was built and pushed with:
```bash
docker buildx create --name multiarch --driver docker-container
docker buildx build --builder multiarch --platform linux/amd64,linux/arm64 \
  -t ghcr.io/yeslekelsey/penguins-etl:0.1.0 --push .
```

**Optional: run locally without Docker** (requires [uv](https://docs.astral.sh/uv/))
```bash
uv sync
uv run python -m penguins_etl.pipeline   # writes to ./output
uv run pytest -v
```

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

Console output and `output/run_metrics.json` (`elapsed_seconds` varies):
```json
{
  "input_file": "/app/data/penguins.csv",
  "rows_read": 344,
  "duplicates_removed": 0,
  "rows_rejected": 2,
  "rows_written": 342,
  "summary_rows_written": 5,
  "elapsed_seconds": 0.014
}
```
Two penguins (one Adelie from Torgersen and one Gentoo from Biscoe) have no
measurements and are rejected. Nine kept penguins with no recorded sex are labeled `unknown`.

## Tests

`tests/test_pipeline.py` holds 10 tests that use a fixed 7-row input,
`tests/fixtures/sample.csv`. The input includes a duplicate, a missing sex, a
missing body mass, and a non-numeric body mass (`heavy`).

| Required case | Tests |
|---|---|
| Extraction | 7 rows with all 8 columns; a missing file and a missing column each raise a clear error |
| Transformation | 3750 g becomes 3.75 kg; the duplicate is removed (4 rows kept); averages are Adelie 3.80 kg and Gentoo 5.10 kg |
| Invalid or missing data | A missing, text, or negative body mass is rejected; a missing sex becomes `unknown` |
| Loading | The saved CSV has the expected columns and values, and missing folders are created |
| Complete pipeline | Extract through load on the sample matches `tests/fixtures/expected_summary.csv`; metrics show 7 read, 1 duplicate, 2 rejected, 4 written |

## Project structure

```
├── Dockerfile
├── pyproject.toml, uv.lock    dependencies (pandas; pytest for tests)
├── src/penguins_etl/          extract.py, transform.py, load.py, pipeline.py
├── data/penguins.csv          sample input
├── expected/                  expected output for the sample input
├── tests/                     test_pipeline.py and fixtures/
├── assets/                    architecture.png and make_diagram.py (draws it)
├── docs/ghcr-image.txt        published image digest and platforms
└── output/                    created at run time (not committed)
```

## Credits

- **Data:** Horst AM, Hill AP, Gorman KB (2020). *palmerpenguins: Palmer Archipelago (Antarctica) penguin data.* R package version 0.1.0. <https://allisonhorst.github.io/palmerpenguins/>. Data originally collected by Dr. Kristen Gorman and the Palmer Station Long Term Ecological Research Program: Gorman KB, Williams TD, Fraser WR (2014), *PLoS ONE* 9(3): e90081.
- **Tools:** Python, pandas, pytest, uv, and Docker. The Dockerfile pattern follows DS 2022 Lab 09.
- **Code:** written by Kelsey McIntyre with help from Claude Code (Anthropic), as the course assignment requires.

## License

The code is released under the MIT License (see [LICENSE](LICENSE)). The data is CC0.
