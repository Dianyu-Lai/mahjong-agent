from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from mahjong_agent.protocol.tiles import Tile


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
EMPTY_TILE_LABEL = "empty"
DEFAULT_SCORES = [25000, 25000, 25000, 25000]
_DPI_AWARENESS_SET = False


class ScreenRecognitionError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class WindowInfo:
    hwnd: int
    title: str
    rect: Rect

    def to_dict(self) -> dict[str, Any]:
        return {
            "hwnd": self.hwnd,
            "title": self.title,
            "rect": self.rect.to_dict(),
        }


@dataclass(frozen=True, slots=True)
class Rect:
    x: int
    y: int
    width: int
    height: int

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise ValueError(
                f"Rectangle dimensions must be positive, got {self.width}x{self.height}."
            )

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> Rect:
        return cls(
            x=int(raw["x"]),
            y=int(raw["y"]),
            width=int(raw["width"]),
            height=int(raw["height"]),
        )

    def box(self) -> tuple[int, int, int, int]:
        return (self.x, self.y, self.x + self.width, self.y + self.height)

    def to_dict(self) -> dict[str, int]:
        return {
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
        }


@dataclass(frozen=True, slots=True)
class TileMatch:
    tile: str
    confidence: float
    distance: float

    def to_dict(self) -> dict[str, float | str]:
        return {
            "tile": self.tile,
            "confidence": self.confidence,
            "distance": self.distance,
        }


@dataclass(frozen=True, slots=True)
class RecognizedTile:
    region_index: int
    region: Rect
    best: TileMatch
    candidates: list[TileMatch] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "region_index": self.region_index,
            "region": self.region.to_dict(),
            "best": self.best.to_dict(),
            "candidates": [candidate.to_dict() for candidate in self.candidates],
        }


@dataclass(frozen=True, slots=True)
class ScreenRecognitionConfig:
    template_dir: Path
    hand_regions: list[Rect]
    dora_regions: list[Rect] = field(default_factory=list)
    min_confidence: float = 0.88
    min_margin: float = 0.02
    actor: int = 0
    bakaze: str = "E"
    kyoku: int = 1
    honba: int = 0
    kyotaku: int = 0
    oya: int = 0
    scores: list[int] = field(default_factory=lambda: list(DEFAULT_SCORES))

    def __post_init__(self) -> None:
        if not 0.0 <= self.min_confidence <= 1.0:
            raise ValueError("min_confidence must be between 0 and 1.")
        if not 0.0 <= self.min_margin <= 1.0:
            raise ValueError("min_margin must be between 0 and 1.")
        if self.actor not in range(4):
            raise ValueError("actor must be between 0 and 3.")
        if self.oya not in range(4):
            raise ValueError("oya must be between 0 and 3.")
        if len(self.scores) != 4:
            raise ValueError("scores must contain exactly four values.")

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> ScreenRecognitionConfig:
        if not isinstance(raw, dict):
            raise ValueError("Screen recognition config must be a JSON object.")
        if not raw.get("template_dir"):
            raise ValueError("Screen recognition config requires template_dir.")
        return cls(
            template_dir=Path(raw["template_dir"]),
            hand_regions=[Rect.from_dict(item) for item in raw.get("hand_regions", [])],
            dora_regions=[Rect.from_dict(item) for item in raw.get("dora_regions", [])],
            min_confidence=float(raw.get("min_confidence", 0.88)),
            min_margin=float(raw.get("min_margin", 0.02)),
            actor=int(raw.get("actor", 0)),
            bakaze=str(raw.get("bakaze", "E")),
            kyoku=int(raw.get("kyoku", 1)),
            honba=int(raw.get("honba", 0)),
            kyotaku=int(raw.get("kyotaku", 0)),
            oya=int(raw.get("oya", 0)),
            scores=[int(score) for score in raw.get("scores", DEFAULT_SCORES)[:4]],
        )

    @classmethod
    def from_path(cls, path: str | Path) -> ScreenRecognitionConfig:
        config_path = Path(path)
        with config_path.open("r", encoding="utf-8") as file:
            raw = json.load(file)
        if not isinstance(raw, dict):
            raise ValueError("Screen recognition config must be a JSON object.")
        if not raw.get("template_dir"):
            raise ValueError("Screen recognition config requires template_dir.")
        template_dir = Path(raw["template_dir"])
        if not template_dir.is_absolute():
            raw["template_dir"] = str(
                (config_path.resolve().parent / template_dir).resolve()
            )
        return cls.from_dict(raw)


def build_grid_regions(
    *,
    x: int,
    y: int,
    width: int,
    height: int,
    count: int,
    gap: int = 0,
) -> list[Rect]:
    return [
        Rect(x=x + index * (width + gap), y=y, width=width, height=height)
        for index in range(count)
    ]


def build_start_kyoku_event(
    hand: list[str],
    *,
    config: ScreenRecognitionConfig,
    dora_marker: str | None = None,
) -> dict[str, Any]:
    _validate_tiles(hand)
    if dora_marker is not None:
        Tile.from_mjai(dora_marker)

    tehais = [[] for _ in range(4)]
    tehais[config.actor] = list(hand)
    event: dict[str, Any] = {
        "type": "start_kyoku",
        "bakaze": config.bakaze,
        "kyoku": config.kyoku,
        "honba": config.honba,
        "kyotaku": config.kyotaku,
        "oya": config.oya,
        "scores": list(config.scores),
        "tehais": tehais,
    }
    if dora_marker is not None:
        event["dora_marker"] = dora_marker
    return event


def recognize_hand_from_image(
    image_path: str | Path,
    config: ScreenRecognitionConfig,
) -> list[RecognizedTile]:
    recognizer = TemplateTileRecognizer.from_directory(config.template_dir)
    return recognizer.recognize_regions(image_path, config.hand_regions)


def recognize_hand_from_screen(
    config: ScreenRecognitionConfig,
    *,
    window_title: str | None = None,
) -> list[RecognizedTile]:
    recognizer = TemplateTileRecognizer.from_directory(config.template_dir)
    image = capture_window_image(window_title) if window_title else capture_screen_image()
    return recognizer.recognize_image(image, config.hand_regions)


def save_region_templates(
    *,
    labels: list[str],
    regions: list[Rect],
    output_dir: str | Path,
    source_image_path: str | Path | None = None,
    window_title: str | None = None,
    window_hwnd: int | None = None,
    overwrite: bool = False,
    filename_suffixes: list[str] | None = None,
) -> list[Path]:
    if len(labels) != len(regions):
        raise ScreenRecognitionError(
            f"Label count ({len(labels)}) must match region count ({len(regions)})."
        )
    _validate_template_labels(labels)
    if filename_suffixes is not None and len(filename_suffixes) != len(labels):
        raise ScreenRecognitionError(
            "Template filename suffix count must match label count."
        )

    image_module = _load_pillow_image_module()
    if source_image_path:
        image = image_module.open(source_image_path)
    elif window_title or window_hwnd is not None:
        image = capture_window_image(window_title, hwnd=window_hwnd)
    else:
        image = capture_screen_image()
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    written = []
    try:
        for index, (label, region) in enumerate(zip(labels, regions)):
            suffix = filename_suffixes[index] if filename_suffixes is not None else None
            if suffix is not None and (
                not suffix or not suffix.replace("-", "").isalnum()
            ):
                raise ScreenRecognitionError(
                    f"Unsafe template filename suffix: {suffix!r}."
                )
            stem = f"{label}__{suffix}" if suffix else label
            path = output_path / f"{stem}.png"
            if path.exists() and not overwrite:
                raise ScreenRecognitionError(
                    f"Template already exists: {path}. Pass --overwrite to replace it."
                )
            with image.crop(region.box()) as crop:
                crop.save(path)
            written.append(path)
        return written
    finally:
        close = getattr(image, "close", None)
        if close is not None:
            close()


def capture_screen_image() -> Any:
    image_grab = _load_pillow_image_grab_module()
    return image_grab.grab()


def capture_window_image(
    window_title: str | None = None,
    *,
    hwnd: int | None = None,
    activate: bool = False,
    method: str = "printwindow",
    client_only: bool = True,
) -> Any:
    if hwnd is None and window_title is None:
        raise ScreenRecognitionError("window_title or hwnd is required for window capture.")
    window = (
        find_window_by_hwnd(hwnd)
        if hwnd is not None
        else find_window_by_title(window_title or "")
    )
    if window.rect.x <= -10000 or window.rect.y <= -10000:
        raise ScreenRecognitionError(
            "Window appears minimized or off-screen and cannot be captured safely "
            f"without showing it: {window.title!r}"
        )
    if method == "printwindow":
        flags = 0x3 if client_only else 0x2
        return _capture_window_printwindow(window.hwnd, window.rect, flags=flags)
    if method != "bbox":
        raise ScreenRecognitionError(f"Unknown window capture method: {method!r}")
    if activate:
        activate_window(window.hwnd)
        time.sleep(0.2)
        window = find_window_by_hwnd(window.hwnd)
    image_grab = _load_pillow_image_grab_module()
    if client_only:
        bbox = _client_screen_box(window.hwnd)
    else:
        bbox = window.rect.box()
    return image_grab.grab(bbox=bbox)


def list_windows() -> list[WindowInfo]:
    user32 = _load_user32()
    windows: list[WindowInfo] = []

    enum_windows_proc = _window_enum_callback_type()

    def callback(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        title = _window_title(hwnd)
        if not title:
            return True
        rect = _window_rect(hwnd)
        if rect.width <= 0 or rect.height <= 0:
            return True
        windows.append(WindowInfo(hwnd=hwnd, title=title, rect=rect))
        return True

    user32.EnumWindows(enum_windows_proc(callback), 0)
    return windows


def find_window_by_title(title_contains: str) -> WindowInfo:
    title_contains = title_contains.casefold()
    matches = [
        window
        for window in list_windows()
        if title_contains in window.title.casefold()
    ]
    if not matches:
        raise ScreenRecognitionError(f"No visible window title contains: {title_contains!r}")
    return matches[0]


def find_window_by_hwnd(hwnd: int) -> WindowInfo:
    hwnd = int(hwnd)
    title = _window_title(hwnd)
    if not title:
        raise ScreenRecognitionError(f"No visible window found for hwnd={hwnd}.")
    return WindowInfo(hwnd=hwnd, title=title, rect=_window_rect(hwnd))


def activate_window(hwnd: int) -> None:
    user32 = _load_user32()
    user32.ShowWindow(hwnd, 9)
    user32.SetForegroundWindow(hwnd)


def recognized_tiles_to_hand(tiles: list[RecognizedTile]) -> list[str]:
    return [
        tile.best.tile
        for tile in sorted(tiles, key=lambda item: item.region_index)
        if tile.best.tile != EMPTY_TILE_LABEL
    ]


def low_confidence_tiles(
    tiles: list[RecognizedTile],
    *,
    min_confidence: float,
    min_margin: float = 0.0,
) -> list[RecognizedTile]:
    return [
        tile
        for tile in tiles
        if tile.best.confidence < min_confidence
        or (
            len(tile.candidates) >= 2
            and tile.best.confidence - tile.candidates[1].confidence < min_margin
        )
    ]


class TemplateTileRecognizer:
    def __init__(
        self,
        templates: dict[str, Any],
        template_labels: dict[str, str] | None = None,
        template_slots: dict[str, int | None] | None = None,
    ):
        if not templates:
            raise ScreenRecognitionError("No tile templates were loaded.")
        self.templates = templates
        self.template_labels = template_labels or {
            key: _template_label(key) for key in templates
        }
        self.template_slots = template_slots or {
            key: _template_slot(key) for key in templates
        }

    @classmethod
    def from_directory(cls, template_dir: str | Path) -> TemplateTileRecognizer:
        image_module = _load_pillow_image_module()
        templates: dict[str, Any] = {}
        template_labels: dict[str, str] = {}
        template_slots: dict[str, int | None] = {}
        for path in sorted(Path(template_dir).iterdir()):
            if path.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            template_key = path.stem
            tile = _template_label(template_key)
            try:
                _validate_template_label(tile)
            except ValueError as exc:
                raise ScreenRecognitionError(
                    "Template filename must be an mjai tile such as 1m.png or "
                    f"E.png, or {EMPTY_TILE_LABEL}.png: {path.name}"
                ) from exc
            with image_module.open(path) as image:
                templates[template_key] = _prepare_image(image)
                template_labels[template_key] = tile
                template_slots[template_key] = _template_slot(template_key)
        return cls(templates, template_labels, template_slots)

    def recognize_regions(
        self,
        image_path: str | Path,
        regions: list[Rect],
        *,
        candidate_count: int = 3,
    ) -> list[RecognizedTile]:
        image_module = _load_pillow_image_module()
        with image_module.open(image_path) as image:
            return self.recognize_image(
                image,
                regions,
                candidate_count=candidate_count,
            )

    def recognize_image(
        self,
        image: Any,
        regions: list[Rect],
        *,
        candidate_count: int = 3,
    ) -> list[RecognizedTile]:
        if candidate_count < 1:
            raise ValueError("candidate_count must be at least 1.")
        recognized = []
        for index, region in enumerate(regions):
            crop = _prepare_image(image.crop(region.box()))
            best_by_tile: dict[str, TileMatch] = {}
            for template_key, template in self.templates.items():
                template_slot = self.template_slots[template_key]
                if template_slot is not None and template_slot != index:
                    continue
                tile = self.template_labels[template_key]
                match = match_template(tile=tile, sample=crop, template=template)
                previous = best_by_tile.get(tile)
                if previous is None or match.distance < previous.distance:
                    best_by_tile[tile] = match
            matches = list(best_by_tile.values())
            matches.sort(key=lambda item: item.distance)
            recognized.append(
                RecognizedTile(
                    region_index=index,
                    region=region,
                    best=matches[0],
                    candidates=matches[:candidate_count],
                )
            )
        return recognized


def match_template(*, tile: str, sample: Any, template: Any) -> TileMatch:
    sample = _resize_like(sample, template)
    if sample.size[0] <= 0 or sample.size[1] <= 0 or sample.size != template.size:
        raise ScreenRecognitionError("Sample and template image sizes are incompatible.")

    image_chops, image_stat = _load_pillow_comparison_modules()
    difference = image_chops.difference(sample, template)
    rms = float(image_stat.Stat(difference).rms[0])
    distance = (rms / 255.0) ** 2
    confidence = max(0.0, min(1.0, 1.0 - distance))
    return TileMatch(tile=tile, confidence=confidence, distance=distance)


def _validate_tiles(tiles: list[str]) -> None:
    for tile in tiles:
        Tile.from_mjai(tile)


def _validate_template_label(label: str) -> None:
    if label != EMPTY_TILE_LABEL:
        Tile.from_mjai(label)


def _template_label(stem: str) -> str:
    return stem.split("__", 1)[0]


def _template_slot(stem: str) -> int | None:
    parts = stem.split("__", 1)
    if len(parts) != 2 or not parts[1].startswith("slot"):
        return None
    slot_text = parts[1][4:].split("-", 1)[0]
    return int(slot_text) if slot_text.isdigit() else None


def _validate_template_labels(labels: list[str]) -> None:
    for label in labels:
        _validate_template_label(label)


def _load_pillow_image_module() -> Any:
    try:
        from PIL import Image
    except ImportError as exc:
        raise ScreenRecognitionError(
            "Pillow is required for screen image recognition. Install it with: pip install Pillow"
        ) from exc
    return Image


@lru_cache(maxsize=1)
def _load_pillow_comparison_modules() -> tuple[Any, Any]:
    try:
        from PIL import ImageChops, ImageStat
    except ImportError as exc:
        raise ScreenRecognitionError(
            "Pillow is required for screen image recognition. Install it with: pip install Pillow"
        ) from exc
    return ImageChops, ImageStat


def _load_pillow_image_grab_module() -> Any:
    try:
        from PIL import ImageGrab
    except ImportError as exc:
        raise ScreenRecognitionError(
            "Pillow ImageGrab is required for live screen capture. Install Pillow "
            "and run on a desktop session."
        ) from exc
    return ImageGrab


def _load_user32() -> Any:
    if sys.platform != "win32":
        raise ScreenRecognitionError(
            "Window-specific capture is currently supported on Windows only."
        )
    import ctypes
    from ctypes import wintypes

    _enable_dpi_awareness()
    user32 = ctypes.windll.user32
    user32.EnumWindows.restype = wintypes.BOOL
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.c_void_p]
    user32.GetWindowRect.restype = wintypes.BOOL
    user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.c_void_p]
    user32.GetClientRect.restype = wintypes.BOOL
    user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.c_void_p]
    user32.ClientToScreen.restype = wintypes.BOOL
    user32.GetWindowDC.argtypes = [wintypes.HWND]
    user32.GetWindowDC.restype = wintypes.HDC
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    user32.ReleaseDC.restype = ctypes.c_int
    user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, ctypes.c_uint]
    user32.PrintWindow.restype = wintypes.BOOL
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindow.restype = wintypes.BOOL
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.restype = wintypes.BOOL
    return user32


def _enable_dpi_awareness() -> None:
    global _DPI_AWARENESS_SET
    if _DPI_AWARENESS_SET or sys.platform != "win32":
        return

    import ctypes

    try:
        # PER_MONITOR_AWARE_V2. This makes GetWindowRect/PrintWindow dimensions
        # match physical pixels on high-DPI displays.
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
    _DPI_AWARENESS_SET = True


def _load_gdi32() -> Any:
    if sys.platform != "win32":
        raise ScreenRecognitionError(
            "Window-specific capture is currently supported on Windows only."
        )
    import ctypes
    from ctypes import wintypes

    gdi32 = ctypes.windll.gdi32
    gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi32.CreateCompatibleDC.restype = wintypes.HDC
    gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
    gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
    gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    gdi32.SelectObject.restype = wintypes.HGDIOBJ
    gdi32.GetBitmapBits.argtypes = [wintypes.HBITMAP, ctypes.c_long, ctypes.c_void_p]
    gdi32.GetBitmapBits.restype = ctypes.c_long
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.DeleteObject.restype = wintypes.BOOL
    gdi32.DeleteDC.argtypes = [wintypes.HDC]
    gdi32.DeleteDC.restype = wintypes.BOOL
    return gdi32


def _capture_window_printwindow(hwnd: int, rect: Rect, *, flags: int = 0x3) -> Any:
    import ctypes

    image_module = _load_pillow_image_module()
    user32 = _load_user32()
    gdi32 = _load_gdi32()
    width = rect.width
    height = rect.height
    if width <= 0 or height <= 0:
        raise ScreenRecognitionError(f"Window has invalid capture size: {width}x{height}.")

    hdc_window = user32.GetWindowDC(hwnd)
    if not hdc_window:
        raise ScreenRecognitionError(f"Failed to get window DC for hwnd={hwnd}.")
    hdc_mem = gdi32.CreateCompatibleDC(hdc_window)
    bitmap = gdi32.CreateCompatibleBitmap(hdc_window, width, height)
    old_object = None
    try:
        if not hdc_mem or not bitmap:
            raise ScreenRecognitionError(f"Failed to allocate capture bitmap for hwnd={hwnd}.")
        old_object = gdi32.SelectObject(hdc_mem, bitmap)
        # 0x1 is PW_CLIENTONLY. 0x2 is PW_RENDERFULLCONTENT.
        ok = user32.PrintWindow(hwnd, hdc_mem, flags)
        if not ok:
            raise ScreenRecognitionError(
                f"PrintWindow failed for hwnd={hwnd}; the app may block background capture."
            )

        buffer_size = width * height * 4
        buffer = ctypes.create_string_buffer(buffer_size)
        copied = gdi32.GetBitmapBits(bitmap, buffer_size, buffer)
        if copied != buffer_size:
            raise ScreenRecognitionError(
                f"Captured bitmap size mismatch: expected {buffer_size}, got {copied}."
            )
        return image_module.frombuffer(
            "RGB",
            (width, height),
            buffer,
            "raw",
            "BGRX",
            0,
            1,
        ).copy()
    finally:
        if old_object:
            gdi32.SelectObject(hdc_mem, old_object)
        if bitmap:
            gdi32.DeleteObject(bitmap)
        if hdc_mem:
            gdi32.DeleteDC(hdc_mem)
        user32.ReleaseDC(hwnd, hdc_window)


def _crop_window_client(image: Any, hwnd: int) -> Any:
    window_rect = _window_rect(hwnd)
    left, top, right, bottom = _client_screen_box(hwnd)
    crop_box = (
        left - window_rect.x,
        top - window_rect.y,
        right - window_rect.x,
        bottom - window_rect.y,
    )
    return image.crop(crop_box)


def _client_screen_box(hwnd: int) -> tuple[int, int, int, int]:
    import ctypes
    from ctypes import wintypes

    user32 = _load_user32()

    class NativeRect(ctypes.Structure):
        _fields_ = [
            ("left", ctypes.c_long),
            ("top", ctypes.c_long),
            ("right", ctypes.c_long),
            ("bottom", ctypes.c_long),
        ]

    rect = NativeRect()
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
        raise ScreenRecognitionError(f"Failed to read client rect for hwnd={hwnd}.")
    point = wintypes.POINT(0, 0)
    if not user32.ClientToScreen(hwnd, ctypes.byref(point)):
        raise ScreenRecognitionError(f"Failed to convert client origin for hwnd={hwnd}.")
    return (
        int(point.x + rect.left),
        int(point.y + rect.top),
        int(point.x + rect.right),
        int(point.y + rect.bottom),
    )


def _window_enum_callback_type() -> Any:
    import ctypes
    from ctypes import wintypes

    return ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)


def _window_title(hwnd: int) -> str:
    user32 = _load_user32()
    length = user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""

    import ctypes

    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, length + 1)
    return buffer.value


def _window_rect(hwnd: int) -> Rect:
    user32 = _load_user32()

    import ctypes

    class NativeRect(ctypes.Structure):
        _fields_ = [
            ("left", ctypes.c_long),
            ("top", ctypes.c_long),
            ("right", ctypes.c_long),
            ("bottom", ctypes.c_long),
        ]

    native_rect = NativeRect()
    if not user32.GetWindowRect(hwnd, ctypes.byref(native_rect)):
        raise ScreenRecognitionError(f"Failed to read window rect for hwnd={hwnd}.")
    return Rect(
        x=int(native_rect.left),
        y=int(native_rect.top),
        width=int(native_rect.right - native_rect.left),
        height=int(native_rect.bottom - native_rect.top),
    )


def _prepare_image(image: Any) -> Any:
    return image.convert("L")


def _resize_like(sample: Any, template: Any) -> Any:
    if sample.size == template.size:
        return sample
    resampling = getattr(getattr(type(template), "Resampling", None), "BILINEAR", None)
    if resampling is None:
        resampling = 2
    return sample.resize(template.size, resampling)
