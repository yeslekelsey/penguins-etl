"""Extract stage: read the raw penguins CSV into a DataFrame."""

from pathlib import Path

import pandas as pd

# Columns the rest of the pipeline relies on. Extraction fails fast if any are absent.
REQUIRED_COLUMNS = [
    "species",
    "island",
    "bill_length_mm",
    "bill_depth_mm",
    "flipper_length_mm",
    "body_mass_g",
    "sex",
    "year",
]


def extract(path: str | Path) -> pd.DataFrame:
    """Read the penguins CSV at ``path`` and return it as a DataFrame.

    The literal text ``NA`` (and empty cells) are read as missing values.

    Raises:
        FileNotFoundError: if ``path`` does not exist.
        ValueError: if any required column is missing from the file.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {path}")

    df = pd.read_csv(path, na_values=["NA", ""], keep_default_na=False)

    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Input file {path} is missing required columns: {missing}")

    return df[REQUIRED_COLUMNS]
