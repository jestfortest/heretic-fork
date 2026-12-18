#!/usr/bin/env bash
#
# One-command setup for Heretic on macOS and Linux: installs uv if it is
# missing, installs all pinned dependencies, and runs Heretic with any
# arguments passed to this script.
#
# Usage:
#   ./start.sh                                  # start Heretic (model from config.toml)
#   ./start.sh Qwen/Qwen3-4B-Instruct-2507      # process a model
#   ./start.sh --help
#
# PyTorch is installed from the CPU wheel index by default; see the "pytorch"
# index note in pyproject.toml for GPU setups.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

OS="$(uname -s)"
case "$OS" in
    Darwin)
        echo "==> Detected macOS."
        PACKAGE_HINT="brew install uv"
        ;;
    Linux)
        echo "==> Detected Linux."
        PACKAGE_HINT="pip install uv (or your distribution's package manager)"
        ;;
    *)
        echo "ERROR: unsupported operating system: $OS." >&2
        echo "This script supports macOS and Linux only." >&2
        exit 1
        ;;
esac

if ! command -v uv >/dev/null 2>&1; then
    echo "==> uv not found - installing it."
    if command -v curl >/dev/null 2>&1; then
        curl -LsSf https://astral.sh/uv/install.sh | sh
    elif command -v wget >/dev/null 2>&1; then
        wget -qO- https://astral.sh/uv/install.sh | sh
    else
        echo "ERROR: neither curl nor wget is available to install uv." >&2
        echo "Install uv manually (e.g. $PACKAGE_HINT) and run this script again." >&2
        exit 1
    fi

    # The installer writes the binary to ~/.local/bin, which may not be on PATH yet.
    export PATH="$HOME/.local/bin:$PATH"
fi

if ! command -v uv >/dev/null 2>&1; then
    echo "ERROR: uv was installed but is not on PATH. Open a new shell and run this script again." >&2
    exit 1
fi

echo "==> Installing dependencies (this can take a while on the first run)..."
uv sync

echo "==> Starting Heretic..."
exec uv run heretic "$@"
