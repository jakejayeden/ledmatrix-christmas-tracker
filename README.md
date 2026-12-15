# Christmas Tracker

A third-party [LEDMatrix](https://github.com/ChuckBuilds/LEDMatrix) plugin for a 256 x 32 RGB matrix. It composites a time-selected winter panorama with occasional distant bird flocks and shooting stars, with transparent falling snow in the foreground.

## Package assets

Place these files in `assets/`:

- `midnight.webp` - the midnight aurora scene
- `nighttime.webp` - the blue-hour night scene
- `sunrise.webp` - the sunrise scene
- `daytime.webp` - the daylight scene
- `sunset.webp` - the sunset scene
- `snow_particles_256x32_loop.gif` - transparent snowfall animation
- `shooting_stars_256x32.gif` - transparent animation containing four directional shooting-star passes
- `distant_bird_flocks_256x32.gif` - transparent animation containing four distant flock passes with different flight angles and formations, restricted to the top half of the panel

The plugin resizes the backgrounds and animation frames to the connected matrix dimensions with nearest-neighbour scaling. Shooting stars appear only during the midnight and nighttime schedule slots. Bird flocks appear only during sunrise, daytime and sunset. It randomly chooses a shooting-star direction and a bird-flock flight pattern. Birds are composited over the shooting stars and background, while snow is drawn in front of both.

## Background schedule (GMT/UTC)

| GMT time | Background |
|---|---|
| 00:00–01:00 | Midnight aurora |
| 01:00–07:30 | Nighttime |
| 07:30–09:00 | Sunrise |
| 09:00–15:30 | Daytime |
| 15:30–17:00 | Sunset |
| 17:00–00:00 | Nighttime |

Each interval includes its start and ends just before the next interval. At each boundary, the incoming scene crossfades over the previous scene for 20 minutes. The renderer blends corresponding precomposited RGB frames, keeping the snow and countdown text visually steady. It checks current UTC time every render, so the fade follows system clock corrections and the GMT schedule.

## Countdown

Centered text counts calendar days to **25 December 2026** in GMT (UTC). At **00:00 GMT on 25 December 2026**, it changes to `MERRY CHRISTMAS` and stays that way. The plugin reads the current UTC date from the Raspberry Pi's system clock on every render instead of decrementing a timer, so clock corrections are picked up without accumulating drift. Keep the Pi's network time synchronization enabled for an accurate clock; the plugin follows the system clock and does not maintain its own time offset.

The text sits directly over the animated scene, centered with a subtle one-pixel shadow for contrast.

## Install

Install the repository from the LEDMatrix Plugin Manager as a third-party plugin, or copy this repository into the LEDMatrix `plugin-repos/` directory. Enable **Christmas Tracker** in the Plugin Manager.

## Settings

- `enabled`: turns the display on; defaults to off.
- `display_duration`: rotation time in seconds; defaults to 15.
- `snow_speed`: animation speed multiplier from 0.25x to 3x; defaults to 1x.

## Compatibility

LEDMatrix 2.0.0 or newer. Pillow is provided by the LEDMatrix runtime.
