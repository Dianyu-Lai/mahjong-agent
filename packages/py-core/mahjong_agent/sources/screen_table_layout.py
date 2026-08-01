from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mahjong_agent.sources.screen_recognizer import Rect


TABLE_LAYOUT_SCHEMA = "screen_table_layout_v1"
TABLE_REGION_EVIDENCE_SCHEMA = "screen_table_region_evidence_v1"
REGION_KINDS = {"river", "meld"}
ROTATIONS = {0, 90, 180, 270}


@dataclass(frozen=True, slots=True)
class TableLayoutRegion:
    name: str
    kind: str
    seat: int
    rect: Rect
    rotation: int = 0
    row: int | None = None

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
    report_path = output / "evidence.report.json"
    existing = [path for path in [*targets, report_path] if path.exists()]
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
                    finally:
                        if normalized is not crop:
                            normalized.close()
                written.append(target)
                with image_module.open(target) as saved:
                    normalized_width, normalized_height = saved.size
                records.append(
                    {
                        **region.to_dict(),
                        "path": target.name,
                        "sha256": _sha256_file(target),
                        "normalized_width": normalized_width,
                        "normalized_height": normalized_height,
                    }
                )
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


def _atomic_json(path: Path, value: dict[str, Any]) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)
