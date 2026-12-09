#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
: "${IDF_PATH:?Activa ESP-IDF 6.1 antes de compilar}"
idf.py -B build-b1 -D TIC3_B1_STREAM=ON build
