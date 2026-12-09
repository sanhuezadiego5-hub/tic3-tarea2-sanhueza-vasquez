#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
: "${IDF_PATH:?Activa ESP-IDF 6.1 antes de compilar}"
idf.py -B build-b2 -D TIC3_B1_STREAM=ON -D TIC3_B2=ON build
