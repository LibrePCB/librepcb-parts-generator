"""
Generate flat flex cable connectors, e.g. from Molex
"""

import sys
from os import path

from typing import Iterable, List, Tuple

from common import UuidCache, now
from entities.attribute import Attribute, AttributeType
from entities.common import (
    Align,
    Angle,
    Author,
    Category,
    Created,
    Deprecated,
    Description,
    Fill,
    GeneratedBy,
    GrabArea,
    Height,
    Keywords,
    Layer,
    Name,
    Polygon,
    Position,
    Position3D,
    Resource,
    Rotation,
    Rotation3D,
    Value,
    Version,
    Vertex,
    Width,
)
from entities.component import SignalUUID
from entities.device import ComponentPad, ComponentUUID, Device, Manufacturer, PackageUUID, Part
from entities.package import (
    AssemblyType,
    AutoRotate,
    ComponentSide,
    CopperClearance,
    Footprint,
    Footprint3DModel,
    FootprintPad,
    LetterSpacing,
    LineSpacing,
    Mirror,
    Package,
    Package3DModel,
    PackagePad,
    PackagePadUuid,
    PadFunction,
    Shape,
    ShapeRadius,
    Size,
    SolderPasteConfig,
    StopMaskConfig,
    StrokeText,
    StrokeWidth,
)

courtyard_excess = 0.4

generator = 'librepcb-parts-generator (generate_ffc_connectors.py)'
uuid_cache = UuidCache('uuid_cache_ffc_connectors.csv')
uuid_cache_connectors = UuidCache('uuid_cache_connectors.csv', stale_check=False)


class Config:
    def __init__(
        self,
        library: str,
        identifier: str,
        pkg_name: str,
        pkg_author: str,
        pkg_version: str,
        pkg_create_date: str,
        pkg_categories: Iterable[str],
        dev_name: str,
        dev_author: str,
        dev_version: str,
        dev_create_date: str,
        description: str,
        keywords: str,
        datasheet: str,
        parts: List[Part],
        pitch: float,
        circuits: int,
        body_size: Tuple[float, float, float],  # Actuator locked
        body_x: float,
        actuator_extension: float,  # Width extension to the left when unlocked
        lead_size: Tuple[float, float, float],
        lead_x: float,
        lead_pad_size: Tuple[float, float],
        lead_pad_x: float,
        tab_size: Tuple[float, float, float],
        tab_pos: Tuple[float, float],
        tab_pad_size: Tuple[float, float],
        tab_pad_pos: Tuple[float, float],
        cable_width: Tuple[float, float],
        shift_x: float,
    ) -> None:
        self.library = library
        self.identifier = identifier.format(circuits=circuits)
        self.pkg_name = pkg_name.format(circuits=circuits)
        self.pkg_author = pkg_author
        self.pkg_version = pkg_version
        self.pkg_create_date = pkg_create_date
        self.pkg_categories = pkg_categories
        self.dev_name = dev_name.format(circuits=circuits)
        self.dev_author = dev_author
        self.dev_version = dev_version
        self.dev_create_date = dev_create_date
        self.description = description.format(
            pitch=pitch, circuits=circuits
        ) + '\n\nGenerated with {}'.format(generator)
        self.keywords = keywords
        self.datasheet = datasheet
        self.parts = parts
        self.pitch = pitch
        self.circuits = circuits
        self.body_size = body_size
        self.body_x = body_x
        self.actuator_extension = actuator_extension
        self.lead_size = lead_size
        self.lead_x = lead_x
        self.lead_pad_size = lead_pad_size
        self.lead_pad_x = lead_pad_x
        self.tab_size = tab_size
        self.tab_pos = tab_pos
        self.tab_pad_size = tab_pad_size
        self.tab_pad_pos = tab_pad_pos
        self.cable_width = cable_width
        self.shift_x = shift_x


def generate_pkg(config: Config, generate_3d_models: bool) -> None:
    def _uuid(identifier: str) -> str:
        return uuid_cache.get('pkg', config.identifier, identifier)

    uuid_pkg = _uuid('pkg')
    uuid_pads = [_uuid(f'pad-{p + 1:02}') for p in range(config.circuits)]
    uuid_tabs = [_uuid(f'pad-tab{p + 1}') for p in range(2)]

    package = Package(
        uuid=uuid_pkg,
        name=Name(config.pkg_name),
        description=Description(config.description),
        keywords=Keywords(config.keywords),
        author=Author(config.pkg_author),
        version=Version(config.pkg_version),
        created=Created(config.pkg_create_date or now()),
        deprecated=Deprecated(False),
        generated_by=GeneratedBy(''),
        categories=[Category(cat) for cat in sorted(config.pkg_categories)],
        assembly_type=AssemblyType.SMT,
    )

    for j in range(1, config.circuits + 1):
        package.add_pad(PackagePad(uuid=uuid_pads[j - 1], name=Name(str(j))))
    for j in range(1, 3):
        package.add_pad(PackagePad(uuid=uuid_tabs[j - 1], name=Name(f'TAB{j}')))

    # Footprint
    footprint = Footprint(
        uuid=_uuid('footprint'),
        name=Name('default'),
        description=Description(''),
        position_3d=Position3D.zero(),
        rotation_3d=Rotation3D.zero(),
    )
    package.add_footprint(footprint)

    # Footprint pads
    pad_1_y = config.pitch * (config.circuits - 1) / 2
    for i in range(1, config.circuits + 1):
        uuid_pad = uuid_pads[i - 1]
        pad_y = pad_1_y - (i - 1) * config.pitch
        footprint.add_pad(
            FootprintPad(
                uuid=uuid_pad,
                side=ComponentSide.TOP,
                shape=Shape.ROUNDED_RECT,
                position=Position(config.shift_x + config.lead_pad_x, pad_y),
                rotation=Rotation(0),
                size=Size(config.lead_pad_size[0], config.lead_pad_size[1]),
                radius=ShapeRadius(0.5),
                stop_mask=StopMaskConfig(StopMaskConfig.AUTO),
                solder_paste=SolderPasteConfig.AUTO,
                copper_clearance=CopperClearance(0),
                function=PadFunction.STANDARD_PAD,
                package_pad=PackagePadUuid(uuid_pad),
                holes=[],
            )
        )
        x0 = config.lead_x - (config.lead_size[0] / 2)
        x1 = config.lead_x + (config.lead_size[0] / 2)
        y0 = pad_y + (config.lead_size[1] / 2)
        y1 = pad_y - (config.lead_size[1] / 2)
        footprint.add_polygon(
            Polygon(
                uuid=_uuid(f'lead-{i:02}'),
                layer=Layer('top_documentation'),
                width=Width(0),
                fill=Fill(True),
                grab_area=GrabArea(False),
                vertices=[
                    Vertex(Position(config.shift_x + x0, y0), Angle(0)),
                    Vertex(Position(config.shift_x + x1, y0), Angle(0)),
                    Vertex(Position(config.shift_x + x1, y1), Angle(0)),
                    Vertex(Position(config.shift_x + x0, y1), Angle(0)),
                    Vertex(Position(config.shift_x + x0, y0), Angle(0)),
                ],
            )
        )
    for i in range(1, 3):
        y_scale = -1 if (i == 2) else 1
        uuid_pad = uuid_tabs[i - 1]
        footprint.add_pad(
            FootprintPad(
                uuid=uuid_pad,
                side=ComponentSide.TOP,
                shape=Shape.ROUNDED_RECT,
                position=Position(
                    config.shift_x + config.tab_pad_pos[0], y_scale * config.tab_pad_pos[1]
                ),
                rotation=Rotation(0),
                size=Size(config.tab_pad_size[0], config.tab_pad_size[1]),
                radius=ShapeRadius(0.5),
                stop_mask=StopMaskConfig(StopMaskConfig.AUTO),
                solder_paste=SolderPasteConfig.AUTO,
                copper_clearance=CopperClearance(0),
                function=PadFunction.STANDARD_PAD,
                package_pad=PackagePadUuid(uuid_pad),
                holes=[],
            )
        )
        x0 = config.tab_pos[0] - (config.tab_size[0] / 2)
        x1 = config.tab_pos[0] + (config.tab_size[0] / 2)
        y0 = config.tab_pos[1] - (config.tab_size[1] / 2)
        y1 = config.tab_pos[1] + (config.tab_size[1] / 2)
        footprint.add_polygon(
            Polygon(
                uuid=_uuid('lead-tab{}'.format(i)),
                layer=Layer('top_documentation'),
                width=Width(0),
                fill=Fill(True),
                grab_area=GrabArea(False),
                vertices=[
                    Vertex(Position(config.shift_x + x0, y_scale * y0), Angle(0)),
                    Vertex(Position(config.shift_x + x1, y_scale * y0), Angle(0)),
                    Vertex(Position(config.shift_x + x1, y_scale * y1), Angle(0)),
                    Vertex(Position(config.shift_x + x0, y_scale * y1), Angle(0)),
                    Vertex(Position(config.shift_x + x0, y_scale * y0), Angle(0)),
                ],
            )
        )

    # Documentation
    dx_body = (config.body_size[0] / 2) - 0.1
    dy_body = (config.body_size[1] / 2) - 0.1
    footprint.add_polygon(
        Polygon(
            uuid=_uuid('default-polygon-body'),
            layer=Layer('top_documentation'),
            width=Width(0.2),
            fill=Fill(False),
            grab_area=GrabArea(False),
            vertices=[
                Vertex(Position(config.shift_x + config.body_x - dx_body, dy_body), Angle(0)),
                Vertex(Position(config.shift_x + config.body_x + dx_body, dy_body), Angle(0)),
                Vertex(Position(config.shift_x + config.body_x + dx_body, -dy_body), Angle(0)),
                Vertex(Position(config.shift_x + config.body_x - dx_body, -dy_body), Angle(0)),
                Vertex(Position(config.shift_x + config.body_x - dx_body, dy_body), Angle(0)),
            ],
        )
    )
    dx_actuator = (config.body_size[0] / 2) + config.actuator_extension - 0.1
    footprint.add_polygon(
        Polygon(
            uuid=_uuid('default-polygon-actuator'),
            layer=Layer('top_documentation'),
            width=Width(0.2),
            fill=Fill(False),
            grab_area=GrabArea(False),
            vertices=[
                Vertex(
                    Position(config.shift_x + config.body_x - dx_actuator + 0.5, dy_body), Angle(0)
                ),
                Vertex(Position(config.shift_x + config.body_x - dx_actuator, dy_body), Angle(0)),
                Vertex(Position(config.shift_x + config.body_x - dx_actuator, -dy_body), Angle(0)),
                Vertex(
                    Position(config.shift_x + config.body_x - dx_actuator + 0.5, -dy_body), Angle(0)
                ),
            ],
        )
    )

    # Documentation triangle
    x0 = -(config.body_size[0] / 2) + 0.2
    x1 = x0 + 0.8
    y0 = (config.body_size[1] / 2) - 1.0
    y2 = y0 - 0.8
    y1 = (y0 + y2) / 2
    footprint.add_polygon(
        Polygon(
            uuid=_uuid('default-polygon-triangle'),
            layer=Layer('top_documentation'),
            width=Width(0),
            fill=Fill(True),
            grab_area=GrabArea(False),
            vertices=[
                Vertex(Position(config.shift_x + config.body_x + x0, y0), Angle(0)),
                Vertex(Position(config.shift_x + config.body_x + x1, y1), Angle(0)),
                Vertex(Position(config.shift_x + config.body_x + x0, y2), Angle(0)),
                Vertex(Position(config.shift_x + config.body_x + x0, y0), Angle(0)),
            ],
        )
    )

    # Legend
    x0 = config.body_x - (config.body_size[0] / 2) - 0.1
    x1 = config.tab_pad_pos[0] - (config.tab_pad_size[0] / 2) - 0.3
    x2 = x0 + config.body_size[0] + 0.2
    body_dy = (config.body_size[1] / 2) + 0.1
    tab_dy = config.tab_pad_pos[1] - (config.tab_pad_size[1] / 2) - 0.3
    footprint.add_polygon(
        Polygon(
            uuid=_uuid('default-polygon-legend-left'),
            layer=Layer('top_legend'),
            width=Width(0.2),
            fill=Fill(False),
            grab_area=GrabArea(False),
            vertices=[
                Vertex(Position(config.shift_x + x1, body_dy), Angle(0)),
                Vertex(Position(config.shift_x + x0, body_dy), Angle(0)),
                Vertex(Position(config.shift_x + x0, -body_dy), Angle(0)),
                Vertex(Position(config.shift_x + x1, -body_dy), Angle(0)),
            ],
        )
    )
    footprint.add_polygon(
        Polygon(
            uuid=_uuid('default-polygon-legend-right'),
            layer=Layer('top_legend'),
            width=Width(0.2),
            fill=Fill(False),
            grab_area=GrabArea(False),
            vertices=[
                Vertex(Position(config.shift_x + x2, tab_dy), Angle(0)),
                Vertex(Position(config.shift_x + x2, -tab_dy), Angle(0)),
            ],
        )
    )

    # Package outline
    dx_actuator = (config.body_size[0] / 2) + config.actuator_extension
    dx_body = config.body_size[0] / 2
    dy_body = config.body_size[1] / 2
    dx_leads = config.lead_x + (config.lead_size[0] / 2)
    dy_leads = pad_1_y + (config.lead_size[1] / 2)
    footprint.add_polygon(
        Polygon(
            uuid=_uuid('default-polygon-outline'),
            layer=Layer('top_package_outlines'),
            width=Width(0),
            fill=Fill(False),
            grab_area=GrabArea(False),
            vertices=[
                Vertex(Position(config.shift_x + config.body_x - dx_actuator, dy_body), Angle(0)),
                Vertex(Position(config.shift_x + config.body_x + dx_body, dy_body), Angle(0)),
                Vertex(Position(config.shift_x + config.body_x + dx_body, dy_leads), Angle(0)),
                Vertex(Position(config.shift_x + dx_leads, dy_leads), Angle(0)),
                Vertex(Position(config.shift_x + dx_leads, -dy_leads), Angle(0)),
                Vertex(Position(config.shift_x + config.body_x + dx_body, -dy_leads), Angle(0)),
                Vertex(Position(config.shift_x + config.body_x + dx_body, -dy_body), Angle(0)),
                Vertex(Position(config.shift_x + config.body_x - dx_actuator, -dy_body), Angle(0)),
            ],
        )
    )

    # Courtyard
    dx_actuator += courtyard_excess
    dx_body += courtyard_excess
    dy_body += courtyard_excess
    dx_leads += courtyard_excess
    dy_leads += courtyard_excess
    footprint.add_polygon(
        Polygon(
            uuid=_uuid('default-polygon-courtyard'),
            layer=Layer('top_courtyard'),
            width=Width(0),
            fill=Fill(False),
            grab_area=GrabArea(False),
            vertices=[
                Vertex(Position(config.shift_x + config.body_x - dx_actuator, dy_body), Angle(0)),
                Vertex(Position(config.shift_x + config.body_x + dx_body, dy_body), Angle(0)),
                Vertex(Position(config.shift_x + config.body_x + dx_body, dy_leads), Angle(0)),
                Vertex(Position(config.shift_x + dx_leads, dy_leads), Angle(0)),
                Vertex(Position(config.shift_x + dx_leads, -dy_leads), Angle(0)),
                Vertex(Position(config.shift_x + config.body_x + dx_body, -dy_leads), Angle(0)),
                Vertex(Position(config.shift_x + config.body_x + dx_body, -dy_body), Angle(0)),
                Vertex(Position(config.shift_x + config.body_x - dx_actuator, -dy_body), Angle(0)),
            ],
        )
    )

    # Alignment line
    dx = config.body_size[0] / 2
    dy = dy_body + 2.0
    footprint.add_polygon(
        Polygon(
            uuid=_uuid('default-polygon-alignment'),
            layer=Layer('brd_alignment'),
            width=Width(0),
            fill=Fill(False),
            grab_area=GrabArea(False),
            vertices=[
                Vertex(Position(config.shift_x + config.body_x - dx, dy), Angle(0)),
                Vertex(Position(config.shift_x + config.body_x - dx, -dy), Angle(0)),
            ],
        )
    )

    # Labels
    y_max = config.tab_pad_pos[1] + (config.tab_pad_size[1] / 2)
    footprint.add_text(
        StrokeText(
            uuid=_uuid('text-name'),
            layer=Layer('top_names'),
            height=Height(1.0),
            stroke_width=StrokeWidth(0.2),
            letter_spacing=LetterSpacing.AUTO,
            line_spacing=LineSpacing.AUTO,
            align=Align('center bottom'),
            position=Position(0.0, y_max + 1),
            rotation=Rotation(0.0),
            auto_rotate=AutoRotate(True),
            mirror=Mirror(False),
            value=Value('{{NAME}}'),
        )
    )
    footprint.add_text(
        StrokeText(
            uuid=_uuid('text-value'),
            layer=Layer('top_values'),
            height=Height(1.0),
            stroke_width=StrokeWidth(0.2),
            letter_spacing=LetterSpacing.AUTO,
            line_spacing=LineSpacing.AUTO,
            align=Align('center top'),
            position=Position(0.0, -y_max - 1),
            rotation=Rotation(0.0),
            auto_rotate=AutoRotate(True),
            mirror=Mirror(False),
            value=Value('{{VALUE}}'),
        )
    )

    # Generate 3D model
    uuid_3d = _uuid('3d')
    if generate_3d_models:
        generate_3d_model(config, uuid_pkg, uuid_3d)
    package.add_3d_model(Package3DModel(uuid_3d, Name(config.pkg_name)))
    for footprint in package.footprints:
        footprint.add_3d_model(Footprint3DModel(uuid_3d))

    package.serialize(path.join('out', config.library, 'pkg'))
    print('Wrote package {}: {}'.format(uuid_pkg, config.pkg_name))


def generate_3d_model(
    config: Config,
    uuid_pkg: str,
    uuid_3d: str,
) -> None:
    import cadquery as cq

    from cadquery_helpers import StepAssembly, StepColor

    print(f'Generating pkg 3D model "{config.pkg_name}": {uuid_3d}')

    assembly = StepAssembly(config.pkg_name)

    # Body
    body = cq.Workplane('XY').box(*config.body_size, centered=(True, True, False)).chamfer(0.15)
    body = body.cut(
        cq.Workplane('YZ', origin=(-config.body_size[0] / 2, 0, config.body_size[2] / 2)).box(
            config.cable_width, 0.8, config.body_size[0], centered=(True, True, True)
        )
    )
    assembly.add_body(body, 'body', cq.Color('gray95'), location=cq.Location((0, 0, 0)))

    # Legs
    pad_1_y = config.pitch * (config.circuits - 1) / 2
    leg = (
        cq.Workplane('XZ')
        .moveTo(0, 0)
        .lineTo(0, config.lead_size[2])
        .lineTo(0.5 - config.lead_size[0], config.lead_size[2])
        .lineTo(0.5 - config.lead_size[0], config.lead_size[2] + 0.3)
        .lineTo(0.3 - config.lead_size[0], config.lead_size[2] + 0.5)
        .lineTo(-0.1 - config.lead_size[0], config.lead_size[2] + 0.5)
        .lineTo(-0.1 - config.lead_size[0], 0.5)
        .lineTo(0.2 - config.lead_size[0], 0.5)
        .lineTo(0.2 - config.lead_size[0], 0.2)
        .lineTo(0.4 - config.lead_size[0], 0.0)
        .close()
        .extrude(config.lead_size[1])
    )
    leg_x = config.shift_x + config.lead_x + (config.lead_size[0] / 2)
    for i in range(config.circuits):
        y = pad_1_y - (i * config.pitch)
        assembly.add_body(
            leg, f'leg-{i + 1}', StepColor.LEAD_SMT, location=cq.Location((leg_x, y + 0.16, 0))
        )

    # Mechanical leads
    tab = cq.Workplane('XY').box(*config.tab_size, centered=(True, True, False))
    tab_x = config.shift_x + config.tab_pos[0] - 0.01
    assembly.add_body(
        tab, 'tab-1', StepColor.LEAD_SMT, location=cq.Location((tab_x, config.tab_pos[1], 0))
    )
    assembly.add_body(
        tab, 'tab-2', StepColor.LEAD_SMT, location=cq.Location((tab_x, -config.tab_pos[1], 0))
    )

    # Save without fusing for massively better minification!
    out_path = path.join('out', config.library, 'pkg', uuid_pkg, f'{uuid_3d}.step')
    assembly.save(out_path, fused=False)


def generate_dev(config: Config) -> None:
    def _uuid(identifier: str) -> str:
        return uuid_cache.get('dev', config.identifier, identifier)

    uuid_dev = _uuid('dev')
    connector_uuid_stub = f'cmp-pinsocket-1x{config.circuits}'
    component_uuid = uuid_cache_connectors.get(f'{connector_uuid_stub}-cmp')
    signal_uuids = [
        uuid_cache_connectors.get(f'{connector_uuid_stub}-signal-{i}')
        for i in range(config.circuits)
    ]

    device = Device(
        uuid=uuid_dev,
        name=Name(config.dev_name),
        description=Description(config.description),
        keywords=Keywords(config.keywords),
        author=Author(config.dev_author),
        version=Version(config.dev_version),
        created=Created(config.dev_create_date or now()),
        deprecated=Deprecated(False),
        generated_by=GeneratedBy(''),
        categories=[Category('ade6d8ff-3c4f-4dac-a939-cc540c87c280')],
        component_uuid=ComponentUUID(component_uuid),
        package_uuid=PackageUUID(uuid_cache.get('pkg', config.identifier, 'pkg')),
    )

    for i in range(config.circuits):
        pad_uuid = uuid_cache.get(f'pkg-{config.identifier}-pad-{i + 1:02}')
        device.add_pad(ComponentPad(pad_uuid, SignalUUID(signal_uuids[i])))
    for i in range(2):
        pad_uuid = uuid_cache.get(f'pkg-{config.identifier}-pad-tab{i + 1}')
        device.add_pad(ComponentPad(pad_uuid, SignalUUID('none')))

    device.add_resource(
        Resource(
            name='Datasheet {}'.format(config.dev_name),
            mediatype='application/pdf',
            url=config.datasheet,
        )
    )

    for part in config.parts:
        device.add_part(part)

    device.serialize(path.join('out', config.library, 'dev'))
    print('Wrote device {}: {}'.format(uuid_dev, config.dev_name))


def main() -> None:
    if '--help' in sys.argv or '-h' in sys.argv:
        print(f'Usage: {sys.argv[0]} [--3d]')
        print()
        print('Options:')
        print('  --3d    Generate 3D models using cadquery')
        sys.exit(1)

    generate_3d_models = '--3d' in sys.argv
    if not generate_3d_models:
        warning = 'Note: Not generating 3D models unless the "--3d" argument is passed in!'
        print(f'\033[1;33m{warning}\033[0m')

    # Molex 52207 (Premo-Flex 1.0mm)
    # Reference point: Right edge of the body.
    for circuits in list(range(3, 31)) + [34]:
        pitch = 1.0
        body_length = 4.7 + circuits * pitch
        pad_1_y = (circuits - 1) * 1.0 / 2
        tab_length = 3.0  # guessed, not documented
        config = Config(
            library='Molex.lplib',
            identifier='molex-52207{circuits:02}',
            pkg_name='MOLEX_52207{circuits:02}',
            pkg_author='U. Bruhin',
            pkg_version='0.1',
            pkg_create_date='2026-12-31T21:19:21Z',
            pkg_categories=[
                '6183d171-e810-475a-a568-2a270aff8f5e',  # Pin Socket (Female)
                '2da719e9-d7e0-4c7e-b0dd-fd04d8806f97',  # Molex
            ],
            dev_name='Molex 52207{circuits:02}',
            dev_author='U. Bruhin',
            dev_version='0.1',
            dev_create_date='2026-12-31T21:19:21Z',
            description='Premo-flex, SMT, right-angle, {circuits}-pin, {pitch}mm FFC connector.',
            keywords='ffc,fpc',
            datasheet=f'https://www.molex.com/pdm_docs/sd/52207{circuits}85_sd.pdf',
            parts=[
                Part(
                    f'52207{circuits:02}60',
                    Manufacturer('Molex'),
                    [
                        Attribute('PLATING', 'Gold', AttributeType.STRING, None),
                    ],
                ),
                Part(
                    f'52207{circuits:02}85',
                    Manufacturer('Molex'),
                    [
                        Attribute('PLATING', 'Tin-Bismuth', AttributeType.STRING, None),
                    ],
                ),
            ],
            pitch=pitch,
            circuits=circuits,
            body_size=(5.6, body_length, 2.7),  # Actuator locked
            body_x=-5.6 / 2,
            actuator_extension=1.3,
            lead_size=(2.0, 0.32, 0.3),
            lead_x=1.0,
            lead_pad_size=(1.9, 0.6),
            lead_pad_x=2.0 + 0.3 - 1.9 / 2,
            tab_size=(2.0, tab_length, 2.0),
            tab_pos=(-1.0, (body_length + 1.6 - tab_length) / 2),
            tab_pad_size=(2.8, 2.1),
            tab_pad_pos=(-1.0, pad_1_y + 3.15),
            cable_width=pitch * (circuits + 1),
            shift_x=5.6 / 2,
        )
        generate_pkg(config, generate_3d_models)
        generate_dev(config)


if __name__ == '__main__':
    with uuid_cache:
        main()
