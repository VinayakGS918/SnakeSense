from typing import Any

from sqlalchemy import Text, TypeDecorator
from sqlalchemy.engine import Dialect
from sqlalchemy.types import UserDefinedType


class _PostGISGeographyPoint(UserDefinedType):
    """PostGIS GEOGRAPHY(POINT, 4326) column type without hard import failure."""

    cache_ok = True

    def get_col_spec(self, **kw: Any) -> str:
        return "GEOGRAPHY(POINT, 4326)"

    def bind_expression(self, bindvalue: Any) -> Any:
        from sqlalchemy import func

        return func.ST_GeogFromText(bindvalue)

    def column_expression(self, col: Any) -> Any:
        from sqlalchemy import func

        return func.ST_AsText(col)


class GeoPoint(TypeDecorator):
    """Cross-dialect geographic point (lon, lat) stored as PostGIS Geography(POINT, 4326) in PostgreSQL and WKT text in SQLite."""

    impl = Text
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect) -> Any:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(_PostGISGeographyPoint())
        return dialect.type_descriptor(Text())

    def process_bind_param(
        self, value: tuple[float, float] | str | None, dialect: Dialect
    ) -> str | None:
        if value is None:
            return None
        if isinstance(value, str):
            return value
        lat, lon = value
        return f"SRID=4326;POINT({lon:.6f} {lat:.6f})"

    def process_result_value(
        self, value: str | None, dialect: Dialect
    ) -> tuple[float, float] | None:
        if value is None:
            return None
        # Handles 'POINT(lon lat)' or 'SRID=4326;POINT(lon lat)'
        text = value.split(";")[-1].strip()
        if text.upper().startswith("POINT(") and text.endswith(")"):
            coords = text[6:-1].strip().split()
            if len(coords) == 2:
                lon, lat = float(coords[0]), float(coords[1])
                return (lat, lon)
        return None
