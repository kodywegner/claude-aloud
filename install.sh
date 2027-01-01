#!/bin/sh
# SPDX-FileCopyrightText: 2026 kodywegner
# SPDX-License-Identifier: GPL-3.0-or-later
# Sets up claude-aloud for the current user. Run it again to update. Never needs sudo.
set -e
cd "$(dirname "$0")"
if ! command -v python3 >/dev/null; then
    echo "Python 3 is missing. On Arch Linux: sudo pacman -S --needed python" >&2
    exit 1
fi
if [ "$(id -u)" = 0 ]; then
    echo "Run this as yourself, without sudo." >&2
    exit 1
fi
exec python3 ./claude-aloud install "$@"
