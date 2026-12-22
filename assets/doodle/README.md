# Doodle • Full-body animation kit

Open [preview.html](preview.html) in a browser. Select a pose with the buttons or arrow keys. Space switches between the animation and a still pose. If reduced motion is enabled, the preview starts with still artwork. SVG animations need a browser that supports CSS animation. The desktop player uses transparent PNG sprite sheets instead.

[Open the editable Figma file](https://www.figma.com/design/3y0CJqZcSjaUUBSpwEJtAG?node-id=8-2). The eight named frames have individual two-second motion timelines. The desktop and browser versions are separate implementations of the same poses. Timing and movement vary slightly.

## Desktop integration

The [GNOME character controller](../../gnome/character/) uses this kit. The [package manager](../../manage.py) includes the desktop assets during installation and updates. Run `node test-player.mjs` from this directory to check playback with synthetic GNOME objects. See the [manual checks](../../docs/manual-tests.md) for desktop behavior.

## Included assets and verification

- artwork contains the editable still SVGs and transparent PNG thumbnails.
- animated contains eight self-contained animated SVGs. SVGs have a static fallback.
- gnome/doodle/strips contains one 8-column by 4-row transparent PNG atlas per motion, 32 frames at 128 × 192 each. Read rows left to right. The player uses 16 fps or 8 fps during sleep.
- rig.js and layers.json are the editable source for the standalone animation. Call draw(mood, phase, layers) with phase between zero and one. Each call returns a full SVG. The Figma source layers and pose adjustments are baked into the kit.
