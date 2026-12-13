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
    BACKGROUND_FILES = {
        "midnight": "midnight.webp",
        "nighttime": "nighttime.webp",
        "sunrise": "sunrise.webp",
        "daytime": "daytime.webp",
        "sunset": "sunset.webp",
    }
    SNOW_FILE = "snow_particles_256x32_loop.gif"
    CHRISTMAS_DATE_GMT = date(2026, 12, 25)

    def __init__(self, plugin_id, config, display_manager, cache_manager, plugin_manager):
        super().__init__(plugin_id, config, display_manager, cache_manager, plugin_manager)
        self.snow_speed = float(config.get("snow_speed", 1.0))
        self.display_duration = float(config.get("display_duration", 30))
        self.backgrounds: Dict[str, Image.Image] = {}
        self.snow_frames: List[Image.Image] = []
        self.frame_delays: List[float] = []
        self.frame_index = 0
        self.last_frame_time = time.monotonic()
        self.background_name = ""
        self.panel_size = (int(display_manager.width), int(display_manager.height))
        self.countdown_overlay = Image.new("RGBA", self.panel_size, (0, 0, 0, 0))
        self.countdown_days = 0
        self.countdown_label = ""
        self._load_frames()

    @property
    def assets_dir(self) -> Path:
        return Path(__file__).resolve().parent / "assets"

    def _load_frames(self) -> None:
        snow_path = self.assets_dir / self.SNOW_FILE
        background_paths = {
            name: self.assets_dir / filename
            for name, filename in self.BACKGROUND_FILES.items()
        }
        missing = [str(path) for path in [*background_paths.values(), snow_path] if not path.is_file()]
        if missing:
            self.logger.error("Missing Christmas Tracker image assets: %s", ", ".join(missing))
            return

        try:
            target_size = (int(self.display_manager.width), int(self.display_manager.height))
            backgrounds: Dict[str, Image.Image] = {}
            for name, path in background_paths.items():
                with Image.open(path) as source:
                    background = source.convert("RGBA")
                if background.size != target_size:
                    background = background.resize(target_size, Image.Resampling.NEAREST)
                backgrounds[name] = background

            snow_frames: List[Image.Image] = []
            delays: List[float] = []
            with Image.open(snow_path) as animation:
                for frame in ImageSequence.Iterator(animation):
                    overlay = frame.convert("RGBA")
                    if overlay.size != target_size:
                        overlay = overlay.resize(target_size, Image.Resampling.NEAREST)
                    snow_frames.append(overlay)
                    duration_ms = max(20, int(frame.info.get("duration", 80)))
                    delays.append(duration_ms / 1000.0)

            if not snow_frames:
                raise ValueError("snow animation has no frames")
            self.backgrounds = backgrounds
            self.snow_frames = snow_frames
            self.frame_delays = delays
            self.frame_index = 0
            self.last_frame_time = time.monotonic()
            self._refresh_time_display(force=True)
            self.logger.info("Loaded %s backgrounds at %sx%s with %s snow frames",
                             len(backgrounds), *target_size, len(snow_frames))
        except Exception:
            self.logger.exception("Unable to load Christmas Tracker assets")
            self.backgrounds = {}
            self.snow_frames = []
            self.frame_delays = []

    def _make_countdown_overlay(self, label: str) -> Image.Image:
        """Draw the centered text layer above both the background and snow."""
        canvas = Image.new("RGBA", self.panel_size, (0, 0, 0, 0))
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
        text_x = (width - text_width) // 2 - bbox[0]
        text_y = (height - text_height) // 2 - bbox[1]
        # A one-pixel shadow keeps the lettering readable without a backing box.
        draw.text((text_x + 1, text_y + 1), label, font=font, fill=(0, 0, 0, 220))
        draw.text((text_x, text_y), label, font=font, fill=(255, 249, 229, 255))
        # Keep alpha so this overlay can be composited over the RGBA scene.
        return canvas

    @staticmethod
    def _background_for_gmt(now_utc: datetime) -> str:
        """Choose the background for the current GMT time slot."""
        minute = now_utc.hour * 60 + now_utc.minute
        if minute < 60:
            return "midnight"
        if minute < 450:
            return "nighttime"
        if minute < 540:
            return "sunrise"
        if minute < 930:
            return "daytime"
        if minute < 1020:
            return "sunset"
        return "nighttime"

    def _refresh_time_display(self, now_utc: datetime = None, force: bool = False) -> None:
        """Read GMT time/date on each render, without accumulating timer drift."""
        now_utc = now_utc or datetime.now(timezone.utc)
        background_name = self._background_for_gmt(now_utc)
        today_gmt = now_utc.date()
        if today_gmt >= self.CHRISTMAS_DATE_GMT:
            self.countdown_days = 0
            label = "MERRY CHRISTMAS"
        else:
            self.countdown_days = (self.CHRISTMAS_DATE_GMT - today_gmt).days
            unit = "DAY" if self.countdown_days == 1 else "DAYS"
            label = f"{self.countdown_days} {unit} TILL CHRISTMAS"
        if force or label != self.countdown_label:
            self.countdown_label = label
            self.countdown_overlay = self._make_countdown_overlay(label)
        self.background_name = background_name

    def update(self) -> None:
        """Assets are local; there is no network update."""

    def display(self, force_clear=False) -> None:
        if not self.backgrounds or not self.snow_frames:
            self.display_manager.clear()
            self.display_manager.update_display()
            return

        # Re-read system UTC each render instead of decrementing a saved counter.
        # OS time synchronization corrections are reflected immediately.
        now_utc = datetime.now(timezone.utc)
        self._refresh_time_display(now_utc)
        now = time.monotonic()
        delay = self.frame_delays[self.frame_index] / max(0.25, self.snow_speed)
        if now - self.last_frame_time >= delay:
            steps = max(1, int((now - self.last_frame_time) / delay))
            self.frame_index = (self.frame_index + steps) % len(self.snow_frames)
            self.last_frame_time += steps * delay

        scene = self.backgrounds[self.background_name]
        scene = Image.alpha_composite(scene, self.snow_frames[self.frame_index])
        scene = Image.alpha_composite(scene, self.countdown_overlay)
        self.display_manager.image.paste(scene.convert("RGB"), (0, 0))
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
            "frame_count": len(self.snow_frames),
            "frame_index": self.frame_index,
            "snow_speed": self.snow_speed,
            "background": self.background_name,
            "countdown_days": self.countdown_days,
            "countdown_label": self.countdown_label,
        })
        return info

    def cleanup(self) -> None:
        self.backgrounds.clear()
        self.snow_frames.clear()
        self.frame_delays.clear()
        super().cleanup()
