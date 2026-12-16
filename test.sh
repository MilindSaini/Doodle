#!/bin/bash
set -eu
cd "$(dirname "$0")"
# Keep tests away from the desktop. dbus-run-session overrides this invalid address.
export DBUS_SESSION_BUS_ADDRESS=unix:path=/dev/null
unset DISPLAY WAYLAND_DISPLAY
export GIO_USE_VFS=local GSETTINGS_BACKEND=memory
for script in install.sh update.sh uninstall.sh doctor.sh test.sh; do
    bash -n "$script"
done
/usr/bin/python3 -B -m unittest discover -s tests -v
if command -v node >/dev/null; then
    for module in gnome/extension.js gnome/character/*.js; do
        node --input-type=module --check < "$module"
    done
    (cd assets/Doodle && node test-player.mjs)
    node tests/character.mjs
    node tests/adapter.mjs
else
    echo 'Skipping simulated Shell events. Optional test requires Node.js 18+.'
fi
if [[ "${1:-}" = "--bus" ]]; then
    dbus-run-session -- env WWI_ISOLATED_TEST=1 /usr/bin/python3 -B -m tests.dbus_smoke
fi
