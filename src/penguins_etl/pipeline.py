"""Run the full ETL pipeline: extract -> transform -> load.

Results are always written as CSV files. If MongoDB Atlas credentials are set
in the environment (see load_db.py), they are also loaded into MongoDB.

Usage:
    python -m penguins_etl.pipeline [--input data/penguins.csv] [--output-dir output]
"""

import argparse
import json
import logging
import time
from pathlib import Path

from penguins_etl.extract import extract
from penguins_etl.load import load
from penguins_etl.load_db import DATABASE, connect, get_mongo_settings, load_to_mongodb
from penguins_etl.transform import transform

CLEAN_FILENAME = "penguins_clean.csv"
SUMMARY_FILENAME = "mass_by_species_island.csv"
METRICS_FILENAME = "run_metrics.json"

logger = logging.getLogger("penguins_etl")


def run_pipeline(input_path: str | Path, output_dir: str | Path, mongo_settings: dict | None = None) -> dict:
    """Extract, transform, and load; return run metrics.

    Writes three files to ``output_dir``: the cleaned rows, the summary, and
    the run metrics as JSON. If ``mongo_settings`` is given, the cleaned rows
    and the summary are also loaded into MongoDB.
    """
    start = time.perf_counter()
    output_dir = Path(output_dir)

    raw = extract(input_path)
    logger.info("Extracted %d rows from %s", len(raw), input_path)

    result = transform(raw)
    logger.info(
        "Transformed: %d duplicates removed, %d rows rejected, %d rows kept",
        result.duplicates_removed,
        result.rows_rejected,
        len(result.clean),
    )

    load(result.clean, output_dir / CLEAN_FILENAME)
    load(result.summary, output_dir / SUMMARY_FILENAME)

    db_written = {}
    if mongo_settings:
        tables = {
            Path(CLEAN_FILENAME).stem: result.clean,
            Path(SUMMARY_FILENAME).stem: result.summary,
        }
        with connect(mongo_settings) as client:
            db_written = load_to_mongodb(tables, client)
        logger.info("Loaded %s documents into MongoDB database %s", db_written, DATABASE)
    else:
        logger.info("MONGODB_ATLAS_URL not set: skipping the MongoDB load")

    metrics = {
        "input_file": str(input_path),
        "rows_read": len(raw),
        "duplicates_removed": result.duplicates_removed,
        "rows_rejected": result.rows_rejected,
        "rows_written": len(result.clean),
        "summary_rows_written": len(result.summary),
        "mongodb_documents_written": db_written,
        "elapsed_seconds": round(time.perf_counter() - start, 4),
    }
    (output_dir / METRICS_FILENAME).write_text(json.dumps(metrics, indent=2) + "\n")
    logger.info("Loaded outputs to %s/", output_dir)
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Palmer Penguins ETL pipeline")
    parser.add_argument("--input", default="data/penguins.csv", help="input CSV path")
    parser.add_argument("--output-dir", default="output", help="directory for output files")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    metrics = run_pipeline(args.input, args.output_dir, mongo_settings=get_mongo_settings())
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
