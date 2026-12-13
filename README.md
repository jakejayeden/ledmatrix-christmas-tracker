# Christmas Tracker

A third-party [LEDMatrix](https://github.com/ChuckBuilds/LEDMatrix) plugin for a 256 x 32 RGB matrix. It composites a time-selected winter panorama with transparent falling snow and loops the animation continuously.

## Package assets

Place these files in `assets/`:

- `midnight.webp` - the midnight aurora scene
- `nighttime.webp` - the blue-hour night scene
- `sunrise.webp` - the sunrise scene
- `daytime.webp` - the daylight scene
- `sunset.webp` - the sunset scene
- `snow_particles_256x32_loop.gif` - transparent snowfall animation

The plugin resizes the backgrounds and snow frames to the connected matrix dimensions with nearest-neighbour scaling, then composites the snow over the selected background.

## Background schedule (GMT/UTC)

| GMT time | Background |
|---|---|
| 00:00-01:00 | Midnight aurora |
| 01:00-07:30 | Nighttime |
| 07:30-09:00 | Sunrise |
| 09:00-15:30 | Daytime |
| 15:30-17:00 | Sunset |
| 17:00-00:00 | Nighttime |

Each interval includes its start and ends just before the next interval. At each boundary, the incoming background fades over the previous one for 20 minutes. Snow and countdown text are composited above the blended backgrounds, and the previous scene is no longer used after the fade completes. The plugin checks current UTC time every render, so it follows system clock corrections and keeps the fade aligned with the GMT schedule.

## Countdown

Centered text counts calendar days to **25 December 2026** in GMT (UTC). At **00:00 GMT on 25 December 2026**, it changes to `MERRY CHRISTMAS` and stays that way. The plugin reads the current UTC date from the Raspberry Pi's system clock on every render instead of decrementing a timer, so clock corrections are picked up without accumulating drift. Keep the Pi's network time synchronization enabled for an accurate clock; the plugin follows the system clock and does not maintain its own time offset.

The text sits directly over the animated scene, centered with a subtle one-pixel shadow for contrast.

## Install

Install the repository from the LEDMatrix Plugin Manager as a third-party plugin, or copy this repository into the LEDMatrix `plugin-repos/` directory. Enable **Christmas Tracker** in the Plugin Manager.

## Settings

- `enabled`: turns the display on; defaults to off.
- `display_duration`: rotation time in seconds; defaults to 30.
- `snow_speed`: animation speed multiplier from 0.25x to 3x; defaults to 1x.

## Compatibility

LEDMatrix 2.0.0 or newer. Pillow is provided by the LEDMatrix runtime.
