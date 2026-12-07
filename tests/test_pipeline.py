"""Automated tests for the penguins ETL pipeline.

Most tests use tests/fixtures/sample.csv, a fixed 7-row input:

    row 1  Adelie/Torgersen 3750 g  male      -> kept, 3.75 kg
    row 2  Adelie/Torgersen 3850 g  female    -> kept
    row 3  exact copy of row 2                -> removed as a duplicate
    row 4  Gentoo/Biscoe    4500 g  sex NA    -> kept, sex filled with "unknown"
    row 5  Gentoo/Biscoe    5700 g  male      -> kept
    row 6  Adelie/Torgersen mass NA           -> rejected (missing value)
    row 7  Chinstrap/Dream  mass "heavy"      -> rejected (invalid value)

Expected result: 7 rows read, 1 duplicate removed, 2 rejected, 4 written.
Summary: Adelie/Torgersen avg (3.75 + 3.85) / 2 = 3.80 kg;
         Gentoo/Biscoe    avg (4.50 + 5.70) / 2 = 5.10 kg.

Run with:  pytest -v
"""

import json
from pathlib import Path

import pandas as pd
import pytest

from penguins_etl.extract import REQUIRED_COLUMNS, extract
from penguins_etl.load import load
from penguins_etl.pipeline import CLEAN_FILENAME, METRICS_FILENAME, SUMMARY_FILENAME, run_pipeline
from penguins_etl.transform import add_body_mass_kg, fix_types, reject_missing, transform

FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE_CSV = FIXTURES / "sample.csv"
EXPECTED_SUMMARY_CSV = FIXTURES / "expected_summary.csv"


# ---------- 1. Extraction ----------

def test_extract_sample_returns_7_rows_with_all_columns():
    df = extract(SAMPLE_CSV)
    assert len(df) == 7
    assert list(df.columns) == REQUIRED_COLUMNS
    assert df.loc[0, "species"] == "Adelie"
    assert df.loc[0, "island"] == "Torgersen"


def test_extract_missing_file_raises_clear_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="Input file not found"):
        extract(tmp_path / "does_not_exist.csv")


def test_extract_file_without_body_mass_column_raises(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("species,island\nAdelie,Dream\n")
    with pytest.raises(ValueError, match="body_mass_g"):
        extract(bad)


# ---------- 2. Transformation ----------

def test_transform_converts_3750_grams_to_3_75_kg():
    df = pd.DataFrame({"body_mass_g": pd.array([3750, 5700], dtype="Int64")})
    assert add_body_mass_kg(df)["body_mass_kg"].tolist() == [3.75, 5.7]


def test_transform_sample_removes_duplicate_and_keeps_4_rows():
    result = transform(extract(SAMPLE_CSV))
    assert result.duplicates_removed == 1
    assert len(result.clean) == 4
    assert result.clean["body_mass_g"].tolist() == [3750, 3850, 4500, 5700]
    assert str(result.clean["body_mass_g"].dtype) == "Int64"


def test_transform_sample_summary_has_correct_averages():
    summary = transform(extract(SAMPLE_CSV)).summary
    adelie = summary[(summary.species == "Adelie") & (summary.island == "Torgersen")].iloc[0]
    gentoo = summary[(summary.species == "Gentoo") & (summary.island == "Biscoe")].iloc[0]
    assert adelie.penguin_count == 2
    assert adelie.avg_body_mass_kg == pytest.approx(3.80)
    assert gentoo.penguin_count == 2
    assert gentoo.avg_body_mass_kg == pytest.approx(5.10)


# ---------- 3. Invalid or missing data ----------

def test_missing_or_non_numeric_body_mass_is_rejected():
    raw = pd.DataFrame(
        {
            "species": ["Adelie", "Adelie", "Chinstrap", "Gentoo"],
            "island": ["Dream", "Dream", "Dream", "Biscoe"],
            "bill_length_mm": [39.0, None, 46.5, 47.0],
            "bill_depth_mm": [18.0, None, 17.9, 15.0],
            "flipper_length_mm": [190, None, 192, 215],
            "body_mass_g": ["3700", None, "heavy", "-10"],  # valid, missing, text, negative
            "sex": ["male", None, "female", "male"],
            "year": [2008, 2008, 2008, 2008],
        }
    )
    kept, rejected = reject_missing(fix_types(raw))
    assert kept["body_mass_g"].tolist() == [3700]
    assert len(rejected) == 3


def test_missing_sex_is_filled_with_unknown_and_row_is_kept():
    result = transform(extract(SAMPLE_CSV))
    assert result.rows_rejected == 2
    gentoo_4500 = result.clean[result.clean.body_mass_g == 4500].iloc[0]
    assert gentoo_4500.sex == "unknown"


# ---------- 4. Loading ----------

def test_load_writes_csv_with_expected_fields_and_values(tmp_path):
    summary = pd.DataFrame(
        {"species": ["Gentoo"], "island": ["Biscoe"], "penguin_count": [2], "avg_body_mass_kg": [5.1]}
    )
    out = load(summary, tmp_path / "nested" / "summary.csv")  # folder does not exist yet
    saved = pd.read_csv(out)
    assert list(saved.columns) == ["species", "island", "penguin_count", "avg_body_mass_kg"]
    assert saved.iloc[0].tolist() == ["Gentoo", "Biscoe", 2, 5.1]


# ---------- 5. Complete pipeline ----------

def test_full_pipeline_on_sample_writes_expected_outputs(tmp_path):
    metrics = run_pipeline(SAMPLE_CSV, tmp_path)

    saved_summary = pd.read_csv(tmp_path / SUMMARY_FILENAME)
    expected_summary = pd.read_csv(EXPECTED_SUMMARY_CSV)
    pd.testing.assert_frame_equal(saved_summary, expected_summary)

    saved_clean = pd.read_csv(tmp_path / CLEAN_FILENAME)
    assert len(saved_clean) == 4
    assert "body_mass_kg" in saved_clean.columns

    assert metrics["rows_read"] == 7
    assert metrics["duplicates_removed"] == 1
    assert metrics["rows_rejected"] == 2
    assert metrics["rows_written"] == 4
    saved_metrics = json.loads((tmp_path / METRICS_FILENAME).read_text())
    assert saved_metrics["rows_written"] == 4
