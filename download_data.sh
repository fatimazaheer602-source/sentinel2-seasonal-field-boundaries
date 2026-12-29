#!/bin/sh
# Linux and macOS: downloads the dataset. Arguments are passed to download_data.py.
here="$(cd "$(dirname "$0")" && pwd)"
if [ -x "$here/.venv/bin/python" ]; then
    exec "$here/.venv/bin/python" -I -B "$here/download_data.py" "$@"
fi
exec python3 -I -B "$here/download_data.py" "$@"
