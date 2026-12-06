"""Cross-dialect SQLAlchemy column types for PostgreSQL + pgvector and SQLite testing."""

from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, TypeDecorator
from sqlalchemy.dialects.postgresql import JSONB


class PortableJSONB(TypeDecorator[Any]):
    """Uses PostgreSQL JSONB in production and standard JSON on SQLite."""

    impl = JSON(none_as_null=True)
    cache_ok = True

    def load_dialect_impl(self, dialect: Any) -> Any:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(JSONB(none_as_null=True))
        return dialect.type_descriptor(JSON(none_as_null=True))


class PortableVector(TypeDecorator[list[float] | None]):
    """Uses pgvector Vector(dim) on PostgreSQL and JSON float list on SQLite."""

    impl = JSON(none_as_null=True)
    cache_ok = True

    def __init__(self, dimensions: int = 768) -> None:
        super().__init__()
        self.dimensions = dimensions

    def load_dialect_impl(self, dialect: Any) -> Any:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Vector(self.dimensions))
        return dialect.type_descriptor(JSON(none_as_null=True))

    def process_bind_param(
        self, value: list[float] | None, dialect: Any
    ) -> list[float] | None:
        if value is None:
            return None
        if len(value) != self.dimensions:
            raise ValueError(
                f"Expected vector of dimension {self.dimensions}, got {len(value)}"
            )
        return [float(x) for x in value]

    def process_result_value(
        self, value: Any, dialect: Any
    ) -> list[float] | None:
        if value is None:
            return None
        return [float(x) for x in value]
