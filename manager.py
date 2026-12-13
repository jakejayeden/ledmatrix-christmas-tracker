"""Christmas Tracker: composite a bundled winter scene and transparent snow GIF."""

from __future__ import annotations

import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from PIL import Image, ImageDraw, ImageFont, ImageSequence
from src.plugin_system.base_plugin import BasePlugin


class ChristmasTrackerPlugin(BasePlugin):
    """Display a static winter panorama with looped falling snow."""

    needs_high_fps = True
    BACKGROUND_FILE = "nighttime.webp"
    SNOW_FILE = "snow_particles_256x32_loop.gif"
    CHRISTMAS_DATE_GMT = date(2026, 12, 25)

    def __init__(self, plugin_id, config, display_manager, cache_manager, plugin_manager):
        super().__init__(plugin_id, config, display_manager, cache_manager, plugin_manager)
        self.snow_speed = float(config.get("snow_speed", 1.0))
        self.display_duration = float(config.get("display_duration", 30))
        self.frames: List[Image.Image] = []
        self.frame_delays: List[float] = []
        self.display_frames: List[Image.Image] = []
        self.frame_index = 0
        self.last_frame_time = time.monotonic()
        self.countdown_days = 0
        self.countdown_label = ""
        self._load_frames()

    @property
    def assets_dir(self) -> Path:
        return Path(__file__).resolve().parent / "assets"

    def _load_frames(self) -> None:
        background_path = self.assets_dir / self.BACKGROUND_FILE
        snow_path = self.assets_dir / self.SNOW_FILE
        if not background_path.is_file() or not snow_path.is_file():
            self.logger.error("Missing Christmas Tracker image assets: %s / %s", background_path, snow_path)
            return

        try:
            target_size = (int(self.display_manager.width), int(self.display_manager.height))
            with Image.open(background_path) as source:
                background = source.convert("RGBA")
            if background.size != target_size:
                background = background.resize(target_size, Image.Resampling.NEAREST)

            frames: List[Image.Image] = []
            delays: List[float] = []
            with Image.open(snow_path) as animation:
                for frame in ImageSequence.Iterator(animation):
                    overlay = frame.convert("RGBA")
                    if overlay.size != target_size:
                        overlay = overlay.resize(target_size, Image.Resampling.NEAREST)
                    # The matrix buffer is RGB; flatten the opaque composite once
                    # here so every display update is a cheap mode-matched paste.
                    frames.append(Image.alpha_composite(background, overlay).convert("RGB"))
                    duration_ms = max(20, int(frame.info.get("duration", 80)))
                    delays.append(duration_ms / 1000.0)

            if not frames:
                raise ValueError("snow animation has no frames")
            self.frames = frames
            self.frame_delays = delays
            self.frame_index = 0
            self.last_frame_time = time.monotonic()
            self._refresh_countdown(force=True)
            self.logger.info("Loaded Christmas scene at %sx%s with %s snow frames",
                             *target_size, len(frames))
        except Exception:
            self.logger.exception("Unable to load Christmas Tracker assets")
            self.frames = []
            self.frame_delays = []
            self.display_frames = []

    def _draw_countdown(self, frame: Image.Image, label: str) -> Image.Image:
        """Draw a centered, legible countdown on one precomposited frame."""
        canvas = frame.convert("RGBA")
        draw = ImageDraw.Draw(canvas, "RGBA")
        width, height = canvas.size
        font = getattr(self.display_manager, "small_font", None) or ImageFont.load_default()
        bbox = draw.textbbox((0, 0), label, font=font)
        text_width = bbox[2] - bbox[0]

        if text_width > width - 20:
            font = getattr(self.display_manager, "extra_small_font", None) or ImageFont.load_default()
            bbox = draw.textbbox((0, 0), label, font=font)
            text_width = bbox[2] - bbox[0]

        text_height = bbox[3] - bbox[1]
        band_height = min(height, text_height + 6)
        band_top = (height - band_height) // 2
        draw.rounded_rectangle(
            (4, band_top, width - 5, band_top + band_height - 1),
            radius=3,
            fill=(2, 10, 25, 205),
            outline=(135, 194, 235, 150),
            width=1,
        )
        text_x = (width - text_width) // 2 - bbox[0]
        text_y = (height - text_height) // 2 - bbox[1]
        draw.text((text_x, text_y), label, font=font, fill=(255, 249, 229, 255))
        return canvas.convert("RGB")

    def _refresh_countdown(self, force: bool = False) -> None:
        """Read the live GMT date, so clock corrections never accumulate as timer drift."""
        today_gmt = datetime.now(timezone.utc).date()
        self.countdown_days = max(0, (self.CHRISTMAS_DATE_GMT - today_gmt).days)
        unit = "DAY" if self.countdown_days == 1 else "DAYS"
        label = f"{self.countdown_days} {unit} TILL CHRISTMAS"
        if force or label != self.countdown_label:
            self.countdown_label = label
            self.display_frames = [self._draw_countdown(frame, label) for frame in self.frames]

    def update(self) -> None:
        """Assets are local and precomposited at load; there is no network update."""

    def display(self, force_clear=False) -> None:
        if not self.frames:
            self.display_manager.clear()
            self.display_manager.update_display()
            return

        # Re-read system UTC each render instead of decrementing a saved counter.
        # OS time synchronization corrections are reflected immediately.
        self._refresh_countdown()
        now = time.monotonic()
        delay = self.frame_delays[self.frame_index] / max(0.25, self.snow_speed)
        if now - self.last_frame_time >= delay:
            steps = max(1, int((now - self.last_frame_time) / delay))
            self.frame_index = (self.frame_index + steps) % len(self.frames)
            self.last_frame_time += steps * delay

        self.display_manager.image.paste(self.display_frames[self.frame_index], (0, 0))
        self.display_manager.update_display()

    def validate_config(self) -> bool:
        if not super().validate_config():
            return False
        speed = self.config.get("snow_speed", 1.0)
        if not isinstance(speed, (int, float)) or not 0.25 <= speed <= 3:
            self.logger.error("snow_speed must be between 0.25 and 3")
            return False
        return True

    def get_display_duration(self) -> float:
        return self.display_duration

    def get_info(self) -> Dict[str, Any]:
        info = super().get_info()
        info.update({
            "frame_count": len(self.frames),
            "frame_index": self.frame_index,
            "snow_speed": self.snow_speed,
            "countdown_days": self.countdown_days,
            "countdown_label": self.countdown_label,
        })
        return info

    def cleanup(self) -> None:
        self.frames.clear()
        self.display_frames.clear()
        self.frame_delays.clear()
        super().cleanup()
