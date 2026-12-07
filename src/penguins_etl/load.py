"""Load stage: save DataFrames as CSV files in the output directory."""

from pathlib import Path

import pandas as pd


def load(df: pd.DataFrame, path: str | Path) -> Path:
    """Write ``df`` to ``path`` as CSV (no index column) and return the path.

    The parent directory is created if it does not exist. In Docker this
    directory is mounted from the host, so the file persists after the
    container exits.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return path
