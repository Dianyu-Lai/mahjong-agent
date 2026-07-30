from __future__ import annotations

import pytest

from mahjong_agent.sources.screen_recognizer import (
    EMPTY_TILE_LABEL,
    Rect,
    RecognizedTile,
    ScreenRecognitionConfig,
    ScreenRecognitionError,
    TemplateTileRecognizer,
    TileMatch,
    build_grid_regions,
    build_start_kyoku_event,
    capture_screen_image,
    low_confidence_tiles,
    match_template,
    recognized_tiles_to_hand,
    save_region_templates,
)


def test_build_grid_regions_creates_fixed_slots() -> None:
    regions = build_grid_regions(x=10, y=20, width=30, height=40, count=3, gap=2)

    assert regions == [
        Rect(x=10, y=20, width=30, height=40),
        Rect(x=42, y=20, width=30, height=40),
        Rect(x=74, y=20, width=30, height=40),
    ]
    assert regions[0].box() == (10, 20, 40, 60)


def test_config_parses_regions_and_defaults() -> None:
    config = ScreenRecognitionConfig.from_dict(
        {
            "template_dir": "templates/riichi-city",
            "hand_regions": [{"x": 1, "y": 2, "width": 3, "height": 4}],
        }
    )

    assert str(config.template_dir) in {
        "templates\\riichi-city",
        "templates/riichi-city",
    }
    assert config.hand_regions == [Rect(x=1, y=2, width=3, height=4)]
    assert config.actor == 0
    assert config.scores == [25000, 25000, 25000, 25000]


def test_config_path_resolves_template_directory_relative_to_config(tmp_path) -> None:
    config_path = tmp_path / "screen.json"
    config_path.write_text(
        '{"template_dir":"templates","hand_regions":[]}',
        encoding="utf-8",
    )

    config = ScreenRecognitionConfig.from_path(config_path)

    assert config.template_dir == (tmp_path / "templates").resolve()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("min_confidence", 1.1),
        ("min_margin", -0.1),
        ("actor", 4),
        ("oya", -1),
        ("scores", [25000]),
    ],
)
def test_config_rejects_invalid_values(field, value) -> None:
    raw = {"template_dir": "templates", "hand_regions": [], field: value}

    with pytest.raises(ValueError):
        ScreenRecognitionConfig.from_dict(raw)


@pytest.mark.parametrize("raw", [{}, [], None])
def test_config_rejects_missing_or_non_object_config(raw) -> None:
    with pytest.raises(ValueError):
        ScreenRecognitionConfig.from_dict(raw)


def test_build_start_kyoku_event_from_recognized_hand() -> None:
    config = ScreenRecognitionConfig.from_dict(
        {
            "template_dir": "templates",
            "actor": 0,
            "oya": 0,
            "hand_regions": [],
        }
    )

    event = build_start_kyoku_event(
        ["1m", "2m", "3m", "E"],
        config=config,
        dora_marker="4p",
    )

    assert event["type"] == "start_kyoku"
    assert event["tehais"][0] == ["1m", "2m", "3m", "E"]
    assert event["tehais"][1] == []
    assert event["dora_marker"] == "4p"


def test_build_start_kyoku_event_rejects_bad_tiles() -> None:
    config = ScreenRecognitionConfig.from_dict(
        {"template_dir": "templates", "hand_regions": []}
    )

    with pytest.raises(ValueError):
        build_start_kyoku_event(["10m"], config=config)


def test_match_template_prefers_identical_pixels() -> None:
    pillow = pytest.importorskip("PIL.Image")
    sample = pillow.new("L", (2, 2), color=100)
    identical = pillow.new("L", (2, 2), color=100)
    different = pillow.new("L", (2, 2), color=200)

    same = match_template(tile="1m", sample=sample, template=identical)
    other = match_template(tile="2m", sample=sample, template=different)

    assert isinstance(same, TileMatch)
    assert same.distance == 0
    assert same.confidence == 1
    assert same.confidence > other.confidence


def test_template_recognizer_can_recognize_in_memory_image() -> None:
    pillow = pytest.importorskip("PIL.Image")
    template = pillow.new("L", (2, 2), color=80)
    other_template = pillow.new("L", (2, 2), color=200)
    screenshot = pillow.new("L", (4, 2), color=0)
    screenshot.paste(template, (0, 0))

    recognizer = TemplateTileRecognizer({"1m": template, "2m": other_template})
    recognized = recognizer.recognize_image(
        screenshot,
        [Rect(x=0, y=0, width=2, height=2)],
    )

    assert recognized[0].best.tile == "1m"
    assert recognized[0].best.confidence == 1


def test_empty_template_is_filtered_from_recognized_hand() -> None:
    tiles = [
        RecognizedTile(
            region_index=1,
            region=Rect(x=1, y=0, width=1, height=1),
            best=TileMatch(tile=EMPTY_TILE_LABEL, confidence=1.0, distance=0.0),
        ),
        RecognizedTile(
            region_index=0,
            region=Rect(x=0, y=0, width=1, height=1),
            best=TileMatch(tile="1m", confidence=1.0, distance=0.0),
        ),
    ]

    assert recognized_tiles_to_hand(tiles) == ["1m"]


def test_template_directory_accepts_empty_slot_template(tmp_path) -> None:
    pillow = pytest.importorskip("PIL.Image")
    pillow.new("L", (2, 2), color=0).save(tmp_path / "empty.png")
    pillow.new("L", (2, 2), color=255).save(tmp_path / "1m.png")

    recognizer = TemplateTileRecognizer.from_directory(tmp_path)

    assert set(recognizer.templates) == {"empty", "1m"}


def test_template_directory_accepts_and_collapses_position_variants(tmp_path) -> None:
    pillow = pytest.importorskip("PIL.Image")
    pillow.new("L", (2, 2), color=10).save(
        tmp_path / "1m__slot0-replay-a.png"
    )
    pillow.new("L", (2, 2), color=20).save(
        tmp_path / "1m__slot13-20260715.png"
    )
    pillow.new("L", (2, 2), color=20).save(tmp_path / "2m.png")
    recognizer = TemplateTileRecognizer.from_directory(tmp_path)

    image = pillow.new("L", (28, 2), color=20)
    recognized = recognizer.recognize_image(
        image,
        [
            Rect(x=0, y=0, width=2, height=2),
            *[Rect(x=index * 2, y=0, width=2, height=2) for index in range(1, 14)],
        ],
    )

    assert recognized[0].best.tile == "2m"
    assert recognized[13].best.tile == "1m"
    assert [candidate.tile for candidate in recognized[13].candidates] == ["1m", "2m"]


def test_low_confidence_tiles_filters_by_threshold() -> None:
    low = TileMatch(tile="1m", confidence=0.5, distance=0.5)
    high = TileMatch(tile="2m", confidence=0.95, distance=0.05)
    tiles = [
        RecognizedTile(
            region_index=0,
            region=Rect(x=0, y=0, width=1, height=1),
            best=low,
        ),
        RecognizedTile(
            region_index=1,
            region=Rect(x=1, y=0, width=1, height=1),
            best=high,
        ),
    ]

    assert [tile.best.tile for tile in low_confidence_tiles(tiles, min_confidence=0.9)] == ["1m"]


def test_recognition_margin_rejects_ambiguous_best_match() -> None:
    tiles = [
        RecognizedTile(
            region_index=0,
            region=Rect(x=0, y=0, width=1, height=1),
            best=TileMatch(tile="1m", confidence=0.95, distance=0.05),
            candidates=[
                TileMatch(tile="1m", confidence=0.95, distance=0.05),
                TileMatch(tile="2m", confidence=0.945, distance=0.055),
            ],
        )
    ]

    assert low_confidence_tiles(
        tiles,
        min_confidence=0.9,
        min_margin=0.02,
    ) == tiles


def test_capture_screen_image_uses_imagegrab(monkeypatch: pytest.MonkeyPatch) -> None:
    sentinel = object()

    class FakeImageGrab:
        @staticmethod
        def grab():
            return sentinel

    from mahjong_agent.sources import screen_recognizer

    monkeypatch.setattr(
        screen_recognizer,
        "_load_pillow_image_grab_module",
        lambda: FakeImageGrab,
    )

    assert capture_screen_image() is sentinel


def test_capture_out_saves_window_without_requiring_config(tmp_path, monkeypatch, capsys) -> None:
    pillow = pytest.importorskip("PIL.Image")
    from mahjong_agent.sources import screen_recognizer_cli

    image = pillow.new("RGB", (12, 8), color=(1, 2, 3))
    monkeypatch.setattr(
        screen_recognizer_cli,
        "capture_window_image",
        lambda *_args, **_kwargs: image,
    )
    output = tmp_path / "captures" / "window.png"

    exit_code = screen_recognizer_cli.main(
        ["--window-title", "game", "--capture-out", str(output)]
    )

    assert exit_code == 0
    assert output.exists()
    assert '"width": 12' in capsys.readouterr().out
    with pytest.raises(ValueError, match="closed image"):
        image.getpixel((0, 0))


def test_watch_saves_new_gate_failure_frame_and_closes_capture(
    tmp_path, monkeypatch, capsys
) -> None:
    import json

    pillow = pytest.importorskip("PIL.Image")
    from mahjong_agent.sources import screen_recognizer_cli

    templates = tmp_path / "templates"
    templates.mkdir()
    pillow.new("RGB", (2, 2), color=(255, 255, 255)).save(templates / "1m.png")
    config = tmp_path / "screen.json"
    config.write_text(
        """{
          "template_dir": "templates",
          "min_confidence": 0.9,
          "hand_regions": [{"x": 0, "y": 0, "width": 2, "height": 2}]
        }""",
        encoding="utf-8",
    )
    captured = [
        pillow.new("RGB", (2, 2), color=(0, 0, 0)),
        pillow.new("RGB", (2, 2), color=(0, 0, 0)),
    ]
    monkeypatch.setattr(
        screen_recognizer_cli,
        "capture_screen_image",
        lambda: captured.pop(0),
    )
    captured_images = list(captured)
    failures = tmp_path / "failures"

    exit_code = screen_recognizer_cli.main(
        [
            "--config", str(config),
            "--watch",
            "--max-frames", "2",
            "--emit-every-frame",
            "--compact",
            "--failure-capture-dir", str(failures),
        ]
    )

    decoder = json.JSONDecoder()
    output = capsys.readouterr().out
    payload, offset = decoder.raw_decode(output)
    second_payload, _ = decoder.raw_decode(output[offset:].lstrip())
    assert exit_code == 0
    assert payload["recognition_gate"]["passed"] is False
    assert second_payload["recognition_gate"]["passed"] is False
    assert "failure_capture" not in second_payload
    saved = failures / "failure_frame_000000.png"
    assert saved.exists()
    assert list(failures.glob("*.png")) == [saved]
    assert payload["failure_capture"] == str(saved.resolve())
    for image in captured_images:
        with pytest.raises(ValueError, match="closed image"):
            image.getpixel((0, 0))


def test_image_directory_qa_loads_once_and_can_require_all_gates(
    tmp_path, capsys
) -> None:
    import json

    pillow = pytest.importorskip("PIL.Image")
    from mahjong_agent.sources.screen_recognizer_cli import main

    templates = tmp_path / "templates"
    templates.mkdir()
    pillow.new("RGB", (2, 2), color=(255, 255, 255)).save(templates / "1m.png")
    images = tmp_path / "images"
    images.mkdir()
    pillow.new("RGB", (2, 2), color=(255, 255, 255)).save(images / "pass.png")
    pillow.new("RGB", (2, 2), color=(0, 0, 0)).save(images / "fail.png")
    config = tmp_path / "screen.json"
    config.write_text(
        """{
          "template_dir": "templates",
          "min_confidence": 0.9,
          "hand_regions": [{"x": 0, "y": 0, "width": 2, "height": 2}]
        }""",
        encoding="utf-8",
    )

    exit_code = main(
        [
            "--config", str(config),
            "--image-dir", str(images),
            "--require-all-gates",
        ]
    )

    report = json.loads(capsys.readouterr().out)
    assert exit_code == 1
    assert report["image_count"] == 2
    assert report["passed_count"] == 1
    assert report["failed_count"] == 1
    assert report["all_gates_passed"] is False
    assert report["ready_count"] == 1
    assert report["not_ready_count"] == 1
    assert report["all_observations_ready"] is False
    assert report["template_count"] == 1
    assert [case["path"] for case in report["cases"]] == ["fail.png", "pass.png"]
    assert report["cases"][0]["failed_region_indices"] == [0]
    assert report["cases"][0]["observation_ready"] is False
    assert report["cases"][0]["readiness_reason"] == "recognition_gate_failed"
    assert report["cases"][1]["observation_ready"] is True
    assert report["cases"][1]["readiness_reason"] == "ready"


def test_image_directory_qa_distinguishes_raw_gate_from_observation_readiness(
    tmp_path, capsys
) -> None:
    import json

    pillow = pytest.importorskip("PIL.Image")
    from mahjong_agent.sources.screen_recognizer_cli import main

    templates = tmp_path / "templates"
    templates.mkdir()
    pillow.new("RGB", (2, 2), color=(0, 0, 0)).save(
        templates / "empty.png"
    )
    images = tmp_path / "images"
    images.mkdir()
    pillow.new("RGB", (2, 2), color=(0, 0, 0)).save(images / "non-table.png")
    config = tmp_path / "screen.json"
    config.write_text(
        """{
          "template_dir": "templates",
          "min_confidence": 0.9,
          "hand_regions": [{"x": 0, "y": 0, "width": 2, "height": 2}]
        }""",
        encoding="utf-8",
    )

    exit_code = main(
        [
            "--config",
            str(config),
            "--image-dir",
            str(images),
            "--require-all-ready",
        ]
    )

    report = json.loads(capsys.readouterr().out)
    assert exit_code == 1
    assert report["all_gates_passed"] is True
    assert report["all_observations_ready"] is False
    assert report["cases"][0]["readiness_reason"] == (
        "unexpected_concealed_tile_count"
    )


def test_image_directory_qa_rejects_empty_directory(tmp_path, capsys) -> None:
    from mahjong_agent.sources.screen_recognizer_cli import main

    templates = tmp_path / "templates"
    templates.mkdir()
    config = tmp_path / "screen.json"
    config.write_text(
        '{"template_dir":"templates","hand_regions":[]}',
        encoding="utf-8",
    )
    images = tmp_path / "images"
    images.mkdir()

    exit_code = main(["--config", str(config), "--image-dir", str(images)])

    assert exit_code == 2
    assert "No supported images" in capsys.readouterr().err


def test_template_audit_reports_canonical_tile_face_coverage(tmp_path, capsys) -> None:
    import json

    pillow = pytest.importorskip("PIL.Image")
    from mahjong_agent.sources.screen_recognizer_cli import main

    templates = tmp_path / "templates"
    templates.mkdir()
    sample = pillow.new("RGB", (2, 2), color=(255, 255, 255))
    sample.save(templates / "1m.png")
    sample.save(templates / "1m__slot0.png")
    sample.save(templates / "empty.png")
    config = tmp_path / "screen.json"
    config.write_text(
        '{"template_dir":"templates","hand_regions":[]}',
        encoding="utf-8",
    )

    exit_code = main(["--config", str(config), "--template-audit"])

    report = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert report["template_file_count"] == 3
    assert report["tile_label_count"] == 1
    assert report["required_tile_label_count"] == 37
    assert report["present_tile_labels"] == ["1m"]
    assert "0m" in report["missing_tile_labels"]
    assert "C" in report["missing_tile_labels"]
    assert report["empty_template_present"] is True


def test_template_cli_slot_variants_also_create_one_portable_base(tmp_path) -> None:
    pillow = pytest.importorskip("PIL.Image")
    from mahjong_agent.sources.screen_template_cli import main as template_main

    source = tmp_path / "source.png"
    pillow.new("RGB", (4, 2), color=(10, 20, 30)).save(source)
    config = tmp_path / "screen.json"
    config.write_text(
        """{
          "template_dir": "templates",
          "hand_regions": [
            {"x": 0, "y": 0, "width": 2, "height": 2},
            {"x": 2, "y": 0, "width": 2, "height": 2}
          ]
        }""",
        encoding="utf-8",
    )

    exit_code = template_main(
        [
            "--config", str(config),
            "--source-image", str(source),
            "--labels", "1m,1m",
            "--slot-variants",
            "--overwrite",
        ]
    )

    assert exit_code == 0
    assert {path.name for path in (tmp_path / "templates").iterdir()} == {
        "1m.png",
        "1m__slot0.png",
        "1m__slot1.png",
    }


def test_template_cli_can_calibrate_one_exact_region_without_rewriting_prefix(
    tmp_path,
) -> None:
    pillow = pytest.importorskip("PIL.Image")
    from mahjong_agent.sources.screen_template_cli import main as template_main

    source = tmp_path / "source.png"
    image = pillow.new("RGB", (6, 2), color=(0, 0, 0))
    image.paste((10, 20, 30), (4, 0, 6, 2))
    image.save(source)
    config = tmp_path / "screen.json"
    config.write_text(
        """{
          "template_dir": "templates",
          "hand_regions": [
            {"x": 0, "y": 0, "width": 2, "height": 2},
            {"x": 2, "y": 0, "width": 2, "height": 2},
            {"x": 4, "y": 0, "width": 2, "height": 2}
          ]
        }""",
        encoding="utf-8",
    )

    exit_code = template_main(
        [
            "--config", str(config),
            "--source-image", str(source),
            "--labels", "1m",
            "--region-indices", "2",
            "--slot-variants",
        ]
    )

    assert exit_code == 0
    template_dir = tmp_path / "templates"
    assert {path.name for path in template_dir.iterdir()} == {
        "1m.png",
        "1m__slot2.png",
    }
    with pillow.open(template_dir / "1m__slot2.png") as saved:
        assert saved.getpixel((0, 0)) == (10, 20, 30)


def test_template_cli_can_add_tagged_slot_variant_without_replacing_base(
    tmp_path,
) -> None:
    pillow = pytest.importorskip("PIL.Image")
    from mahjong_agent.sources.screen_template_cli import main as template_main

    source = tmp_path / "source.png"
    pillow.new("RGB", (2, 2), color=(10, 20, 30)).save(source)
    templates = tmp_path / "templates"
    templates.mkdir()
    pillow.new("RGB", (2, 2), color=(1, 2, 3)).save(templates / "6s.png")
    config = tmp_path / "screen.json"
    config.write_text(
        """{
          "template_dir": "templates",
          "hand_regions": [
            {"x": 0, "y": 0, "width": 2, "height": 2}
          ]
        }""",
        encoding="utf-8",
    )

    exit_code = template_main(
        [
            "--config",
            str(config),
            "--source-image",
            str(source),
            "--labels",
            "6s",
            "--region-indices",
            "0",
            "--slot-variants",
            "--variant-tag",
            "20260715-game-check",
        ]
    )

    assert exit_code == 0
    assert {path.name for path in templates.iterdir()} == {
        "6s.png",
        "6s__slot0-20260715-game-check.png",
    }
    with pillow.open(templates / "6s.png") as base:
        assert base.getpixel((0, 0)) == (1, 2, 3)
    with pillow.open(
        templates / "6s__slot0-20260715-game-check.png"
    ) as variant:
        assert variant.getpixel((0, 0)) == (10, 20, 30)


def test_template_cli_rejects_variant_tag_without_slot_variants(
    tmp_path, capsys
) -> None:
    from mahjong_agent.sources.screen_template_cli import main as template_main

    config = tmp_path / "screen.json"
    config.write_text(
        '{"template_dir":"templates","hand_regions":[]}',
        encoding="utf-8",
    )

    exit_code = template_main(
        [
            "--config",
            str(config),
            "--labels",
            "6s",
            "--variant-tag",
            "20260715",
        ]
    )

    assert exit_code == 2
    assert "--variant-tag requires --slot-variants" in capsys.readouterr().err


def test_template_cli_rejects_region_index_label_count_mismatch(
    tmp_path, capsys
) -> None:
    from mahjong_agent.sources.screen_template_cli import main as template_main

    config = tmp_path / "screen.json"
    config.write_text(
        '{"template_dir":"templates","hand_regions":['
        '{"x":0,"y":0,"width":1,"height":1}]}',
        encoding="utf-8",
    )

    exit_code = template_main(
        ["--config", str(config), "--labels", "1m,2m", "--region-indices", "0"]
    )

    assert exit_code == 2
    assert "must match label count" in capsys.readouterr().err


def test_save_region_templates_from_source_image(tmp_path) -> None:
    pillow = pytest.importorskip("PIL.Image")
    image_path = tmp_path / "source.png"
    pillow.new("RGB", (4, 2), color=(10, 20, 30)).save(image_path)

    written = save_region_templates(
        labels=["1m", "2m"],
        regions=[
            Rect(x=0, y=0, width=2, height=2),
            Rect(x=2, y=0, width=2, height=2),
        ],
        output_dir=tmp_path / "templates",
        source_image_path=image_path,
    )

    assert [path.name for path in written] == ["1m.png", "2m.png"]
    assert all(path.exists() for path in written)


def test_save_region_templates_rejects_label_region_mismatch(tmp_path) -> None:
    with pytest.raises(ScreenRecognitionError, match="Label count"):
        save_region_templates(
            labels=["1m", "2m"],
            regions=[Rect(x=0, y=0, width=1, height=1)],
            output_dir=tmp_path,
        )


def test_image_recognition_reports_missing_pillow_cleanly(monkeypatch: pytest.MonkeyPatch) -> None:
    import builtins
    from mahjong_agent.sources import screen_recognizer

    real_import = builtins.__import__

    def fake_import(name: str, *args, **kwargs):
        if name == "PIL":
            raise ImportError("missing pillow")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)

    with pytest.raises(ScreenRecognitionError, match="Pillow is required"):
        screen_recognizer._load_pillow_image_module()


def test_watch_mode_refuses_live_posting(tmp_path, capsys) -> None:
    from mahjong_agent.sources.screen_recognizer_cli import main

    config_path = tmp_path / "screen.json"
    config_path.write_text(
        '{"template_dir":"templates","hand_regions":[]}',
        encoding="utf-8",
    )

    exit_code = main(
        [
            "--config",
            str(config_path),
            "--watch",
            "--post-live-url",
            "http://127.0.0.1:8000/sessions/test/live/events",
        ]
    )

    assert exit_code == 2
    assert "not supported with --watch" in capsys.readouterr().err


def test_low_confidence_result_refuses_live_post(monkeypatch) -> None:
    from mahjong_agent.sources import screen_recognizer_cli

    posted = False

    def fake_post(*_args, **_kwargs):
        nonlocal posted
        posted = True

    monkeypatch.setattr(screen_recognizer_cli, "_post_json", fake_post)
    payload = {
        "event": {"type": "start_kyoku"},
        "recognition": {"low_confidence": [{"region_index": 0}]},
    }

    with pytest.raises(ScreenRecognitionError, match="low-confidence"):
        screen_recognizer_cli._emit_payload(payload, "http://127.0.0.1/live")
    assert posted is False
