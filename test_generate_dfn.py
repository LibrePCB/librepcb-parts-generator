from pathlib import Path
from unittest.mock import patch

import pytest

import generate_dfn
from common import UuidCache
from dfn_configs import DfnConfig
from entities.package import Package


@pytest.mark.parametrize('make_exposed', [False, True])
def test_dfn_courtyard(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_exposed: bool) -> None:
    # The exposed variant has shortened pads with an odd length in micrometres.
    config = DfnConfig(2.0, 2.0, 0.5, 6, 0.95, 1.0, 0.55, 1.20, 0.60, 'V2020D-2')
    cache = UuidCache(str(tmp_path / 'dfn.csv'))
    monkeypatch.setattr(generate_dfn, 'uuid_cache', cache)
    with cache, patch.object(Package, 'serialize', autospec=True) as serialize:
        generate_dfn.generate_pkg(
            author='Test',
            name='DFN',
            description='',
            pkgcat='88cbb15c-2b69-4612-8764-c5d323f88f13',
            keywords='',
            config=config,
            make_exposed=make_exposed,
            generate_3d_models=False,
            create_date='2019-01-17T06:11:43Z',
        )

    package: Package = serialize.call_args.args[0]
    assert len(package.footprints) == 2  # Reflow and hand soldering
    for footprint in package.footprints:
        courtyard = next(p for p in footprint.polygons if p.layer.layer == 'top_courtyard')
        # Measure the coordinates as written to the package file.
        pad_edge = max(
            abs(round(p.position.x, 3)) + round(p.size.width, 3) / 2 for p in footprint.pads
        )
        for vertex in courtyard.vertices:
            gap = abs(round(vertex.position.x, 3)) - pad_edge
            assert 0.1 <= round(gap, 4) < 0.101
            assert abs(vertex.position.y) == pytest.approx(1.2)
