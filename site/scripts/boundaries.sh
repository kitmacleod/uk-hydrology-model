#!/bin/sh
# Make the map shapes. Usage, from site/: sh scripts/boundaries.sh CAMELS_ROOT
set -e
out=public/data
npx mapshaper "$1/Catchment_Boundaries/camels_gb_v2_catchment_boundaries.shp" \
  -simplify visvalingam weighted interval=150 keep-shapes \
  -each 'id = ID_STRING' -filter-fields id \
  -proj wgs84 -o "$out/catchment-shapes.json" format=geojson precision=0.0001
npx mapshaper node_modules/world-atlas/countries-10m.json -target countries \
  -filter-fields name -clip bbox=-30,42,20,66 \
  -o "$out/land.json" format=geojson precision=0.002
