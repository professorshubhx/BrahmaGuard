"""Strict canonical input models. Invalid field values remain evidence for comparison."""
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Label = Annotated[str, Field(pattern=r"\S", max_length=160)]
Kind = Literal["string", "integer", "number", "boolean"]
Digest = Annotated[str, Field(pattern="^[a-f0-9]{64}$")]


class StrictModel(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False,
                              hide_input_in_errors=True)


class Versioned(StrictModel):
    schema_version: Annotated[int, Field(alias="schema", ge=1, le=1)]


class Fixture(StrictModel):
    id: Label
    source: Label


class Manifest(Versioned):
    dataset_sha256: Digest
    fixtures: list[Fixture] = Field(min_length=1, max_length=10000)

    @model_validator(mode="after")
    def unique_ids(self) -> Self:
        if len({f.id for f in self.fixtures}) != len(self.fixtures):
            raise ValueError("Duplicate fixture ID")
        return self


class Source(StrictModel):
    owner: Label
    required: dict[Label, Kind] = Field(min_length=1)
    optional: dict[Label, Kind] = Field(default_factory=dict)

    @model_validator(mode="after")
    def disjoint(self) -> Self:
        if self.required.keys() & self.optional.keys():
            raise ValueError("Overlapping field declarations")
        return self


class Contract(Versioned):
    sources: dict[Label, Source] = Field(min_length=1)


class Metadata(Versioned):
    product: Label
    build: Label
    configuration: Label
    mapping: Label
    dataset_sha256: Digest
    capture: Label
    space: Label


class Result(StrictModel):
    id: Label
    status: Literal["parsed", "unparsed", "unavailable"]
    fields: dict[Label, str | int | float | bool | None]

    @model_validator(mode="after")
    def check_status(self) -> Self:
        if self.status != "parsed" and self.fields:
            raise ValueError("Only parsed rows can contain fields")
        return self
