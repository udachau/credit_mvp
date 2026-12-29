import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from pydantic import ValidationError

from app.core.config import ROOT
from app.ml.loader import load_artifact, validate_artifact
from app.ml.predictor import CreditRiskPredictor
from app.ml.preprocessing import encode_categories, prepare_numeric
from app.schemas.prediction import PredictionRequest
from scripts.generate_feature_schema import DESTINATION, generate

CASES = json.loads((ROOT / "tests/fixtures/expected_predictions.json").read_bytes())
AMOUNT = "static_0__credamount_770A__value"
CATEGORY = "static_0__credtype_322L__value"


@pytest.mark.parametrize("case", CASES, ids=[f"case-{i}" for i in range(len(CASES))])
def test_regression(predictor: CreditRiskPredictor, case: dict[str, Any]) -> None:
    data = case.get("request") or json.loads((ROOT / case["file"]).read_bytes())
    features = PredictionRequest.model_validate(data).features
    actual = predictor.predict(features)
    assert actual.probability == pytest.approx(case["probability"], abs=1e-6)
    assert actual.missing_features == case["missing"]
    assert actual.fallback_categories_count == case["fallback"]
    assert actual.total_features == 349
    assert 0 <= actual.probability <= 1
    assert actual.inference_time_ms >= 0


def test_schema() -> None:
    assert generate() == DESTINATION.read_text(encoding="utf-8")


def test_key_order(sample: dict[str, Any], predictor: CreditRiskPredictor) -> None:
    before = PredictionRequest.model_validate(sample)
    sample["features"] = dict(reversed(list(sample["features"].items())))
    sample["application_id"] = 0
    after = PredictionRequest.model_validate(sample)
    assert (
        predictor.predict(before.features).probability
        == predictor.predict(after.features).probability
    )


@pytest.mark.parametrize("value", [-500.0, 0.0, 10000.0, None])
def test_amount(
    sample: dict[str, Any], predictor: CreditRiskPredictor, value: float | None
) -> None:
    a = predictor.artifact
    sample["features"][AMOUNT] = value
    numeric = prepare_numeric(PredictionRequest.model_validate(sample).features, a)
    i = a.numeric_columns.index(AMOUNT)
    transformed = np.sign(value) * np.log1p(abs(value)) if value is not None else a.medians[i]
    assert numeric[i] == pytest.approx(
        (transformed - a.scaler.mean_[i]) / a.scaler.scale_[i], abs=1e-5
    )


def test_fallback(sample: dict[str, Any], predictor: CreditRiskPredictor) -> None:
    a = predictor.artifact
    sample["features"][CATEGORY] = "UNKNOWN_CODE"
    sample["features"]["static_0__isbidproduct_1095L__value"] = "UNKNOWN_CODE"
    codes, count = encode_categories(PredictionRequest.model_validate(sample).features, a)
    assert count == 5
    assert -1 not in codes
    assert a.category_defaults[a.categorical_columns.index(CATEGORY)] in codes


@pytest.mark.parametrize(
    ("key", "value"),
    [
        (AMOUNT, "1"),
        (AMOUNT, True),
        (AMOUNT, float("inf")),
        (AMOUNT, float("nan")),
        (CATEGORY, True),
        (CATEGORY, ""),
        (CATEGORY, "  "),
        ("target", 1),
        ("case_id", 0),
        ("MONTH", 2),
    ],
)
def test_invalid_value(sample: dict[str, Any], key: str, value: object) -> None:
    sample["features"][key] = value
    with pytest.raises(ValidationError):
        PredictionRequest.model_validate(sample)


def test_checksum(tmp_path: Path) -> None:
    path = tmp_path / "bad.joblib"
    path.write_bytes(b"invalid")
    with pytest.raises(ValueError, match="сумма"):
        load_artifact(path, ROOT / "artifacts/metadata.json")


def test_dimensions(predictor: CreditRiskPredictor) -> None:
    with pytest.raises(ValueError):
        validate_artifact(replace(predictor.artifact, offset=np.zeros(3, dtype=np.float32)))


def test_all_categorical_fields_reject_marker(
    sample: dict[str, Any], predictor: CreditRiskPredictor
) -> None:
    categories = predictor.artifact.categorical_columns
    sample["features"].update(dict.fromkeys(categories, "__MISSING__"))
    with pytest.raises(ValidationError) as error:
        PredictionRequest.model_validate(sample)
    assert {e["loc"] for e in error.value.errors()} == {("features", key) for key in categories}
