import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "artifacts/working_aggregate_features.csv"
DESTINATION = ROOT / "app/schemas/features.py"
EXCLUDED = {"recorddate_4527225D", "responsedate_4527233D"}
HEADER = """from typing import Annotated, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.core.constants import MISSING_CATEGORY


def validate_category(value: str) -> str:
    if value.strip() == MISSING_CATEGORY:
        raise ValueError("Используйте null для отсутствующего значения")
    return value


Number = Annotated[float, Field(ge=-3.4028234e38, le=3.4028234e38, allow_inf_nan=False)]
Category = Annotated[
    str, Field(min_length=1, max_length=512, pattern=r"\\S"), AfterValidator(validate_category)
]


class ApplicationFeatures(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)

"""
FOOTER = """
    @model_validator(mode="after")
    def validate_nonempty(self) -> Self:
        if all(value is None for value in self.__dict__.values()):
            raise ValueError("Все признаки пусты")
        return self
"""


def generate() -> str:
    fields: dict[str, str] = {}
    with SOURCE.open(encoding="utf-8-sig") as source:
        for row in csv.DictReader(source):
            if row["feature"] in EXCLUDED:
                continue
            name = row["column"]
            kind = row["semantic_type"]
            if name in fields or not name.isidentifier():
                raise ValueError(name)
            numeric = kind.startswith("numeric_") or kind == "date"
            fields[name] = "Number" if numeric else "Category"
    lines = [f"    {name}: {kind} | None\n" for name, kind in fields.items()]
    return HEADER + "".join(lines) + FOOTER


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    schema = generate()
    if parser.parse_args().check:
        if DESTINATION.read_text(encoding="utf-8") != schema:
            raise SystemExit("Схема признаков устарела")
    else:
        DESTINATION.write_text(schema, encoding="utf-8")


if __name__ == "__main__":
    main()
