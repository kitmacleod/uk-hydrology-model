#!/bin/sh
# Builds live.zip, the code for the daily live run. Usage: infra/package-live.sh COMMIT
set -eu
cd "$(dirname "$0")/.."
rm -rf build/live live.zip
mkdir -p build/live
uv export --quiet --locked --no-dev --no-emit-project --no-hashes -o build/versions.txt
# JAX and the map libraries are left out: with them the job is over Lambda's size limit.
uv pip install --quiet --target build/live --python-version 3.13 \
  --python-platform x86_64-manylinux_2_28 --only-binary :all: -c build/versions.txt numpy netcdf4
uv build --quiet --wheel -o build/wheel --clear
uv pip install --quiet --target build/live --no-deps build/wheel/*.whl
printf '{"commit": "%s"}\n' "$1" > build/live/ukhydro/build.json
find build/live -name tests -type d -prune -exec rm -rf {} +
find build/live -name __pycache__ -type d -prune -exec rm -rf {} +
size=$(du -sm build/live | cut -f1)
echo "Unpacked size: ${size} MB (limit 250)"
test "$size" -lt 250
(cd build/live && zip -qr ../../live.zip .)
