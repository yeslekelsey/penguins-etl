"""Optional load stage: copy the pipeline output into MongoDB Atlas.

Credentials are read only from environment variables, never from code:

    MONGODB_ATLAS_URL   connection string without user/password, e.g. mongodb+srv://cluster0.xxxxx.mongodb.net
    MONGODB_ATLAS_USER  database user
    MONGODB_ATLAS_PWD   database password

If MONGODB_ATLAS_URL is not set, the database step is skipped and the
pipeline still writes its CSV files.
"""

import json
import os

import pandas as pd
from pymongo import MongoClient

DATABASE = "penguins_etl"
ENV_VARS = ("MONGODB_ATLAS_URL", "MONGODB_ATLAS_USER", "MONGODB_ATLAS_PWD")


def get_mongo_settings(environ=os.environ) -> dict | None:
    """Return Atlas connection settings from the environment, or None if not configured.

    Raises:
        ValueError: if MONGODB_ATLAS_URL is set but the user or password is missing.
    """
    if not environ.get("MONGODB_ATLAS_URL"):
        return None
    missing = [name for name in ENV_VARS if not environ.get(name)]
    if missing:
        raise ValueError(f"MONGODB_ATLAS_URL is set but these variables are missing: {missing}")
    return {
        "url": environ["MONGODB_ATLAS_URL"],
        "user": environ["MONGODB_ATLAS_USER"],
        "password": environ["MONGODB_ATLAS_PWD"],
    }


def connect(settings: dict) -> MongoClient:
    """Open a client to Atlas; fail after 10 s instead of hanging if Atlas is unreachable."""
    return MongoClient(
        settings["url"],
        username=settings["user"],
        password=settings["password"],
        serverSelectionTimeoutMS=10000,
    )


def to_documents(df: pd.DataFrame) -> list[dict]:
    """Convert a DataFrame to MongoDB documents: one dict per row, missing values as None.

    Going through JSON turns pandas/numpy types (Int64, float64, NA) into plain
    Python values that MongoDB can store.
    """
    return json.loads(df.to_json(orient="records"))


def load_to_mongodb(tables: dict[str, pd.DataFrame], client, database: str = DATABASE) -> dict[str, int]:
    """Replace each collection in ``database`` with the rows of the matching DataFrame.

    ``tables`` maps collection name -> DataFrame. Existing documents are deleted
    first, so running the pipeline twice does not create duplicates.
    Returns the number of documents written per collection.
    """
    db = client[database]
    written = {}
    for name, df in tables.items():
        documents = to_documents(df)
        db[name].delete_many({})
        if documents:
            db[name].insert_many(documents)
        written[name] = len(documents)
    return written
