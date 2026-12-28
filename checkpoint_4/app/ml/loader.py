import hashlib
import io
from pathlib import Path

import joblib
import numpy as np

from app.ml.artifact import ModelArtifact
from app.schemas.features import ApplicationFeatures
from app.schemas.system import Metadata, ModelInfo


def load_artifact(path: Path, metadata_path: Path) -> ModelArtifact:
    metadata = Metadata.model_validate_json(metadata_path.read_bytes())
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != metadata.sha256:
        raise ValueError("Контрольная сумма модели не совпадает")
    data = joblib.load(io.BytesIO(payload))
    columns = data["feature_columns"]
    fields = ApplicationFeatures.model_fields
    if metadata.model_version != data["model_version"] or list(fields) != columns:
        raise ValueError("Артефакт не соответствует схеме API")
    numeric = tuple(data["numeric_columns"])
    categories = tuple(data["categorical_columns"])
    if set(numeric) | set(categories) != set(columns) or len(numeric) + len(categories) != len(
        columns
    ):
        raise ValueError("Неверное разбиение признаков")
    info = ModelInfo(
        version=data["model_version"],
        feature_count=len(columns),
        numeric_features=len(numeric),
        categorical_features=len(categories),
        pca_components=data["pca_components"],
        training_rows=data["training_rows"],
        train_before=data["train_before"],
    )
    artifact = ModelArtifact(
        info=info,
        evaluation=metadata.evaluation,
        numeric_columns=numeric,
        categorical_columns=categories,
        amount_indices=np.array([numeric.index(c) for c in data["amount_columns"]], dtype=np.intp),
        medians=data["medians"],
        scaler=data["scaler"],
        category_maps=tuple(data["category_maps"]),
        category_defaults=tuple(data["category_defaults"]),
        one_hot_width=data["one_hot_width"],
        directions=data["directions"],
        offset=data["offset"],
        coefficients=data["coefficients"],
        intercept=data["intercept"],
    )
    validate_artifact(artifact)
    return artifact


def validate_artifact(a: ModelArtifact) -> None:
    width = len(a.numeric_columns)
    n = a.info.pca_components
    arrays = (
        (a.directions, (width + a.one_hot_width, n)),
        (a.offset, (n,)),
        (a.coefficients, (n,)),
        (a.medians, (width,)),
        (a.scaler.mean_, (width,)),
        (a.scaler.scale_, (width,)),
    )
    for array, shape in arrays:
        if array.shape != shape or not np.isfinite(array).all():
            raise ValueError("Некорректные параметры модели")
        array.flags.writeable = False
    if (
        a.scaler.n_features_in_ != width
        or np.any(a.scaler.scale_ <= 0)
        or not np.isfinite(a.intercept)
    ):
        raise ValueError("Неверные параметры стандартизации или регрессии")
    if not len(a.category_maps) == len(a.category_defaults) == len(a.categorical_columns):
        raise ValueError("Неверное число словарей категорий")
    for mapping, default in zip(a.category_maps, a.category_defaults, strict=True):
        if not -1 <= default < a.one_hot_width or any(
            not 0 <= v < a.one_hot_width for v in mapping.values()
        ):
            raise ValueError("Индекс категории вне диапазона")
