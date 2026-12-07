"""Tests for the optional MongoDB load (load_db.py).

These tests never connect to Atlas. ``FakeClient`` stands in for
``pymongo.MongoClient`` and records what would be written, so the tests run
offline and without credentials.
"""

import pandas as pd
import pytest

from penguins_etl.extract import extract
from penguins_etl.load_db import get_mongo_settings, load_to_mongodb, to_documents
from penguins_etl.transform import transform
from test_pipeline import SAMPLE_CSV


class FakeCollection:
    def __init__(self):
        self.documents = []

    def delete_many(self, query):
        assert query == {}
        self.documents = []

    def insert_many(self, documents):
        self.documents.extend(documents)


class FakeClient:
    """Mimics client[database][collection] from pymongo."""

    def __init__(self):
        self.databases = {}

    def __getitem__(self, name):
        return self.databases.setdefault(name, _FakeDatabase())


class _FakeDatabase(dict):
    def __getitem__(self, name):
        return self.setdefault(name, FakeCollection())


def test_mongo_settings_none_when_url_not_set():
    assert get_mongo_settings({}) is None


def test_mongo_settings_missing_password_raises_clear_error():
    env = {"MONGODB_ATLAS_URL": "mongodb+srv://cluster.example.net", "MONGODB_ATLAS_USER": "me"}
    with pytest.raises(ValueError, match="MONGODB_ATLAS_PWD"):
        get_mongo_settings(env)


def test_mongo_settings_read_from_environment():
    env = {"MONGODB_ATLAS_URL": "mongodb+srv://c.example.net", "MONGODB_ATLAS_USER": "me", "MONGODB_ATLAS_PWD": "pw"}
    assert get_mongo_settings(env) == {"url": "mongodb+srv://c.example.net", "user": "me", "password": "pw"}


def test_to_documents_converts_missing_values_to_none_and_plain_numbers():
    df = pd.DataFrame({"species": ["Adelie", None], "body_mass_g": pd.array([3750, pd.NA], dtype="Int64")})
    assert to_documents(df) == [
        {"species": "Adelie", "body_mass_g": 3750},
        {"species": None, "body_mass_g": None},
    ]


def test_load_to_mongodb_writes_summary_and_replaces_old_documents():
    summary = transform(extract(SAMPLE_CSV)).summary
    client = FakeClient()

    load_to_mongodb({"mass_by_species_island": summary}, client, database="test_db")
    written = load_to_mongodb({"mass_by_species_island": summary}, client, database="test_db")  # run twice

    documents = client["test_db"]["mass_by_species_island"].documents
    assert written == {"mass_by_species_island": 2}
    assert len(documents) == 2  # second run replaced, did not duplicate
    assert documents[0] == {"species": "Adelie", "island": "Torgersen", "penguin_count": 2, "avg_body_mass_kg": 3.8}
