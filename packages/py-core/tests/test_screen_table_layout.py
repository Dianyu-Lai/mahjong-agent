import hashlib
import json
from pathlib import Path

import pytest

from mahjong_agent.sources.screen_table_layout import (
    ScreenTableLayout,
    audit_river_truth_manifest,
    extract_table_region_evidence,
    load_river_truth_manifest,
)


Image = pytest.importorskip("PIL.Image")
REAL_LAYOUT = (
    Path(__file__).parents[1]
    / "examples"
    / "screen_table_layout.riichi-city-2586x1530.v0.json"
)


def test_table_layout_rejects_duplicate_region_names() -> None:
    raw = _layout_dict()
    raw["regions"].append(dict(raw["regions"][0]))

    with pytest.raises(ValueError, match="names must be unique"):
        ScreenTableLayout.from_dict(raw)


def test_table_layout_rejects_invalid_rotation_and_bounds() -> None:
    raw = _layout_dict()
    raw["regions"][0]["rotation"] = 45
    with pytest.raises(ValueError, match="rotation"):
        ScreenTableLayout.from_dict(raw)

    raw = _layout_dict()
    raw["regions"][0]["x"] = 39
    with pytest.raises(ValueError, match="exceeds image bounds"):
        ScreenTableLayout.from_dict(raw)


def test_real_layout_covers_two_rows_for_four_rivers_and_confirmed_melds() -> None:
    layout = ScreenTableLayout.from_path(REAL_LAYOUT)
    river_regions = {
        (region.seat, region.row): region
        for region in layout.regions
        if region.kind == "river"
    }
    meld_seats = {
        region.seat for region in layout.regions if region.kind == "meld"
    }

    assert set(river_regions) == {
        (seat, row) for seat in range(4) for row in range(2)
    }
    assert {
        key: region.rotation for key, region in river_regions.items()
    } == {
        (0, 0): 0,
        (0, 1): 0,
        (1, 0): 270,
        (1, 1): 270,
        (2, 0): 180,
        (2, 1): 180,
        (3, 0): 90,
        (3, 1): 90,
    }
    assert meld_seats == {0, 1}
    assert all(len(region.slots) == 6 for region in river_regions.values())


def test_table_layout_rejects_invalid_slot_grid() -> None:
    raw = _layout_dict()
    raw["regions"][0]["slot_grid"] = {
        "x": 0,
        "y": 0,
        "width": 5,
        "height": 10,
        "count": 5,
    }
    with pytest.raises(ValueError, match="exactly 6 slots"):
        ScreenTableLayout.from_dict(raw)

    raw = _layout_dict()
    raw["regions"][0]["slot_grid"] = {
        "x": 0,
        "y": 0,
        "width": 6,
        "height": 11,
        "count": 6,
    }
    with pytest.raises(ValueError, match="normalized region bounds"):
        ScreenTableLayout.from_dict(raw)


def test_extract_table_region_evidence_rotates_and_hashes(
    tmp_path: Path,
) -> None:
    source = tmp_path / "table.png"
    image = Image.new("RGB", (40, 30), "black")
    image.paste("red", (2, 3, 12, 8))
    image.save(source)
    image.close()
    config = tmp_path / "layout.json"
    raw = _layout_dict()
    raw["regions"][0]["height"] = 6
    raw["regions"][0]["slot_grid"] = {
        "x": 0,
        "y": 0,
        "width": 6,
        "height": 10,
        "count": 6,
    }
    config.write_text(json.dumps(raw), encoding="utf-8")

    report = extract_table_region_evidence(
        source,
        config,
        tmp_path / "evidence",
    )
    record = report["regions"][0]
    crop = tmp_path / "evidence" / record["path"]

    assert record["normalized_width"] == 6
    assert record["normalized_height"] == 10
    assert record["sha256"] == hashlib.sha256(crop.read_bytes()).hexdigest()
    assert len(record["slots"]) == 6
    for index, slot in enumerate(record["slots"]):
        slot_path = tmp_path / "evidence" / slot["path"]
        assert slot["index"] == index
        assert slot["sha256"] == hashlib.sha256(slot_path.read_bytes()).hexdigest()
    assert report["source_image"]["sha256"]
    assert Path(report["report_path"]).is_file()
    with Image.open(crop) as normalized:
        assert normalized.getpixel((2, 2)) == (255, 0, 0)


def test_river_truth_manifest_audits_occluded_slots(tmp_path: Path) -> None:
    image = tmp_path / "table.png"
    Image.new("RGB", (40, 30), "black").save(image)
    layout = tmp_path / "layout.json"
    raw_layout = _layout_dict()
    raw_layout["regions"][0]["height"] = 6
    raw_layout["regions"][0]["slot_grid"] = {
        "x": 0,
        "y": 0,
        "width": 6,
        "height": 10,
        "count": 6,
    }
    layout.write_text(json.dumps(raw_layout), encoding="utf-8")
    manifest = tmp_path / "truth.json"
    manifest.write_text(
        json.dumps(
            {
                "schema": "screen_river_truth_manifest_v1",
                "session_id": "synthetic-river",
                "source": {"label_provenance": "synthetic"},
                "image": image.name,
                "layout": layout.name,
                "regions": [
                    {
                        "seat": 1,
                        "row": 0,
                        "expected_slots": [
                            "1m",
                            "empty",
                            "occluded",
                            "P",
                            "5p",
                            "5pr",
                        ],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    loaded = load_river_truth_manifest(manifest)
    audit = audit_river_truth_manifest(manifest)

    assert loaded.session_id == "synthetic-river"
    assert audit["summary"] == {
        "region_count": 1,
        "slot_count": 6,
        "tile_slots": 4,
        "empty_slots": 1,
        "occluded_slots": 1,
        "recognition_evaluable_slots": 5,
        "complete_truth": False,
    }


def test_river_truth_manifest_rejects_invalid_label(tmp_path: Path) -> None:
    image = tmp_path / "table.png"
    Image.new("RGB", (40, 30), "black").save(image)
    layout = tmp_path / "layout.json"
    raw_layout = _layout_dict()
    raw_layout["regions"][0]["height"] = 6
    raw_layout["regions"][0]["slot_grid"] = {
        "x": 0,
        "y": 0,
        "width": 6,
        "height": 10,
        "count": 6,
    }
    layout.write_text(json.dumps(raw_layout), encoding="utf-8")
    manifest = tmp_path / "truth.json"
    manifest.write_text(
        json.dumps(
            {
                "schema": "screen_river_truth_manifest_v1",
                "session_id": "synthetic-river",
                "source": {"label_provenance": "synthetic"},
                "image": image.name,
                "layout": layout.name,
                "regions": [
                    {
                        "seat": 1,
                        "row": 0,
                        "expected_slots": [
                            "1m",
                            "empty",
                            "occluded",
                            "P",
                            "5p",
                            "not-a-tile",
                        ],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Invalid river truth label"):
        load_river_truth_manifest(manifest)


def test_extract_table_region_evidence_refuses_overwrite(
    tmp_path: Path,
) -> None:
    source = tmp_path / "table.png"
    image = Image.new("RGB", (40, 30), "black")
    image.save(source)
    image.close()
    config = tmp_path / "layout.json"
    config.write_text(json.dumps(_layout_dict()), encoding="utf-8")
    output = tmp_path / "evidence"
    extract_table_region_evidence(source, config, output)

    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        extract_table_region_evidence(source, config, output)


def _layout_dict() -> dict:
    return {
        "schema": "screen_table_layout_v1",
        "image_width": 40,
        "image_height": 30,
        "regions": [
            {
                "name": "right-river",
                "kind": "river",
                "seat": 1,
                "row": 0,
                "x": 2,
                "y": 3,
                "width": 10,
                "height": 5,
                "rotation": 90,
            }
        ],
    }
