#!/usr/bin/env bash
# Run in the pinned conda environment on Ubuntu 24.04 x86_64.
set -euo pipefail
cd "$(dirname "$0")/../.."
python tools/build_linux_runtimes.py --version 1.0.0
python tools/fetch_tutorial.py
python tools/desktop_distribution.py legal
python -m PyInstaller --clean --noconfirm AVACDesktop.spec
python tools/desktop_distribution.py source
python tools/build_ubuntu_package.py
