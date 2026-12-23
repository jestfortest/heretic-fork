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
# index note in pyproject.toml for GPU setups. On a Linux machine with an
# NVIDIA GPU, set TORCH_INDEX to a CUDA wheel index to run on the GPU, e.g.:
#   TORCH_INDEX=https://download.pytorch.org/whl/cu128 ./start.sh ...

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

if [ "$OS" = "Linux" ] && command -v nvidia-smi >/dev/null 2>&1; then
    echo "==> NVIDIA GPU detected."
    if [ -z "${TORCH_INDEX:-}" ]; then
        echo "WARNING: This script installs CPU-only PyTorch (the default"
        echo "configured in pyproject.toml), so Heretic will run on the CPU."
        echo "To run on your GPU instead, set TORCH_INDEX to the CUDA wheel"
        echo "index matching your driver, e.g.:"
        echo "  TORCH_INDEX=https://download.pytorch.org/whl/cu128 ./start.sh ..."
        echo "See https://pytorch.org for the correct CUDA version."
    fi
fi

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

if [ -n "${TORCH_INDEX:-}" ]; then
    # Replace the CPU-only PyTorch from the lockfile with a build from the given
    # wheel index, and run the virtual environment's Heretic binary directly -
    # `uv run` would otherwise re-sync the CPU build back into the environment.
    # The version bounds mirror the versions pinned in uv.lock; if the given
    # index does not carry them, the install fails loudly instead of silently
    # downgrading.
    echo "==> Installing PyTorch from $TORCH_INDEX..."
    uv pip install --upgrade "torch>=2.14" "torchvision>=0.29" --index-url "$TORCH_INDEX"
    echo "==> Starting Heretic..."
    exec "$SCRIPT_DIR/.venv/bin/heretic" "$@"
fi

echo "==> Starting Heretic..."
exec uv run heretic "$@"
