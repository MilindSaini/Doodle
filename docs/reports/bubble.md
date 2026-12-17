# Native speech bubble · version 10

[Update and login instructions](../../README.md#update-an-existing-installation) · [Usage](../../README.md#speech-bubble--version-10) · [Manual checks](../manual-tests.md#native-conversation--version-10)

## What changed

| Files | Purpose |
|---|---|
| `gnome/character/conversation.js` | Formats approved observations, tracks navigation and binds actions to the displayed event or review ticket. |
| `gnome/character/bubble.js`, `gnome/stylesheet.css` | Native St layout, animation, keyboard controls, wrapping, scrolling and monitor placement. |
| `gnome/character/character.js` | Holds the sprite in place during reading, plays poses and restores the current mood. |
| `gnome/extension.js`, `gnome/panel.js` | Shares session state, work controls, history transport and cancellation across the existing interfaces. |
| `companion/timeline.py`, `companion/history.py` | Checks removal identity and supports an expiring read without consuming a Settings review. |
| `companion/summaries.py`, `companion/service.py`, `companion/inference.py`, `companion/worker.py` | Selects allowed evidence, invalidates stale previews, reports failures and returns checked relationships. |
| `manage.py`, `gnome/metadata.json` | Stages the 46-file version 10 package and accepts the prior 45-file installation manifest. |
| `tests/character.mjs`, `tests/adapter.mjs`, `tests/test_{archive,management,service_v2,summaries,timeline}.py` | Regression coverage for rendering, lifecycle, consent, evidence, history, ownership and upgrades. |
| `README.md`, `docs/{architecture,manual-tests,project-context}.md`, `docs/images/bubble-*.png`, this report | Usage, design, screenshots and verification limits. |

The HTML and MP4 supplied visual and motion references. The installed application uses the original sprite sheets and system symbolic icons. There is no embedded web runtime, new service, new observation policy or saved conversation history.

## Verification

From the checkout, run the following commands. The last two repeat the base suite and add integration checks. The final integration runs used temporary storage under `/dev/shm`.

```bash
bash test.sh
TMPDIR=/dev/shm bash test.sh --bus
TMPDIR=/dev/shm bash test.sh --settings
```

- **Passed** 131 Python tests, the reboot demonstration, JavaScript syntax and simulated Shell tests, sprite tests and the GJS Settings pipe. The packaging tests checked module imports, staged files and migration from the previous manifest.
- **Passed** real Gio/GJS and service traffic on a private D-Bus, including sender restrictions, owner replacement, model changes, history, shutdown and restart. GTK4 Settings passed in Xvfb with temporary profiles and fake providers. The virtual display reported a DRI3 acceleration warning.
- **Isolated GNOME 46 Wayland** ran a temporary package with test instrumentation, synthetic GTK windows and a private home and session bus. Shell rendered recall, the [six rows](../images/bubble-menu.png), marker acknowledgement, removal, latest place, [scrollable request](../images/bubble-review.png), cancellation and close. On the 960×540 display the review scrolled 337 pixels with both buttons fixed. The test used programmatic button activation. Unrelated desktop icon and trash integrations logged warnings in the temporary session.
- **Simulated provider** replaced the worker in the isolated process. One confirmation produced one simulated invocation. The real validator, service, D-Bus and Shell displayed the checked relationship and stopped the waiting pose. The installed validator discards free-form explanations. An approved summary and suggested next step were exercised with synthetic renderer data only. No external provider, API key or installed model was tested.
- **Still manual** physical input, assistive technology, focus while typing, mixed monitor arrangements, physical 100% and 200% scaling, drag behavior, fullscreen, overview, lock, suspend and repeated enable or disable on the user's desktop. The installed version and running session were left unchanged.
