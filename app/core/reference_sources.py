from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from app.core.runtime import visible_demo_sources_allowed

DISCLAIMER = (
    "Este projeto fornece mecanismos técnicos para conectar, renderizar e eventualmente "
    "armazenar localmente tiles ou imagens provenientes de serviços WMS, WMTS, XYZ ou "
    "equivalentes. O usuário é o único responsável por garantir que possui autorização para "
    "acessar, baixar, armazenar, cachear, transformar, redistribuir ou utilizar os dados de "
    "qualquer fonte configurada no sistema, incluindo Google Satellite e Bing Satellite."
)


class ReferenceSourceKind(StrEnum):
    CATALOG = "catalog"
    XYZ = "xyz"
    QUADKEY = "quadkey"
    WMS = "wms"
    WMTS = "wmts"
    MBTILES = "mbtiles"
    RASTER = "raster"


@dataclass(frozen=True, slots=True)
class ReferenceSource:
    id: str
    name: str
    kind: ReferenceSourceKind
    uri: str
    url_template: str | None = None
    provider: str | None = None
    attribution: str | None = None
    requires_terms_acceptance: bool = False
    license_warning: str | None = None
    is_default: bool = True
    supports_cache: bool = True

    def to_json(self) -> dict[str, object]:
        return {
            "id": self.id,
            "name": self.name,
            "kind": self.kind.value,
            "uri": self.uri,
            "url_template": self.url_template,
            "provider": self.provider,
            "attribution": self.attribution,
            "requires_terms_acceptance": self.requires_terms_acceptance,
            "license_warning": self.license_warning,
            "is_default": self.is_default,
            "supports_cache": self.supports_cache,
        }


def default_reference_sources(*, include_demo: bool | None = None) -> tuple[ReferenceSource, ...]:
    warning = (
        "Fonte de terceiro. O usuário assume responsabilidade por termos de uso, licença, "
        "direitos autorais, cache/download, redistribuição, derivados e limites do provedor."
    )
    production_sources = (
        ReferenceSource(
            id="google_satellite_xyz",
            name="Google Satellite",
            kind=ReferenceSourceKind.XYZ,
            uri="xyz://google-satellite",
            url_template="https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}",
            provider="Google",
            attribution="Google Satellite",
            requires_terms_acceptance=True,
            license_warning=warning,
        ),
        ReferenceSource(
            id="bing_satellite_quadkey",
            name="Bing Satellite",
            kind=ReferenceSourceKind.QUADKEY,
            uri="quadkey://bing-satellite",
            url_template="http://ecn.t3.tiles.virtualearth.net/tiles/a{q}.jpeg?g=1",
            provider="Microsoft Bing",
            attribution="Bing Satellite",
            requires_terms_acceptance=True,
            license_warning=warning,
        ),
        ReferenceSource(
            id="local_mbtiles",
            name="MBTiles local existente",
            kind=ReferenceSourceKind.MBTILES,
            uri="mbtiles://local",
            provider="Arquivo local",
            attribution="MBTiles local em GEORREF_MBTILES_DIR",
            supports_cache=False,
        ),
        ReferenceSource(
            id="custom_xyz",
            name="XYZ customizado",
            kind=ReferenceSourceKind.XYZ,
            uri="custom://xyz",
            provider="Usuário",
            requires_terms_acceptance=True,
            license_warning=warning,
        ),
        ReferenceSource(
            id="custom_wms",
            name="WMS customizado",
            kind=ReferenceSourceKind.WMS,
            uri="custom://wms",
            provider="Usuário",
            requires_terms_acceptance=True,
            license_warning=warning,
        ),
        ReferenceSource(
            id="custom_wmts",
            name="WMTS customizado",
            kind=ReferenceSourceKind.WMTS,
            uri="custom://wmts",
            provider="Usuário",
            requires_terms_acceptance=True,
            license_warning=warning,
        ),
    )
    demo_source = ReferenceSource(
        id="reference_smoke",
        name="Demo/fixture interno (não usar em produção)",
        kind=ReferenceSourceKind.CATALOG,
        uri="asset://reference-smoke",
        provider="georref-fixture",
        attribution="Fixture local de desenvolvimento",
        supports_cache=False,
    )
    should_include_demo = visible_demo_sources_allowed() if include_demo is None else include_demo
    return (demo_source, *production_sources) if should_include_demo else production_sources


def get_reference_source(
    source_id: str,
    *,
    include_demo: bool | None = None,
) -> ReferenceSource | None:
    sources = default_reference_sources(include_demo=include_demo)
    return next((source for source in sources if source.id == source_id), None)


def validate_reference_selection(
    reference: dict[str, object],
    *,
    accepted_terms: bool,
) -> tuple[bool, str]:
    if not reference:
        return True, "ok"

    source_id = str(reference.get("source_id") or "")
    uri = str(reference.get("uri") or "")
    ref_type_value = (
        reference.get("source_type")
        or reference.get("type")
        or reference.get("kind")
        or ""
    )
    ref_type = str(ref_type_value)
    normalized_type = ref_type.lower()

    source = get_reference_source(source_id) if source_id else None
    if source is not None:
        if source.requires_terms_acceptance and not accepted_terms:
            return False, "Aceite de responsabilidade/licença é obrigatório para esta fonte."
        if source.url_template is not None and uri and uri != source.uri and not uri.startswith(
            ("http://", "https://")
        ):
            return False, "URI de fonte pré-cadastrada deve ser o conector ou URL template real."
        return True, "ok"

    if normalized_type in {"wms", "wmts", "xyz", "quadkey"} and not accepted_terms:
        return False, "Aceite de responsabilidade/licença é obrigatório para fontes externas."

    if normalized_type == "mbtiles" or uri.startswith("mbtiles://"):
        return True, "ok"

    external_uri = uri.startswith(("http://", "https://", "wms://", "wmts://", "xyz://"))
    if external_uri and not accepted_terms:
        return False, "Aceite de responsabilidade/licença é obrigatório para fontes externas."

    return True, "ok"


__all__ = [
    "DISCLAIMER",
    "ReferenceSource",
    "ReferenceSourceKind",
    "default_reference_sources",
    "get_reference_source",
    "validate_reference_selection",
]
