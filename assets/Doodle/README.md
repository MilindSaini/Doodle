# Doodle • Full-body animation kit

Open Preview.html after extracting the entire ZIP. Select a pose with the buttons or arrow keys. Space switches between the animation and a still pose. If reduced motion is enabled, the preview starts with still artwork. SVG animations need a browser that supports CSS animation. The desktop player uses transparent PNG sprite sheets instead.

[Open the editable Figma file](https://www.figma.com/design/3y0CJqZcSjaUUBSpwEJtAG?node-id=8-2). The eight named frames have individual two-second motion timelines. The desktop and browser versions are separate implementations of the same poses. Timing and movement vary slightly.

## Integrate in your existing GNOME 46 extension

This kit contains only the new visual layer. Keep the existing Phase 1 files, service, D-Bus contract and permission logic. The example patch targets the original starter. Your current Doodle checkout may have additional changes. Review the patch for placement and adapt it instead of overwriting existing code.

1. Copy the supplied gnome/doodle directory including strips into your existing gnome directory. Keep it beside extension.js.
2. Import the class at the top of extension.js.

```js
import {Doodle} from './doodle/companion.js';
```

3. After your existing panel button and menu are initialized in enable(), construct one renderer. Adapt the panel member name if needed.

```js
this._pet = new Doodle(this, this._button.menu);
```

4. Drive the renderer from your existing confirmed status and event handlers. Pass mood names only. Keep the existing controls and recall rows.

| Event | Method |
|---|---|
| Paused, locked, service lost or reset | this._pet?.setMood('sleep') |
| Waiting for a response | this._pet?.setMood('think') |
| Allowed editor focused | this._pet?.setMood('focus') |
| Other active context | this._pet?.setMood('curious') |
| A new mark is acknowledged | this._pet?.play('celebrate') |
| Return to work confirmed by the user | this._pet?.play('welcome') |
| User requests a playful reaction | this._pet?.play('pout') |
| User requests movement | this._pet?.play('walk') |

play() is a one-shot override. setMood() changes the underlying loop. The Doodle submenu previews every state and can hide the character. The renderer has no tracker, AI classifier or access to app titles. A website alone cannot establish distraction. Pouting and walking default to manual controls. No extra observation should run while paused.

5. In disable(), destroy the renderer before the panel button.

```js
this._pet?.destroy();
this._pet = null;
```

6. Include gnome/doodle/companion.js and the eight PNGs in your install and update scripts under the installed extension's doodle directory. Remove only owned files on uninstall. The supplied starter-example.patch illustrates this for the original installer. The local update script and any changed paths must be handled in your checkout. Keep existing tests intact and inject a renderer stub if your synthetic adapter strips imports.
7. Run node test-player.mjs from this kit and the existing project tests from your project. Review the updater, deploy the updated files to your own account and log out and back in to reload GNOME Shell code. Open the panel menu and look for Doodle. Verify that each pose fits, walking returns to the starting point, hiding and fullscreen stop animation, typing stays in the editor, and re-enabling leaves one character. Confirm reset and lock privacy separately. Do not enable real observation just for animation testing.

## Included assets and verification

- artwork contains the editable still SVGs and transparent PNG thumbnails.
- animated contains eight self-contained animated SVGs. SVGs have a static fallback.
- gnome/doodle/strips contains one 8-column by 4-row transparent PNG atlas per motion, 32 frames at 128 × 192 each. Read rows left to right. The player uses 16 fps or 8 fps during sleep.
- rig.js and layers.json are the editable source for the standalone animation. Call draw(mood, phase, layers) with phase between zero and one. Each call returns a full SVG. The Figma source layers and pose adjustments are baked into the kit.
- test-player.mjs uses synthetic GNOME objects. The example integration was checked with the original adapter simulation. No live GNOME session or current Phase 1 repository was available for verification. The kit has not been installed.
