from __future__ import annotations

from app.core.reference_sources import default_reference_sources, validate_reference_selection
from app.core.tiling import (
    TileCoord,
    TileFetcher,
    TileSource,
    TileSourceKind,
    tile_coord_to_quadkey,
)


def test_default_google_and_bing_sources_are_available() -> None:
    sources = {source.id: source for source in default_reference_sources()}

    assert sources['google_satellite_xyz'].url_template == (
        'https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}'
    )
    assert sources['bing_satellite_quadkey'].url_template == (
        'http://ecn.t3.tiles.virtualearth.net/tiles/a{q}.jpeg?g=1'
    )
    assert sources['google_satellite_xyz'].requires_terms_acceptance
    assert sources['bing_satellite_quadkey'].requires_terms_acceptance


def test_reference_validation_requires_terms_for_external_sources() -> None:
    reference = {
        'source_id': 'google_satellite_xyz',
        'type': 'xyz',
        'uri': 'xyz://google-satellite',
    }

    valid, reason = validate_reference_selection(reference, accepted_terms=False)
    assert not valid
    assert 'Aceite' in reason

    valid, reason = validate_reference_selection(reference, accepted_terms=True)
    assert valid
    assert reason == 'ok'


def test_bing_quadkey_template_expands_url() -> None:
    coord = TileCoord(z=3, x=2, y=5)
    assert tile_coord_to_quadkey(coord) == '212'
    source = TileSource(
        id='bing',
        kind=TileSourceKind.QUADKEY,
        url_template='http://ecn.t3.tiles.virtualearth.net/tiles/a{q}.jpeg?g=1',
        accepted_terms=True,
        provider='Bing Satellite',
    )

    url = TileFetcher(source=source).build_url(coord)

    assert url == 'http://ecn.t3.tiles.virtualearth.net/tiles/a212.jpeg?g=1'
