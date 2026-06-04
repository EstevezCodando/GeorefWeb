from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pyproj import CRS, Geod, Transformer
from shapely import wkt
from shapely.geometry import MultiPolygon, Polygon, box, mapping, shape
from shapely.geometry.base import BaseGeometry

_MAX_WEB_MERCATOR_ABS = 20_037_508.342789244
_WGS84_GEOD = Geod(ellps="WGS84")


class GeometryValidationError(ValueError):
    """Erro de validação de geometria de entrada."""


def parse_crs(value: str) -> CRS:
    """Converte uma string CRS em `pyproj.CRS` com mensagem controlada."""
    if not value:
        msg = "CRS é obrigatório. Informe um valor como 'EPSG:4326'."
        raise GeometryValidationError(msg)
    try:
        return CRS.from_user_input(value)
    except Exception as exc:  # pragma: no cover - pyproj não expõe exceção estável
        msg = f"CRS inválido: {value!r}."
        raise GeometryValidationError(msg) from exc


@dataclass(frozen=True, slots=True)
class Bounds:
    """Retângulo geoespacial simples desacoplado de QGIS."""

    minx: float
    miny: float
    maxx: float
    maxy: float
    crs: str

    def __post_init__(self) -> None:
        if self.minx >= self.maxx:
            msg = "Bounds inválido: minx deve ser menor que maxx."
            raise GeometryValidationError(msg)
        if self.miny >= self.maxy:
            msg = "Bounds inválido: miny deve ser menor que maxy."
            raise GeometryValidationError(msg)
        crs = parse_crs(self.crs)
        epsg = crs.to_epsg()
        if epsg == 4326:
            if not (-180 <= self.minx <= 180 and -180 <= self.maxx <= 180):
                msg = "Bounds EPSG:4326 deve ter longitude entre -180 e 180."
                raise GeometryValidationError(msg)
            if not (-90 <= self.miny <= 90 and -90 <= self.maxy <= 90):
                msg = "Bounds EPSG:4326 deve ter latitude entre -90 e 90."
                raise GeometryValidationError(msg)
        if epsg == 3857:
            values = (self.minx, self.miny, self.maxx, self.maxy)
            tolerance = 1e-6
            if any(abs(value) > _MAX_WEB_MERCATOR_ABS + tolerance for value in values):
                msg = "Bounds EPSG:3857 fora do domínio Web Mercator."
                raise GeometryValidationError(msg)

    @property
    def width(self) -> float:
        return self.maxx - self.minx

    @property
    def height(self) -> float:
        return self.maxy - self.miny

    def to_polygon(self) -> GeoPolygon:
        return GeoPolygon.from_shapely(box(self.minx, self.miny, self.maxx, self.maxy), self.crs)

    def to_geojson_geometry(self) -> dict[str, Any]:
        return mapping(box(self.minx, self.miny, self.maxx, self.maxy))


@dataclass(frozen=True, slots=True)
class GeoPolygon:
    """Polígono geoespacial baseado em Shapely e CRS explícito."""

    geometry: Polygon | MultiPolygon
    crs: str

    def __post_init__(self) -> None:
        parse_crs(self.crs)
        if self.geometry.is_empty:
            msg = "Geometria vazia não é aceita."
            raise GeometryValidationError(msg)
        if not self.geometry.is_valid:
            msg = "Polígono inválido. Corrija anéis, auto-interseções ou coordenadas."
            raise GeometryValidationError(msg)
        if self.geometry.area <= 0:
            msg = "Polígono deve possuir área positiva."
            raise GeometryValidationError(msg)

    @classmethod
    def from_geojson(cls, geometry: dict[str, Any], crs: str) -> GeoPolygon:
        try:
            parsed = shape(geometry)
        except Exception as exc:  # pragma: no cover - shapely não expõe exceção estável
            msg = "GeoJSON inválido ou não suportado."
            raise GeometryValidationError(msg) from exc
        return cls.from_shapely(parsed, crs)

    @classmethod
    def from_wkt(cls, geometry: str, crs: str) -> GeoPolygon:
        try:
            parsed = wkt.loads(geometry)
        except Exception as exc:  # pragma: no cover - shapely não expõe exceção estável
            msg = "WKT inválido ou não suportado."
            raise GeometryValidationError(msg) from exc
        return cls.from_shapely(parsed, crs)

    @classmethod
    def from_shapely(cls, geometry: BaseGeometry, crs: str) -> GeoPolygon:
        if not isinstance(geometry, Polygon | MultiPolygon):
            msg = "A geometria deve ser Polygon ou MultiPolygon."
            raise GeometryValidationError(msg)
        return cls(geometry=geometry, crs=crs)

    @property
    def bounds(self) -> Bounds:
        minx, miny, maxx, maxy = self.geometry.bounds
        return Bounds(minx=minx, miny=miny, maxx=maxx, maxy=maxy, crs=self.crs)

    def area_km2(self) -> float:
        crs = parse_crs(self.crs)
        epsg = crs.to_epsg()
        if epsg == 4326:
            area_m2, _ = _WGS84_GEOD.geometry_area_perimeter(self.geometry)
            return abs(float(area_m2)) / 1_000_000.0
        if crs.is_projected:
            return float(self.geometry.area) / 1_000_000.0
        msg = "Cálculo de área requer CRS geográfico EPSG:4326 ou CRS projetado em metros."
        raise GeometryValidationError(msg)

    def to_geojson_geometry(self) -> dict[str, Any]:
        return mapping(self.geometry)


def transform_bounds(bounds: Bounds, target_crs: str) -> Bounds:
    source = parse_crs(bounds.crs)
    target = parse_crs(target_crs)
    if source == target:
        return Bounds(bounds.minx, bounds.miny, bounds.maxx, bounds.maxy, bounds.crs)
    transformer = Transformer.from_crs(source, target, always_xy=True)
    points = (
        transformer.transform(bounds.minx, bounds.miny),
        transformer.transform(bounds.minx, bounds.maxy),
        transformer.transform(bounds.maxx, bounds.miny),
        transformer.transform(bounds.maxx, bounds.maxy),
    )
    xs = [float(point[0]) for point in points]
    ys = [float(point[1]) for point in points]
    return Bounds(minx=min(xs), miny=min(ys), maxx=max(xs), maxy=max(ys), crs=target.to_string())


def bounds_to_epsg4326(bounds: Bounds) -> Bounds:
    return transform_bounds(bounds, "EPSG:4326")


def bounds_to_epsg3857(bounds: Bounds) -> Bounds:
    return transform_bounds(bounds, "EPSG:3857")
