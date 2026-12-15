"""Christmas Tracker: time-scheduled winter scenes with animated snowfall."""

from __future__ import annotations

import time
import random
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image, ImageDraw, ImageFont, ImageSequence
from src.plugin_system.base_plugin import BasePlugin


class ChristmasTrackerPlugin(BasePlugin):
    """Display time-selected winter scenery with looped falling snow."""

    needs_high_fps = True
    BACKGROUND_FILES = {
        "midnight": "midnight.webp",
        "nighttime": "nighttime.webp",
        "sunrise": "sunrise.webp",
        "daytime": "daytime.webp",
        "sunset": "sunset.webp",
    }
    SNOW_FILE = "snow_particles_256x32_loop.gif"
    STAR_FILE = "shooting_stars_256x32.gif"
    BIRDS_FILE = "distant_bird_flocks_256x32.gif"
    STAR_VARIANT_COUNT = 4
    STAR_FRAMES_PER_VARIANT = 12
    BIRD_VARIANT_COUNT = 4
    BIRD_FRAMES_PER_VARIANT = 24
    CHRISTMAS_DATE_GMT = date(2026, 12, 25)

    def __init__(self, plugin_id, config, display_manager, cache_manager, plugin_manager):
        super().__init__(plugin_id, config, display_manager, cache_manager, plugin_manager)
        self.snow_speed = float(config.get("snow_speed", 1.0))
        self.display_duration = float(config.get("display_duration", 15))
        self.panel_size = (int(display_manager.width), int(display_manager.height))
        self.frames_by_background: Dict[str, List[Image.Image]] = {}
        self.display_frames_by_background: Dict[str, List[Image.Image]] = {}
        self.frame_delays: List[float] = []
        self.backgrounds: Dict[str, Image.Image] = {}
        self.snow_frames: List[Image.Image] = []
        self.star_variants: List[List[Image.Image]] = []
        self.star_frame_delay = 1.0 / 12.0
        self.star_variant_index = -1
        self.star_frame_index = 0
        self.last_star_frame_time = time.monotonic()
        self.rng = random.Random()
        self.next_star_at = time.monotonic() + self.rng.uniform(5.0, 18.0)
        self.bird_variants: List[List[Image.Image]] = []
        self.bird_frame_delay = 1.0 / 12.0
        self.bird_variant_index = -1
        self.bird_frame_index = 0
        self.last_bird_frame_time = time.monotonic()
        self.next_birds_at = time.monotonic() + self.rng.uniform(12.0, 30.0)
        self.frame_index = 0
        self.last_frame_time = time.monotonic()
        self.background_name = ""
        self.countdown_days = 0
        self.countdown_label = ""
        self._load_frames()

    @property
    def assets_dir(self) -> Path:
        return Path(__file__).resolve().parent / "assets"

    def _load_frames(self) -> None:
        """Precompose RGB frames, matching the original working renderer."""
        target_size = self.panel_size
        backgrounds: Dict[str, Image.Image] = {}
        for name, filename in self.BACKGROUND_FILES.items():
            path = self.assets_dir / filename
            try:
                with Image.open(path) as source:
                    image = source.convert("RGBA")
                if image.size != target_size:
                    image = image.resize(target_size, Image.Resampling.NEAREST)
                backgrounds[name] = image
            except Exception:
                self.logger.exception("Unable to load background '%s' from %s", name, path)

        if not backgrounds:
            self.logger.error("No Christmas Tracker background images could be loaded")
            return

        self.backgrounds = backgrounds

        if "nighttime" not in backgrounds:
            fallback = next(iter(backgrounds.values()))
            self.logger.warning("Nighttime background unavailable; using a loaded scene as fallback")
            backgrounds["nighttime"] = fallback
        for name in self.BACKGROUND_FILES:
            if name not in backgrounds:
                self.logger.warning("Background '%s' unavailable; using nighttime as fallback", name)
                backgrounds[name] = backgrounds["nighttime"]

        snow_frames: List[Image.Image] = []
        delays: List[float] = []
        snow_path = self.assets_dir / self.SNOW_FILE
        try:
            with Image.open(snow_path) as animation:
                for frame in ImageSequence.Iterator(animation):
                    overlay = frame.convert("RGBA")
                    if overlay.size != target_size:
                        overlay = overlay.resize(target_size, Image.Resampling.NEAREST)
                    snow_frames.append(overlay)
                    duration_ms = max(20, int(frame.info.get("duration", 80)))
                    delays.append(duration_ms / 1000.0)
        except Exception:
            self.logger.exception("Unable to load snow animation from %s", snow_path)

        if not snow_frames:
            # Keep the scene visible if the optional animation file is damaged.
            snow_frames = [Image.new("RGBA", target_size, (0, 0, 0, 0))]
            delays = [1.0]

        self.snow_frames = snow_frames

        # Shooting stars are decorative and optional: a missing or malformed GIF
        # must never prevent the background and snowfall from rendering.
        star_path = self.assets_dir / self.STAR_FILE
        try:
            with Image.open(star_path) as animation:
                star_frames = []
                star_delays = []
                for frame in ImageSequence.Iterator(animation):
                    overlay = frame.convert("RGBA")
                    if overlay.size != target_size:
                        overlay = overlay.resize(target_size, Image.Resampling.NEAREST)
                    star_frames.append(overlay)
                    star_delays.append(max(20, int(frame.info.get("duration", 83))) / 1000.0)
            expected = self.STAR_VARIANT_COUNT * self.STAR_FRAMES_PER_VARIANT
            if len(star_frames) >= expected:
                self.star_variants = [
                    star_frames[i:i + self.STAR_FRAMES_PER_VARIANT]
                    for i in range(0, expected, self.STAR_FRAMES_PER_VARIANT)
                ]
                self.star_frame_delay = sum(star_delays[:expected]) / expected
            else:
                self.logger.warning("Shooting-star GIF has %s frames; expected at least %s",
                                    len(star_frames), expected)
        except Exception:
            self.logger.exception("Unable to load optional shooting-star animation from %s", star_path)

        # Like the stars, the flock layer is optional and must not affect the
        # normal background/snow renderer if its asset cannot be loaded.
        birds_path = self.assets_dir / self.BIRDS_FILE
        try:
            with Image.open(birds_path) as animation:
                bird_frames = []
                bird_delays = []
                for frame in ImageSequence.Iterator(animation):
                    overlay = frame.convert("RGBA")
                    if overlay.size != target_size:
                        overlay = overlay.resize(target_size, Image.Resampling.NEAREST)
                    bird_frames.append(overlay)
                    bird_delays.append(max(20, int(frame.info.get("duration", 83))) / 1000.0)
            expected = self.BIRD_VARIANT_COUNT * self.BIRD_FRAMES_PER_VARIANT
            if len(bird_frames) >= expected:
                self.bird_variants = [
                    bird_frames[i:i + self.BIRD_FRAMES_PER_VARIANT]
                    for i in range(0, expected, self.BIRD_FRAMES_PER_VARIANT)
                ]
                self.bird_frame_delay = sum(bird_delays[:expected]) / expected
            else:
                self.logger.warning("Bird-flock GIF has %s frames; expected at least %s",
                                    len(bird_frames), expected)
        except Exception:
            self.logger.exception("Unable to load optional distant bird-flock animation from %s",
                                  birds_path)

        try:
            self.frames_by_background = {
                name: [Image.alpha_composite(background, snow).convert("RGB")
                       for snow in snow_frames]
                for name, background in backgrounds.items()
            }
            self.frame_delays = delays
            self.frame_index = 0
            self.last_frame_time = time.monotonic()
            self._refresh_time_display(force=True)
            self.logger.info(
                "Loaded %s backgrounds at %sx%s with %s snow frames",
                len(backgrounds), *target_size, len(snow_frames)
            )
            if self.star_variants:
                self.logger.info("Loaded %s shooting-star directions", len(self.star_variants))
            if self.bird_variants:
                self.logger.info("Loaded %s distant bird-flock patterns", len(self.bird_variants))
        except Exception:
            self.logger.exception("Unable to prepare Christmas Tracker frames")
            self.frames_by_background = {}
            self.display_frames_by_background = {}
            self.frame_delays = []

    def _draw_countdown(self, frame: Image.Image, label: str) -> Image.Image:
        """Draw centered countdown text directly onto the precomposited RGB frame."""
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
        text_x = (width - text_width) // 2 - bbox[0]
        text_y = (height - text_height) // 2 - bbox[1]
        draw.text((text_x + 1, text_y + 1), label, font=font, fill=(0, 0, 0, 220))
        draw.text((text_x, text_y), label, font=font, fill=(255, 249, 229, 255))
        return canvas.convert("RGB")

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

    @staticmethod
    def _background_transition_for_gmt(now_utc: datetime) -> tuple[str, str, float]:
        """Return old scene, incoming scene and progress for a 20-minute fade."""
        second_of_day = (
            now_utc.hour * 3600 + now_utc.minute * 60 + now_utc.second
            + now_utc.microsecond / 1_000_000
        )
        transitions = (
            (0, "nighttime", "midnight"),
            (3600, "midnight", "nighttime"),
            (27000, "nighttime", "sunrise"),
            (32400, "sunrise", "daytime"),
            (55800, "daytime", "sunset"),
            (61200, "sunset", "nighttime"),
        )
        start, previous, incoming = transitions[0]
        for transition in transitions:
            if second_of_day < transition[0]:
                break
            start, previous, incoming = transition

        progress = min(1.0, max(0.0, (second_of_day - start) / (20 * 60)))
        if progress >= 1.0:
            return incoming, incoming, 1.0
        return previous, incoming, progress

    def _refresh_time_display(self, now_utc: datetime = None, force: bool = False) -> None:
        """Read GMT time/date on each render, without accumulating timer drift."""
        now_utc = now_utc or datetime.now(timezone.utc)
        self.background_name = self._background_for_gmt(now_utc)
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
            self.display_frames_by_background = {
                name: [self._draw_countdown(frame, label) for frame in frames]
                for name, frames in self.frames_by_background.items()
            }

    def update(self) -> None:
        """Assets are local; there is no network update."""

    def display(self, force_clear=False) -> None:
        if not self.frames_by_background:
            self.display_manager.clear()
            self.display_manager.update_display()
            return

        now_utc = datetime.now(timezone.utc)
        self._refresh_time_display(now_utc)
        previous_background, incoming_background, fade_progress = (
            self._background_transition_for_gmt(now_utc)
        )
        frames = self.display_frames_by_background.get(self.background_name)
        if not frames:
            frames = self.frames_by_background.get(self.background_name, [])
        if not frames:
            self.display_manager.clear()
            self.display_manager.update_display()
            return

        self.frame_index %= len(frames)
        delay = self.frame_delays[min(self.frame_index, len(self.frame_delays) - 1)]
        delay /= max(0.25, self.snow_speed)
        now = time.monotonic()
        if now - self.last_frame_time >= delay:
            steps = max(1, int((now - self.last_frame_time) / delay))
            self.frame_index = (self.frame_index + steps) % len(frames)
            self.last_frame_time += steps * delay

        previous_frames = self.display_frames_by_background.get(previous_background, [])
        incoming_frames = self.display_frames_by_background.get(incoming_background, [])
        if not previous_frames:
            previous_frames = self.frames_by_background.get(previous_background, [])
        if not incoming_frames:
            incoming_frames = self.frames_by_background.get(incoming_background, [])

        if previous_background == incoming_background or fade_progress >= 1.0:
            frame = incoming_frames[self.frame_index]
        else:
            # Blend matching precomposited RGB frames. Snow and text are the same
            # in both lists, so they stay visually steady above the changing scene.
            frame = Image.blend(previous_frames[self.frame_index],
                                incoming_frames[self.frame_index], fade_progress)

        if self.background_name in ("midnight", "nighttime"):
            star = self._update_shooting_star(now)
        else:
            # End an in-progress pass at the scene boundary and wait before
            # starting another when a night slot returns.
            self.star_variant_index = -1
            self.next_star_at = now + self.rng.uniform(5.0, 18.0)
            star = None

        if self.background_name in ("sunrise", "daytime", "sunset"):
            birds = self._update_birds(now)
        else:
            self.bird_variant_index = -1
            self.next_birds_at = now + self.rng.uniform(12.0, 30.0)
            birds = None
        if star is not None or birds is not None:
            # Compose only while a decorative overlay is visible. This keeps the established
            # fast RGB path untouched for normal snowfall frames.
            if previous_background == incoming_background or fade_progress >= 1.0:
                background = self.backgrounds[incoming_background]
            else:
                background = Image.blend(self.backgrounds[previous_background],
                                         self.backgrounds[incoming_background], fade_progress)
            scene = background
            if star is not None:
                scene = Image.alpha_composite(scene, star)
            if birds is not None:
                scene = Image.alpha_composite(scene, birds)
            scene = Image.alpha_composite(scene, self.snow_frames[self.frame_index])
            frame = self._draw_countdown(scene, self.countdown_label)

        self.display_manager.image.paste(frame, (0, 0))
        self.display_manager.update_display()

    def _update_shooting_star(self, now: float) -> Optional[Image.Image]:
        """Occasionally play one random directional pass beneath the snow."""
        if not self.star_variants:
            return None
        if self.star_variant_index < 0:
            if now < self.next_star_at:
                return None
            self.star_variant_index = self.rng.randrange(len(self.star_variants))
            self.star_frame_index = 0
            self.last_star_frame_time = now

        variant = self.star_variants[self.star_variant_index]
        elapsed = now - self.last_star_frame_time
        if elapsed >= self.star_frame_delay:
            steps = int(elapsed / self.star_frame_delay)
            self.star_frame_index += steps
            self.last_star_frame_time += steps * self.star_frame_delay
        if self.star_frame_index >= len(variant):
            self.star_variant_index = -1
            self.next_star_at = now + self.rng.uniform(8.0, 28.0)
            return None
        return variant[self.star_frame_index]

    def _update_birds(self, now: float) -> Optional[Image.Image]:
        """Play an occasional randomly chosen distant flock pass."""
        if not self.bird_variants:
            return None
        if self.bird_variant_index < 0:
            if now < self.next_birds_at:
                return None
            self.bird_variant_index = self.rng.randrange(len(self.bird_variants))
            self.bird_frame_index = 0
            self.last_bird_frame_time = now

        variant = self.bird_variants[self.bird_variant_index]
        elapsed = now - self.last_bird_frame_time
        if elapsed >= self.bird_frame_delay:
            steps = int(elapsed / self.bird_frame_delay)
            self.bird_frame_index += steps
            self.last_bird_frame_time += steps * self.bird_frame_delay
        if self.bird_frame_index >= len(variant):
            self.bird_variant_index = -1
            self.next_birds_at = now + self.rng.uniform(30.0, 75.0)
            return None
        return variant[self.bird_frame_index]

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
            "frame_count": len(self.frame_delays),
            "frame_index": self.frame_index,
            "snow_speed": self.snow_speed,
            "background": self.background_name,
            "countdown_days": self.countdown_days,
            "countdown_label": self.countdown_label,
        })
        return info

    def cleanup(self) -> None:
        self.frames_by_background.clear()
        self.display_frames_by_background.clear()
        self.frame_delays.clear()
        self.backgrounds.clear()
        self.snow_frames.clear()
        self.star_variants.clear()
        self.bird_variants.clear()
        super().cleanup()
