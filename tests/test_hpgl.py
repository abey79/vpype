from __future__ import annotations

import sys

import pytest

import vpype as vp
from vpype_cli import cli

HPGL_TEST_CASES = [
    ("line 2 3 6 4", "--absolute -d simple -p simple", "IN;DF;SP1;PU2,3;PD6,4;PU;SP0;IN;"),
    ("line 2 3 6 4", "-d simple -p simple", "IN;DF;SP1;PU2,3;PR;PD4,1;PA;PU;SP0;IN;"),
    ("line 2 3 50 3", "--absolute -d simple -p simple", "IN;DF;SP1;PU2,3;PD10,3;PU;SP0;IN;"),
    ("line 2 3 6 4", "--absolute -d simple -p aka_simple", "IN;DF;SP1;PU2,3;PD6,4;PU;SP0;IN;"),
    (
        "line 2 3 6 4",
        "--absolute -d simple -p simple_ps10",
        "IN;DF;PS10;SP1;PU2,3;PD6,4;PU;SP0;IN;",
    ),
    (
        "line 2 3 6 4",
        "-d simple -p simple_ps10",
        "IN;DF;PS10;SP1;PU2,3;PR;PD4,1;PA;PU;SP0;IN;",
    ),
    (
        "line 2 3 6 4 line -l 2 4 5 2 3",
        "--absolute -d simple -p simple",
        "IN;DF;SP1;PU2,3;PD6,4;PU;SP2;PU4,5;PD2,3;PU;SP0;IN;",
    ),
    (
        "line 2 3 6 4",
        "--absolute -d simple -p simple_landscape",
        "IN;DF;SP1;PU3,8;PD4,4;PU;SP0;IN;",
    ),
    (
        "line 2 3 6 4",
        "--absolute -d simple -p simple_y_up",
        "IN;DF;SP1;PU2,12;PD6,11;PU;SP0;IN;",
    ),
    (
        "line 2 3 6 4",
        "--absolute -d simple -p simple_rotate_180",
        "IN;DF;SP1;PU8,12;PD4,11;PU;SP0;IN;",
    ),
    (
        "line 2 3 6 4",
        "--absolute -d simple -p simple_final_pu",
        "IN;DF;SP1;PU2,3;PD6,4;PU0,0;SP0;IN;",
    ),
    ("line 3 5 4 6", "--absolute -d double -p simple", "IN;DF;SP1;PU6,10;PD8,12;PU;SP0;IN;"),
    (
        "line 1 1 2 4",
        "--absolute -d simple -p simple_botleft",
        "IN;DF;SP1;PU0,13;PD1,10;PU;SP0;IN;",
    ),
    (
        "line 1 1 2 4 pagesize 10x15",
        "--absolute -d simple -p simple_flex_portrait",
        "IN;DF;SP1;PU0,13;PD1,10;PU;SP0;IN;",
    ),
    (
        "line 1 1 2 4 pagesize 10x15",
        "--absolute -d simple -p simple_flex_portrait_implicit",
        "IN;DF;SP1;PU0,13;PD1,10;PU;SP0;IN;",
    ),
    (
        "line 1 1 2 4 pagesize 10x15",
        "--absolute -d simple -p simple_flex_landscape",
        "IN;DF;SP1;PU0,0;PD3,1;PU;SP0;IN;",
    ),
    (
        "line 0 0 2 3 line -l2 5 5 2 3",
        "--absolute -d simple -p simple",
        "IN;DF;SP1;PU0,0;PD2,3;PU;SP2;PU5,5;PD2,3;PU;SP0;IN;",
    ),
    (
        "line 0 0 2 3 line -l2 5 5 2 3",
        "-d simple -p simple",
        "IN;DF;SP1;PU0,0;PR;PD2,3;PU;SP2;PU3,2;PD-3,-2;PA;PU;SP0;IN;",
    ),
]


@pytest.fixture
def simple_printer_config(config_file_factory):
    return config_file_factory(
        """
        [device.simple]
        name = "simple"
        plotter_unit_length = 1
        pen_count = 2

        [[device.simple.paper]]
        name = "simple"
        aka_names = ["aka_simple"]
        paper_size = [10, 15]
        x_range = [0, 10]
        y_range = [0, 15]
        y_axis_up = false
        origin_location = [0, 0]

        [[device.simple.paper]]
        name = "simple_landscape"
        paper_size = [15, 10]
        x_range = [0, 15]
        y_range = [0, 10]
        y_axis_up = false
        origin_location = [0, 0]

        [[device.simple.paper]]
        name = "simple_y_up"
        paper_size = [10, 15]
        x_range = [0, 10]
        y_range = [0, 15]
        y_axis_up = true
        origin_location = [0, 15]

        [[device.simple.paper]]
        name = "simple_ps10"
        paper_size = [10, 15]
        x_range = [0, 10]
        y_range = [0, 15]
        y_axis_up = false
        origin_location = [0, 0]
        set_ps = 10

        [[device.simple.paper]]
        name = "simple_rotate_180"
        paper_size = [10, 15]
        x_range = [0, 10]
        y_range = [0, 15]
        y_axis_up = false
        origin_location = [0, 0]
        rotate_180 = true

        [[device.simple.paper]]
        name = "simple_final_pu"
        paper_size = [10, 15]
        x_range = [0, 10]
        y_range = [0, 15]
        y_axis_up = false
        origin_location = [0, 0]
        final_pu_params = "0,0"

        [[device.simple.paper]]
        name = "simple_big"
        paper_size = [20, 30]
        x_range = [0, 20]
        y_range = [0, 30]
        y_axis_up = false
        origin_location = [0, 0]

        [[device.simple.paper]]
        name = "simple_botleft"
        paper_size = [10, 15]
        x_range = [0, 8]
        y_range = [0, 13]
        y_axis_up = true
        origin_location = [1, 1]
        origin_location_reference = "botleft"

        # test flex paper size
        [[device.simple.paper]]
        name = "simple_flex_portrait"
        paper_orientation = "portrait"
        y_axis_up = true
        origin_location = [1, 1]
        origin_location_reference = "botleft"

        [[device.simple.paper]]
        name = "simple_flex_landscape"
        y_axis_up = true
        paper_orientation = "landscape"
        origin_location = [1, 1]
        origin_location_reference = "botleft"

        [[device.simple.paper]]
        name = "simple_flex_portrait_implicit"
        y_axis_up = true
        origin_location = [1, 1]
        origin_location_reference = "botleft"

        [device.double]
        name = "simple"
        plotter_unit_length = 0.5
        pen_count = 1

        [[device.double.paper]]
        name = "simple"
        paper_size = [10, 15]
        x_range = [0, 20]
        y_range = [0, 30]
        y_axis_up = false
        origin_location = [0, 0]

        # To test `info`.
        [device.info_device]
        name = "Info Device"
        info = "This is plotter information."
        plotter_unit_length = 0.5
        pen_count = 1

        [[device.info_device.paper]]
        name = "simple"
        info = "This is paper information."
        paper_size = [10, 15]
        x_range = [0, 20]
        y_range = [0, 30]
        y_axis_up = false
        origin_location = [0, 0]

        # To test failure modes
        [device.defective]
        name = "Defective Device"
        info = "This is plotter information."
        plotter_unit_length = 0.5
        pen_count = 1

        [[device.defective.paper]]
        name = "wrong_ref"
        y_axis_up = false
        origin_location = [0, 0]
        origin_location_reference = "middle"
        """
    )


@pytest.mark.parametrize(["commands", "write_opts", "expected"], HPGL_TEST_CASES)
def test_hpgl_simple(runner, simple_printer_config, commands, write_opts, expected):
    # Note: passing a single string to invoke runs it through shlex and removes the windows
    # path back-slash, thus the split.
    res = runner.invoke(
        cli, f"-c {simple_printer_config} {commands} write -f hpgl {write_opts} -".split(" ")
    )

    assert res.exit_code == 0
    assert res.stdout.strip() == expected
    assert res.stderr.strip() == ""


@pytest.mark.parametrize(["commands", "write_opts", "expected"], HPGL_TEST_CASES)
def test_hpgl_file_written(
    runner, simple_printer_config, tmp_path, commands, write_opts, expected
):
    file_path = str(tmp_path / "output.hpgl")

    res = runner.invoke(
        cli,
        f"-c {simple_printer_config} {commands} write -f hpgl {write_opts} {file_path}".split(
            " "
        ),
    )

    assert res.exit_code == 0

    with open(file_path) as fp:
        assert fp.read().strip() == expected


def test_hpgl_info(runner, simple_printer_config):
    res = runner.invoke(
        cli,
        f"-c {simple_printer_config} line 2 3 4 5 "
        "write -f hpgl -d info_device -p simple -".split(" "),
    )

    assert res.stderr == "This is plotter information.\nThis is paper information.\n"


def test_hpgl_info_quiet(runner, simple_printer_config):
    res = runner.invoke(
        cli,
        f"-c {simple_printer_config} line 2 3 4 5 "
        "write -f hpgl -d info_device -p simple --quiet -".split(" "),
    )

    assert res.stderr == ""


@pytest.mark.parametrize(
    ["paper_format", "expected_name"],
    [
        [(10, 15), "simple"],
        [(15, 10), "simple"],
        [(20, 30), "simple_big"],
        [(30, 20), "simple_big"],
        [(10.9, 14.1), "simple"],
        [(14.1, 10.9), "simple"],
        [(11.1, 15), None],
        [None, None],
    ],
)
def test_hpgl_paper_config_from_size(simple_printer_config, paper_format, expected_name):
    vp.config_manager.load_config_file(simple_printer_config)
    pc = vp.config_manager.get_plotter_config("simple").paper_config_from_size(paper_format)
    if expected_name is None:
        assert pc is None
    else:
        assert pc.name == expected_name


def test_hpgl_paper_config(simple_printer_config):
    vp.config_manager.load_config_file(simple_printer_config)
    assert vp.config_manager.get_plotter_config("simple").paper_config("simple") is not None
    assert vp.config_manager.get_plotter_config("simple").paper_config("DOESNTEXIST") is None


@pytest.mark.parametrize(
    ("device", "units_per_inch"),
    [("hp7475a", 1021), ("hp7550", 1016)],
)
def test_hpgl_builtin_plotter_unit_length(device, units_per_inch):
    pc = vp.config_manager.get_plotter_config(device)
    assert pc.plotter_unit_length * units_per_inch == pytest.approx(96, rel=1e-4)


@pytest.mark.parametrize("device", vp.config_manager.get_plotter_list())
def test_hpgl_builtin_device_config(device):
    assert vp.config_manager.get_plotter_config(device).paper_configs


@pytest.mark.parametrize(
    ("page_size", "expected_name"),
    [("a4", "a4"), ("a3", "a3"), ("a6", None)],
)
def test_hpgl_paper_config_from_size_skips_flex(page_size, expected_name):
    # The designmate's first papers have no size of their own.
    plotter_config = vp.config_manager.get_plotter_config("designmate")
    pc = plotter_config.paper_config_from_size(vp.PAGE_SIZES[page_size])
    assert (pc.name if pc else None) == expected_name


def test_hpgl_paper_size_inference(runner):
    res = runner.invoke(
        cli, "rect 5cm 5cm 5cm 5cm pagesize a4 write --absolute -f hpgl -d hp7475a -"
    )

    assert res.exit_code == 0
    assert res.stdout.strip() == (
        "IN;DF;PS4;SP1;PU1608,1849;PD3617,1849,3617,3859,1608,3859,1608,1849;PU11040,7721;"
        "SP0;IN;"
    )


@pytest.mark.parametrize("landscape", [False, True])
@pytest.mark.parametrize("page_size", ["a4", "a3", "letter", "tabloid"])
def test_hpgl_paper_size_inference_from_svg(runner, tmp_path, page_size, landscape):
    """Page sizes must still be recognized after a round trip through an SVG file."""
    svg_path = str(tmp_path / "input.svg")
    hpgl_path = tmp_path / "output.hpgl"
    expected_path = tmp_path / "expected.hpgl"
    orientation = ["--landscape"] if landscape else []

    res = runner.invoke(
        cli,
        ["line", "5cm", "5cm", "10cm", "12cm", "pagesize", *orientation, page_size]
        + ["write", svg_path, "write", "-q", "-d", "hp7475a", str(expected_path)],
    )
    assert res.exit_code == 0

    res = runner.invoke(
        cli, ["read", svg_path, "write", "-q", "-d", "hp7475a", str(hpgl_path)]
    )
    assert res.exit_code == 0
    assert hpgl_path.read_text() == expected_path.read_text()


@pytest.mark.parametrize(
    ("width", "height", "expected_name"),
    [
        ("210mm", "297mm", "a4"),
        ("595pt", "842pt", "a4"),
        ("842pt", "1191pt", "a3"),
        ("794px", "1123px", "a4"),
        ("200mm", "297mm", None),
    ],
)
def test_hpgl_paper_config_from_svg_size(width, height, expected_name):
    page_size = (vp.convert_length(width), vp.convert_length(height))
    pc = vp.config_manager.get_plotter_config("hp7475a").paper_config_from_size(page_size)
    assert (pc.name if pc else None) == expected_name


def test_hpgl_paper_size_inference_default_device(runner, tmp_path):
    config_file = tmp_path / "config.toml"
    config_file.write_text("[command.write]\ndefault_hpgl_device = 'hp7475a'\n")

    res = runner.invoke(
        cli, f"-c '{config_file}' rect 5cm 5cm 5cm 5cm pagesize a4 write --absolute -f hpgl -"
    )

    assert res.exit_code == 0
    assert res.stdout.strip() == (
        "IN;DF;PS4;SP1;PU1608,1849;PD3617,1849,3617,3859,1608,3859,1608,1849;PU11040,7721;"
        "SP0;IN;"
    )


def test_hpgl_paper_size_inference_fail(runner):
    res = runner.invoke(cli, "rect 5cm 5cm 5cm 5cm pagesize a6 write -f hpgl -d hp7475a -")

    assert res.exit_code == 2
    assert res.stdout.strip() == ""
    assert "plotter page size could not be inferred" in " ".join(res.stderr.split())


@pytest.mark.parametrize(
    ("config", "write_opts", "expected"),
    [
        ("", "", ["no plotter device specified", "--device", "hp7475a"]),
        ("", "-p a4", ["no plotter device specified", "--device", "hp7475a"]),
        ("", "-d doesntexist", ["plotter device 'doesntexist'", "hp7475a"]),
        ("", "-d doesntexist -p a4", ["plotter device 'doesntexist'", "hp7475a"]),
        ("", "-d hp7475a -p a5", ["paper size 'a5'", "'hp7475a'", "a4, a3, a, b"]),
        ("", "-d hp7440a -p a5", ["paper size 'a5'", "'HP 7440a (hp7440a)'"]),
        ("default_hpgl_device = 'nope'", "-p a4", ["plotter device 'nope'", "hp7475a"]),
        ("default_hpgl_device = 'hp7475a'", "-p a5", ["paper size 'a5'", "'hp7475a'"]),
    ],
)
def test_hpgl_missing_config_error(
    runner, monkeypatch, tmp_path, config_file_factory, config, write_opts, expected
):
    # ignore any default device set by ~/.vpype.toml or by another test
    monkeypatch.setattr(
        vp.config_manager, "_config", {"device": dict(vp.config_manager.config["device"])}
    )
    config_file = config_file_factory(f"[command.write]\n{config}\n")
    output = tmp_path / "output.hpgl"

    res = runner.invoke(
        cli,
        ["-c", config_file, *"rect 0 0 5cm 5cm write -f hpgl".split()]
        + [*write_opts.split(), str(output)],
    )

    message = " ".join(res.stderr.split())
    assert res.exit_code == 2
    assert isinstance(res.exception, SystemExit)  # reported by click, no traceback
    for text in expected:
        assert text in message
    assert "None" not in message
    assert not output.exists()


def test_hpgl_flex_no_pagesize_error(runner, simple_printer_config):
    res = runner.invoke(
        cli,
        ["-c", simple_printer_config]
        + "line 1 1 2 4 write -f hpgl -d simple -p simple_flex_portrait -".split(),
    )

    assert res.exit_code == 2
    assert "paper size must be set using" in " ".join(res.stderr.split())


def test_hpgl_relative_no_aliasing(runner):
    # This generates two lines of the same length, one split in small bits. Relative export
    # is expected to avoid aliasing when differentiating subsequent point position.
    res = runner.invoke(
        cli,
        "begin grid -o 0 0.11mm 1 1200 line 0 0 0 0.11mm end linemerge translate 0.1cm 0 "
        "line 0 0 0 13.2cm linemerge layout a4  write -f hpgl -d hp7475a -",
    )

    cmds = res.stdout.strip().split(";")

    # find the two line commands
    line1_pd = cmds[6]
    assert line1_pd.startswith("PD")
    line2_pd = cmds[8]
    assert line2_pd.startswith("PD")

    line1_length = sum(map(int, line1_pd.lstrip("PD").split(",")[0::2]))
    line2_length = int(line2_pd.lstrip("PD").split(",")[0])

    assert abs(line1_length) == abs(line2_length)


def test_hpgl_flex_no_pagesize(simple_printer_config):
    doc = vp.Document()
    doc.add(vp.LineCollection([(1 + 1j, 2 + 4j)]))
    vp.config_manager.load_config_file(simple_printer_config)
    with pytest.raises(ValueError):
        vp.write_hpgl(
            output=sys.stdout,
            document=doc,
            landscape=False,
            center=False,
            device="simple",
            page_size="simple_flex_portrait",
            velocity=None,
        )


def test_hpgl_wrong_ref(simple_printer_config):
    doc = vp.Document()
    doc.add(vp.LineCollection([(1 + 1j, 2 + 4j)]))
    doc.page_size = 10, 15
    vp.config_manager.load_config_file(simple_printer_config)
    with pytest.raises(ValueError):
        vp.write_hpgl(
            output=sys.stdout,
            document=doc,
            landscape=False,
            center=False,
            device="defective",
            page_size="wrong_ref",
            velocity=None,
        )


def test_hpgl_config_manager(config_manager, simple_printer_config, config_file_factory):
    config_manager.load_config_file(simple_printer_config)

    # WITHOUT DEFAULT CONFIG
    assert config_manager.get_plotter_config("simple") is not None
    assert config_manager.get_plotter_config(None) is None
    assert config_manager.get_plotter_config("doesntexist") is None

    # WITH DEFAULT CONFIG
    default_device_config = config_file_factory(
        """
        [command.write]
        default_hpgl_device = "simple"
        """
    )
    config_manager.load_config_file(default_device_config)

    assert config_manager.get_plotter_config("simple") is not None
    assert config_manager.get_plotter_config(None) is not None
    assert config_manager.get_plotter_config("doesntexist") is None
