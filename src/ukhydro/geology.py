"""Share of each catchment on each kind of bedrock aquifer, including where clay covers it.

    python -m ukhydro.geology MAP.gpkg DATA_ROOT

MAP is the BGS Hydrogeology 625k GeoPackage (Open Government Licence), from
https://www.bgs.ac.uk/datasets/hydrogeology-625k/

The hydrogeology attributes in CAMELS-GB describe the surface layer: Chalk under clay counts
as "no groundwater" there, though it feeds the river.
"""
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd

FILE = "Derived/bedrock_shares.csv"
BOUNDARIES = "Catchment_Boundaries/camels_gb_v2_catchment_boundaries.shp"
# Map classes: 1 flow between grains, 2 through fractures, 3 almost none; A high to C low yield.
CLASSES = ["1A", "1B", "1C", "2A", "2B", "2C", "3"]
COLUMNS = ["bedrock_chalk_perc", *(f"bedrock_{c.lower()}_perc" for c in CLASSES)]


def bedrock_shares(rock: gpd.GeoDataFrame, basins: gpd.GeoDataFrame) -> pd.DataFrame:
    """Percentages by gauge id. Chalk is counted on its own, not in its map class."""
    rock, basins = rock.to_crs(27700), basins.to_crs(27700)
    rock["geometry"], basins["geometry"] = rock.make_valid(), basins.make_valid()
    chalk = rock.ROCK_UNIT.str.contains("CHALK", na=False)
    rock["kind"] = ("bedrock_" + rock.CLASS.str.lower() + "_perc").where(~chalk, "bedrock_chalk_perc")
    basins["gauge_id"] = basins.ID_STRING.astype(str)
    pieces = gpd.overlay(basins[["gauge_id", "geometry"]], rock[["kind", "geometry"]],
                         how="intersection", keep_geom_type=True)
    area = pieces.area.groupby([pieces.gauge_id, pieces.kind]).sum().unstack(fill_value=0)
    out = 100 * area.div(basins.set_index("gauge_id").area, axis=0)
    out = out.reindex(columns=COLUMNS).fillna(0.0)
    short = out.index[(out.sum(axis=1) - 100).abs() > 1]
    if len(short):
        raise ValueError(f"the map does not cover all of: {', '.join(short[:10])}")
    return out


if __name__ == "__main__":
    root = Path(sys.argv[2])
    rock = gpd.read_file(sys.argv[1], layer="HydrogeologyUK_IoM_v5")
    (root / FILE).parent.mkdir(exist_ok=True)
    bedrock_shares(rock, gpd.read_file(root / BOUNDARIES)).to_csv(root / FILE, float_format="%.3f")
