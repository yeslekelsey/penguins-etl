"""Transform stage: clean the raw penguin records and summarize body mass.

Each step is a small function so it can be tested on its own. ``transform``
runs them in order and returns the cleaned rows, the summary, and the number
of rejected rows.
"""

from dataclasses import dataclass

import pandas as pd

MEASUREMENT_COLUMNS = ["bill_length_mm", "bill_depth_mm", "flipper_length_mm", "body_mass_g"]
INTEGER_COLUMNS = ["flipper_length_mm", "body_mass_g", "year"]
REQUIRED_VALUES = ["species", "island", "body_mass_g"]
UNKNOWN_SEX = "unknown"


@dataclass
class TransformResult:
    """Output of the transform stage."""

    clean: pd.DataFrame  # one row per valid penguin, with body_mass_kg added
    summary: pd.DataFrame  # one row per (species, island)
    rows_rejected: int  # rows dropped because a required value was missing or invalid
    duplicates_removed: int  # exact duplicate rows dropped


def fix_types(df: pd.DataFrame) -> pd.DataFrame:
    """Convert measurements to numbers and whole-number columns to nullable integers.

    Non-numeric text in a measurement column (for example ``"heavy"``) becomes
    missing instead of crashing the pipeline; ``reject_missing`` then handles it.
    Text columns are stripped of surrounding whitespace.
    """
    df = df.copy()
    for col in MEASUREMENT_COLUMNS + ["year"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    for col in INTEGER_COLUMNS:
        df[col] = df[col].round().astype("Int64")
    for col in ["species", "island", "sex"]:
        df[col] = df[col].str.strip()
    return df


def remove_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    """Drop rows that are exact copies of an earlier row."""
    return df.drop_duplicates().reset_index(drop=True)


def reject_missing(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split rows into (kept, rejected).

    A row is rejected if species, island, or body_mass_g is missing, or if
    body_mass_g is not a positive number.
    """
    valid = df[REQUIRED_VALUES].notna().all(axis=1) & (df["body_mass_g"] > 0).fillna(False)
    return df[valid].reset_index(drop=True), df[~valid].reset_index(drop=True)


def fill_missing_sex(df: pd.DataFrame) -> pd.DataFrame:
    """Replace a missing sex with ``"unknown"`` so the row's measurements are kept."""
    df = df.copy()
    df["sex"] = df["sex"].fillna(UNKNOWN_SEX)
    return df


def add_body_mass_kg(df: pd.DataFrame) -> pd.DataFrame:
    """Add ``body_mass_kg`` = ``body_mass_g`` / 1000, rounded to 3 decimals."""
    df = df.copy()
    df["body_mass_kg"] = (df["body_mass_g"].astype(float) / 1000).round(3)
    return df


def summarize_by_species_island(df: pd.DataFrame) -> pd.DataFrame:
    """Return penguin count and average body mass (kg) for each species and island."""
    return (
        df.groupby(["species", "island"], as_index=False)
        .agg(
            penguin_count=("body_mass_kg", "size"),
            avg_body_mass_kg=("body_mass_kg", "mean"),
        )
        .round({"avg_body_mass_kg": 2})
        .sort_values(["species", "island"])
        .reset_index(drop=True)
    )


def transform(raw: pd.DataFrame) -> TransformResult:
    """Run every transformation step in order."""
    typed = fix_types(raw)
    deduped = remove_duplicates(typed)
    kept, rejected = reject_missing(deduped)
    clean = add_body_mass_kg(fill_missing_sex(kept))
    return TransformResult(
        clean=clean,
        summary=summarize_by_species_island(clean),
        rows_rejected=len(rejected),
        duplicates_removed=len(typed) - len(deduped),
    )
