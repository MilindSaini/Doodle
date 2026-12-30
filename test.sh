#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [[ ${1:-} != --inside ]]; then
    umask 077
    root=$(mktemp -d "${TMPDIR:-/tmp}/doodle.XXXXXXXX")
    root=$(realpath "$root")
    trap 'rm -rf -- "$root"' EXIT
    mkdir "$root"/{home,data,config,state,cache,run,tmp}
    env -i PATH=/usr/bin:/bin LANG=C.UTF-8 HOME="$root/home" TMPDIR="$root/tmp" \
        DOODLE_TEST_ROOT_DIR="$root" DOODLE_ISOLATED=1 XDG_RUNTIME_DIR="$root/run" \
        XDG_DATA_HOME="$root/data" XDG_CONFIG_HOME="$root/config" XDG_STATE_HOME="$root/state" \
        XDG_CACHE_HOME="$root/cache" GIO_USE_VFS=local GSETTINGS_BACKEND=memory \
        DBUS_SESSION_BUS_ADDRESS=unix:path=/dev/null bash test.sh --inside "$@"
    exit
fi
shift
history_tmp=${DOODLE_TEST_ROOT_DIR:?}
[[ ${DOODLE_ISOLATED:-} == 1 && $HOME == "$history_tmp/home" && $XDG_DATA_HOME == "$history_tmp/data" &&
   $DBUS_SESSION_BUS_ADDRESS == unix:path=/dev/null && $GSETTINGS_BACKEND == memory ]]
/usr/bin/python3 -B -m unittest tests.test_isolation || exit 1
case "${1:-}" in
    ""|--bus|--shell|--settings) ;;
    --guard) exit ;;
    --idle) exec /usr/bin/python3 -B -m tools.benchmark_returns --idle ;;
    --switch|--capture|--away|--continuity) exec /usr/bin/python3 -B -m tests.shell_smoke "$1" ;;
    *)
        echo "Usage: bash test.sh [--guard|--bus|--shell|--settings|--away|--continuity|--switch|--capture|--idle]" >&2
        exit 2
        ;;
esac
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
        if command -v dbus-run-session >/dev/null; then
            mkdir -m700 "$history_tmp/desktop" "$history_tmp/desktop/run"
            env -i PATH=/usr/bin:/bin HOME="$history_tmp/desktop" XDG_RUNTIME_DIR="$history_tmp/desktop/run" \
                LANG=C.UTF-8 GDK_BACKEND=x11 GSETTINGS_BACKEND=memory DOODLE_TEST_DISPLAY=1 GIO_USE_VFS=local \
                xvfb-run -a dbus-run-session -- /usr/bin/python3 -B -m tests.accessibility_smoke
        fi
    else
        echo 'SKIP  Settings smoke test requires Xvfb and xauth'
    fi
fi
