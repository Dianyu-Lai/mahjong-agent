from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.sources.screen_recognizer import Rect


TABLE_LAYOUT_SCHEMA = "screen_table_layout_v1"
TABLE_REGION_EVIDENCE_SCHEMA = "screen_table_region_evidence_v1"
RIVER_TRUTH_MANIFEST_SCHEMA = "screen_river_truth_manifest_v1"
RIVER_TRUTH_AUDIT_SCHEMA = "screen_river_truth_audit_v1"
REGION_KINDS = {"river", "meld"}
ROTATIONS = {0, 90, 180, 270}
SPECIAL_TRUTH_LABELS = {"empty", "occluded"}


@dataclass(frozen=True, slots=True)
class TableLayoutRegion:
    name: str
    kind: str
    seat: int
    rect: Rect
    rotation: int = 0
    row: int | None = None
    slots: tuple[Rect, ...] = ()

    def __post_init__(self) -> None:
        if not self.name or not self.name.replace("-", "").isalnum():
            raise ValueError(
                "Table layout region name must contain only letters, "
                "digits, and hyphens."
            )
        if self.kind not in REGION_KINDS:
            raise ValueError(
                f"Table layout region kind must be one of {sorted(REGION_KINDS)}."
            )
        if self.seat not in range(4):
            raise ValueError("Table layout region seat must be in [0, 4).")
        if self.rotation not in ROTATIONS:
            raise ValueError(
                f"Table layout rotation must be one of {sorted(ROTATIONS)}."
            )
        if self.kind == "river" and self.row not in range(3):
            raise ValueError("River layout region row must be 0, 1, or 2.")
        if self.kind == "meld" and self.row is not None:
            raise ValueError("Meld layout regions cannot declare a river row.")
        if self.kind == "meld" and self.slots:
            raise ValueError("Meld layout regions cannot declare river slots.")
        if self.slots and len(self.slots) != 6:
            raise ValueError("River layout regions must declare exactly 6 slots.")
        normalized_width, normalized_height = self.normalized_size
        for index, slot in enumerate(self.slots):
            if (
                slot.x < 0
                or slot.y < 0
                or slot.x + slot.width > normalized_width
                or slot.y + slot.height > normalized_height
            ):
                raise ValueError(
                    f"River slot {index} in {self.name!r} exceeds normalized "
                    "region bounds."
                )

    @property
    def normalized_size(self) -> tuple[int, int]:
        if self.rotation in {90, 270}:
            return self.rect.height, self.rect.width
        return self.rect.width, self.rect.height

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> TableLayoutRegion:
        if not isinstance(raw, dict):
            raise ValueError("Each table layout region must be an object.")
        return cls(
            name=str(raw.get("name", "")),
            kind=str(raw.get("kind", "")),
            seat=int(raw.get("seat", -1)),
            rect=Rect.from_dict(raw),
            rotation=int(raw.get("rotation", 0)),
            row=int(raw["row"]) if "row" in raw else None,
            slots=_slot_rects_from_raw(raw),
        )

    def to_dict(self) -> dict[str, Any]:
        result = {
            "name": self.name,
            "kind": self.kind,
            "seat": self.seat,
            **self.rect.to_dict(),
            "rotation": self.rotation,
        }
        if self.row is not None:
            result["row"] = self.row
        if self.slots:
            result["slots"] = [slot.to_dict() for slot in self.slots]
        return result


@dataclass(frozen=True, slots=True)
class ScreenTableLayout:
    image_width: int
    image_height: int
    regions: tuple[TableLayoutRegion, ...]
    schema: str = TABLE_LAYOUT_SCHEMA

    def __post_init__(self) -> None:
        if self.schema != TABLE_LAYOUT_SCHEMA:
            raise ValueError(
                f"Table layout schema must be {TABLE_LAYOUT_SCHEMA}."
            )
        if self.image_width <= 0 or self.image_height <= 0:
            raise ValueError("Table layout image dimensions must be positive.")
        if not self.regions:
            raise ValueError("Table layout requires at least one region.")
        names = [region.name for region in self.regions]
        if len(set(names)) != len(names):
            raise ValueError("Table layout region names must be unique.")
        for region in self.regions:
            if (
                region.rect.x < 0
                or region.rect.y < 0
                or region.rect.x + region.rect.width > self.image_width
                or region.rect.y + region.rect.height > self.image_height
            ):
                raise ValueError(
                    f"Table layout region {region.name!r} exceeds image bounds."
                )

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> ScreenTableLayout:
        if not isinstance(raw, dict):
            raise ValueError("Table layout config must be an object.")
        raw_regions = raw.get("regions")
        if not isinstance(raw_regions, list):
            raise ValueError("Table layout config requires a regions list.")
        return cls(
            schema=str(raw.get("schema", "")),
            image_width=int(raw.get("image_width", 0)),
            image_height=int(raw.get("image_height", 0)),
            regions=tuple(
                TableLayoutRegion.from_dict(region) for region in raw_regions
            ),
        )

    @classmethod
    def from_path(cls, path: str | Path) -> ScreenTableLayout:
        config_path = Path(path).expanduser().resolve()
        return cls.from_dict(
            json.loads(config_path.read_text(encoding="utf-8"))
        )


@dataclass(frozen=True, slots=True)
class RiverTruthRegion:
    seat: int
    row: int
    expected_slots: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ScreenRiverTruthManifest:
    path: Path
    session_id: str
    source: dict[str, Any]
    image_path: Path
    layout_path: Path
    regions: tuple[RiverTruthRegion, ...]
    schema: str = RIVER_TRUTH_MANIFEST_SCHEMA


def load_river_truth_manifest(
    path: str | Path,
) -> ScreenRiverTruthManifest:
    manifest_path = Path(path).expanduser().resolve()
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("River truth manifest must be a JSON object.")
    if raw.get("schema") != RIVER_TRUTH_MANIFEST_SCHEMA:
        raise ValueError(
            f"River truth manifest schema must be {RIVER_TRUTH_MANIFEST_SCHEMA}."
        )
    session_id = raw.get("session_id")
    source = raw.get("source")
    if not isinstance(session_id, str) or not session_id:
        raise ValueError("River truth manifest requires session_id.")
    if not isinstance(source, dict) or not source:
        raise ValueError("River truth manifest requires source metadata.")
    image_path = _resolve_manifest_file(
        manifest_path, raw.get("image"), field="image"
    )
    layout_path = _resolve_manifest_file(
        manifest_path, raw.get("layout"), field="layout"
    )
    layout = ScreenTableLayout.from_path(layout_path)
    raw_regions = raw.get("regions")
    if not isinstance(raw_regions, list) or not raw_regions:
        raise ValueError("River truth manifest requires regions.")

    regions: list[RiverTruthRegion] = []
    seen: set[tuple[int, int]] = set()
    for raw_region in raw_regions:
        if not isinstance(raw_region, dict):
            raise ValueError("River truth regions must be objects.")
        seat = int(raw_region.get("seat", -1))
        row = int(raw_region.get("row", -1))
        key = (seat, row)
        if key in seen:
            raise ValueError(f"Duplicate river truth region: seat={seat}, row={row}.")
        seen.add(key)
        expected_raw = raw_region.get("expected_slots")
        if not isinstance(expected_raw, list) or not all(
            isinstance(label, str) for label in expected_raw
        ):
            raise ValueError(
                f"River truth region seat={seat}, row={row} requires string slots."
            )
        expected_slots = tuple(expected_raw)
        for label in expected_slots:
            _validate_truth_label(label)
        regions.append(
            RiverTruthRegion(
                seat=seat,
                row=row,
                expected_slots=expected_slots,
            )
        )

    layout_regions = {
        (region.seat, int(region.row)): region
        for region in layout.regions
        if region.kind == "river" and region.slots
    }
    if set(seen) != set(layout_regions):
        raise ValueError(
            "River truth regions must exactly match slotted layout rivers."
        )
    for region in regions:
        layout_region = layout_regions[(region.seat, region.row)]
        if len(region.expected_slots) != len(layout_region.slots):
            raise ValueError(
                f"River truth seat={region.seat}, row={region.row} has "
                f"{len(region.expected_slots)} labels for "
                f"{len(layout_region.slots)} slots."
            )

    return ScreenRiverTruthManifest(
        path=manifest_path,
        session_id=session_id,
        source=source,
        image_path=image_path,
        layout_path=layout_path,
        regions=tuple(regions),
    )


def audit_river_truth_manifest(path: str | Path) -> dict[str, Any]:
    manifest = load_river_truth_manifest(path)
    image_module = _load_pillow_image_module()
    layout = ScreenTableLayout.from_path(manifest.layout_path)
    with image_module.open(manifest.image_path) as image:
        if image.size != (layout.image_width, layout.image_height):
            raise ValueError(
                "River truth image dimensions do not match the table layout."
            )
    labels = [
        label
        for region in manifest.regions
        for label in region.expected_slots
    ]
    empty_slots = labels.count("empty")
    occluded_slots = labels.count("occluded")
    return {
        "schema": RIVER_TRUTH_AUDIT_SCHEMA,
        "session_id": manifest.session_id,
        "source": manifest.source,
        "manifest": {
            "path": str(manifest.path),
            "sha256": _sha256_file(manifest.path),
        },
        "image": {
            "path": str(manifest.image_path),
            "sha256": _sha256_file(manifest.image_path),
            "width": layout.image_width,
            "height": layout.image_height,
        },
        "layout": {
            "path": str(manifest.layout_path),
            "sha256": _sha256_file(manifest.layout_path),
        },
        "summary": {
            "region_count": len(manifest.regions),
            "slot_count": len(labels),
            "tile_slots": len(labels) - empty_slots - occluded_slots,
            "empty_slots": empty_slots,
            "occluded_slots": occluded_slots,
            "recognition_evaluable_slots": len(labels) - occluded_slots,
            "complete_truth": occluded_slots == 0,
        },
        "regions": [
            {
                "seat": region.seat,
                "row": region.row,
                "expected_slots": list(region.expected_slots),
            }
            for region in manifest.regions
        ],
    }


def extract_table_region_evidence(
    image_path: str | Path,
    config_path: str | Path,
    output_dir: str | Path,
    *,
    overwrite: bool = False,
) -> dict[str, Any]:
    source = Path(image_path).expanduser().resolve()
    config = Path(config_path).expanduser().resolve()
    output = Path(output_dir).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Table evidence image not found: {source}")
    if not config.is_file():
        raise FileNotFoundError(f"Table layout config not found: {config}")

    layout = ScreenTableLayout.from_path(config)
    targets = [
        output / f"{index:02d}-{region.kind}-seat{region.seat}-{region.name}.png"
        for index, region in enumerate(layout.regions)
    ]
    slot_targets = {
        region.name: [
            output
            / (
                f"{index:02d}-{region.kind}-seat{region.seat}-"
                f"{region.name}-slot{slot_index}.png"
            )
            for slot_index, _slot in enumerate(region.slots)
        ]
        for index, region in enumerate(layout.regions)
        if region.slots
    }
    report_path = output / "evidence.report.json"
    all_slot_targets = [
        path for region_targets in slot_targets.values() for path in region_targets
    ]
    existing = [
        path
        for path in [*targets, *all_slot_targets, report_path]
        if path.exists()
    ]
    if existing and not overwrite:
        raise FileExistsError(
            f"Refusing to overwrite table evidence: {existing[0]}"
        )

    image_module = _load_pillow_image_module()
    output.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    records = []
    with image_module.open(source) as image:
        if image.size != (layout.image_width, layout.image_height):
            raise ValueError(
                "Table evidence image dimensions do not match layout: "
                f"image={image.size[0]}x{image.size[1]}, "
                f"layout={layout.image_width}x{layout.image_height}."
            )
        try:
            for region, target in zip(layout.regions, targets):
                with image.crop(region.rect.box()) as crop:
                    normalized = _rotate_exact(crop, region.rotation)
                    try:
                        normalized.save(target)
                        written.append(target)
                        normalized_width, normalized_height = normalized.size
                        slot_records = []
                        for slot_index, (slot, slot_target) in enumerate(
                            zip(region.slots, slot_targets.get(region.name, []))
                        ):
                            with normalized.crop(slot.box()) as slot_crop:
                                slot_crop.save(slot_target)
                            written.append(slot_target)
                            slot_records.append(
                                {
                                    "index": slot_index,
                                    **slot.to_dict(),
                                    "path": slot_target.name,
                                    "sha256": _sha256_file(slot_target),
                                }
                            )
                    finally:
                        if normalized is not crop:
                            normalized.close()
                record = {
                    **region.to_dict(),
                    "path": target.name,
                    "sha256": _sha256_file(target),
                    "normalized_width": normalized_width,
                    "normalized_height": normalized_height,
                }
                if slot_records:
                    record["slots"] = slot_records
                records.append(record)
        except Exception:
            for path in written:
                path.unlink(missing_ok=True)
            raise

    report = {
        "schema": TABLE_REGION_EVIDENCE_SCHEMA,
        "source_image": {
            "path": str(source),
            "sha256": _sha256_file(source),
            "width": layout.image_width,
            "height": layout.image_height,
        },
        "layout_config": {
            "path": str(config),
            "sha256": _sha256_file(config),
            "schema": layout.schema,
        },
        "regions": records,
    }
    _atomic_json(report_path, report)
    return {**report, "report_path": str(report_path)}


def _rotate_exact(image: Any, rotation: int) -> Any:
    if rotation == 0:
        return image
    transpose = _load_pillow_image_module().Transpose
    operation = {
        90: transpose.ROTATE_90,
        180: transpose.ROTATE_180,
        270: transpose.ROTATE_270,
    }[rotation]
    return image.transpose(operation)


def _load_pillow_image_module() -> Any:
    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError(
            "Pillow is required for table-region evidence extraction."
        ) from exc
    return Image


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve_manifest_file(
    manifest_path: Path,
    value: Any,
    *,
    field: str,
) -> Path:
    if not isinstance(value, str) or not value:
        raise ValueError(f"River truth manifest requires {field}.")
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = manifest_path.parent / path
    resolved = path.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(
            f"River truth manifest {field} not found: {resolved}"
        )
    return resolved


def _slot_rects_from_raw(raw: dict[str, Any]) -> tuple[Rect, ...]:
    raw_slots = raw.get("slots")
    raw_grid = raw.get("slot_grid")
    if raw_slots is not None and raw_grid is not None:
        raise ValueError("River layout cannot declare both slots and slot_grid.")
    if raw_slots is not None:
        if not isinstance(raw_slots, list):
            raise ValueError("River layout slots must be a list.")
        return tuple(Rect.from_dict(slot) for slot in raw_slots)
    if raw_grid is None:
        return ()
    if not isinstance(raw_grid, dict):
        raise ValueError("River layout slot_grid must be an object.")
    count = int(raw_grid.get("count", 0))
    if count <= 0:
        raise ValueError("River layout slot_grid count must be positive.")
    outer = Rect.from_dict(raw_grid)
    slots = []
    for index in range(count):
        left = outer.x + (outer.width * index) // count
        right = outer.x + (outer.width * (index + 1)) // count
        slots.append(
            Rect(
                x=left,
                y=outer.y,
                width=right - left,
                height=outer.height,
            )
        )
    return tuple(slots)


def _validate_truth_label(label: str) -> None:
    if label in SPECIAL_TRUTH_LABELS:
        return
    try:
        Tile.from_mjai(label)
    except ValueError as exc:
        raise ValueError(f"Invalid river truth label: {label!r}.") from exc


def _atomic_json(path: Path, value: dict[str, Any]) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)
