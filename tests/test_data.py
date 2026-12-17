"""Data contract tests: catch a renamed column before it reaches training or production."""

import pandas as pd
import pytest

from src import schema
from src.train import train


def test_training_data_matches_schema():
    """The data file the pipeline will train on has every column the model needs."""
    schema.validate(pd.read_csv(train.DATA_FILE))


def test_drift_current_data_matches_schema_after_rename():
    """The professor's v2 drift dataset renamed monthly_charges to monthly_fee."""
    normalized = schema.validate(pd.read_csv("data/churn_v2.csv"))
    assert "monthly_charges" in normalized.columns
    assert "monthly_fee" not in normalized.columns


def test_missing_column_gives_a_clear_error():
    df = pd.DataFrame({"tenure_months": [1], "contract": ["one-year"]})
    with pytest.raises(schema.SchemaError, match="monthly_charges"):
        schema.validate(df)
