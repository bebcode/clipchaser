#!/bin/sh
# Starts ClipChaser on macOS and Linux. The first start installs everything.
set -e
cd "$(dirname "$0")"
PATH="$PWD/.uv:$HOME/.local/bin:$PATH"
# everything is installed inside this folder, so deleting the folder removes it
export UV_PYTHON_INSTALL_DIR="$PWD/.uv/python" UV_CACHE_DIR="$PWD/.uv/cache"
if ! command -v uv >/dev/null; then
  echo "First start: installing. This takes a few minutes."
  curl -LsSf https://astral.sh/uv/install.sh | env UV_UNMANAGED_INSTALL="$PWD/.uv" sh
fi
gpu=""
if command -v nvidia-smi >/dev/null; then gpu="--extra gpu"; fi
# shellcheck disable=SC2086
exec uv run --project engine --no-dev $gpu clipchaser "$@"
