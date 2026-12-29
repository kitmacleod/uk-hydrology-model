import geopandas as gpd
import pytest
from shapely.geometry import box

from ukhydro import geology


def test_bedrock_shares():
    rock = gpd.GeoDataFrame(
        {"ROCK_UNIT": ["WHITE CHALK SUBGROUP", "GAULT FORMATION", "SHERWOOD SANDSTONE", "GREY CHALK SUBGROUP"],
         "CLASS": ["2A", "3", "1A", "2B"]},
        geometry=[box(0, 0, 4, 10), box(4, 0, 10, 10), box(10, 0, 20, 10), box(20, 0, 22, 10)], crs=27700)
    basins = gpd.GeoDataFrame({"ID_STRING": ["1001", "27038"]},
                              geometry=[box(0, 0, 10, 10), box(18, 0, 22, 10)], crs=27700)
    out = geology.bedrock_shares(rock, basins)
    assert list(out.columns) == geology.COLUMNS
    assert out.loc["1001", "bedrock_chalk_perc"] == pytest.approx(40)
    assert out.loc["1001", "bedrock_3_perc"] == pytest.approx(60)
    assert out.loc["27038", "bedrock_1a_perc"] == pytest.approx(50)
    assert out.loc["27038", "bedrock_chalk_perc"] == pytest.approx(50)  # whatever its class
    assert out.sum(axis=1).tolist() == pytest.approx([100, 100])


def test_unmapped_ground_is_refused():
    rock = gpd.GeoDataFrame({"ROCK_UNIT": ["X"], "CLASS": ["3"]}, geometry=[box(0, 0, 5, 10)], crs=27700)
    basins = gpd.GeoDataFrame({"ID_STRING": ["1001"]}, geometry=[box(0, 0, 10, 10)], crs=27700)
    with pytest.raises(ValueError, match="1001"):
        geology.bedrock_shares(rock, basins)
