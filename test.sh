#!/bin/bash
set -eu
cd "$(dirname "$0")"
# Keep tests away from the desktop. dbus-run-session overrides this invalid address.
export DBUS_SESSION_BUS_ADDRESS=unix:path=/dev/null
unset DISPLAY WAYLAND_DISPLAY
history_tmp=$(mktemp -d)
trap 'rm -rf -- "$history_tmp"' EXIT
export XDG_DATA_HOME="$history_tmp"
# Never read saved profiles or counters from the desktop account.
export XDG_CONFIG_HOME=/dev/null/doodle-config XDG_STATE_HOME=/dev/null/doodle-state
export GIO_USE_VFS=local GSETTINGS_BACKEND=memory
for script in install.sh update.sh uninstall.sh doctor.sh test.sh; do
    bash -n "$script"
done
/usr/bin/python3 -B -m unittest discover -s tests -v
/usr/bin/python3 -B -m doodle_memory reboot-demo
if command -v node >/dev/null; then
    for module in gnome/*.js gnome/character/*.js; do
        node --input-type=module --check < "$module"
    done
    (cd assets/doodle && node test-player.mjs)
    node tests/character.mjs
    node tests/adapter.mjs
    node tests/observer.mjs
else
    echo 'Skipping simulated Shell events. Optional test requires Node.js 18+.'
fi
if command -v gjs >/dev/null; then
    gjs tests/panel_pipe.js
fi
if [[ "${1:-}" = "--bus" ]]; then
    dbus-run-session -- env WWI_ISOLATED_TEST=1 /usr/bin/python3 -B -m tests.dbus_smoke
fi
if [[ "${1:-}" = "--shell" ]]; then
    /usr/bin/python3 -B -m tests.shell_smoke
fi
if [[ "${1:-}" = "--settings" ]]; then
    if command -v xvfb-run >/dev/null && command -v xauth >/dev/null; then
        env GDK_BACKEND=x11 GSK_RENDERER=cairo GTK_A11Y=none DOODLE_TEST_DISPLAY=1 \
            GDK_DISABLE=gl xvfb-run -a /usr/bin/python3 -B -m tests.settings_smoke
    else
        echo 'SKIP  Settings smoke test requires Xvfb and xauth'
    fi
fi
