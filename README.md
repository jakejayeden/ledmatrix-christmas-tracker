# Christmas Tracker

A third-party [LEDMatrix](https://github.com/ChuckBuilds/LEDMatrix) plugin for a 256 x 32 RGB matrix. It composites a bundled winter panorama with transparent falling snow and loops the animation continuously.

## Package assets

Place these two files in `assets/`:

- `nighttime.webp` - the chosen 256 x 32 background image
- `snow_particles_256x32_loop.gif` - transparent snowfall animation

The plugin resizes both assets to the connected matrix dimensions with nearest-neighbour scaling, then composites each snow frame over the background.

## Install

Install the repository from the LEDMatrix Plugin Manager as a third-party plugin, or copy this repository into the LEDMatrix `plugin-repos/` directory. Enable **Christmas Tracker** in the Plugin Manager.

## Settings

- `enabled`: turns the display on; defaults to off.
- `display_duration`: rotation time in seconds; defaults to 30.
- `snow_speed`: animation speed multiplier from 0.25x to 3x; defaults to 1x.

## Compatibility

LEDMatrix 2.0.0 or newer. Pillow is provided by the LEDMatrix runtime.
