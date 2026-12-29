import numpy as np

from app.core.constants import MISSING_CATEGORY
from app.ml.artifact import ModelArtifact, Vector
from app.schemas.features import ApplicationFeatures


def prepare_numeric(features: ApplicationFeatures, a: ModelArtifact) -> Vector:
    values = np.array([getattr(features, k) for k in a.numeric_columns], dtype=np.float32)
    amounts = values[a.amount_indices]
    values[a.amount_indices] = np.sign(amounts) * np.log1p(np.abs(amounts))
    np.copyto(values, a.medians, where=np.isnan(values))
    return a.scaler.transform(values.reshape(1, -1)).reshape(-1)


def encode_categories(features: ApplicationFeatures, a: ModelArtifact) -> tuple[list[int], int]:
    indices = []
    fallback = 0
    for name, mapping, default in zip(
        a.categorical_columns, a.category_maps, a.category_defaults, strict=True
    ):
        value: str | None = getattr(features, name)
        key = MISSING_CATEGORY if value is None else value
        if value is not None and key not in mapping:
            fallback += 1
        index = mapping.get(key, default)
        if index >= 0:
            indices.append(index)
    return indices, fallback
