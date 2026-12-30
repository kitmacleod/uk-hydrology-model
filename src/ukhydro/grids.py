"""Work out how much of each weather grid cell lies in each catchment.

Each catchment is covered with a fine lattice of points, and every point is assigned to the
grid cell that holds it. A cell's weight is its share of the catchment's points.
"""
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SPACING = 250.0  # metres between lattice points


@dataclass(frozen=True)
class Grid:
    """A regular grid, described by the centre of its first cell. Steps may be negative."""
    crs: str
    x0: float
    dx: float
    nx: int
    y0: float
    dy: float
    ny: int


# Checked against the coordinates inside the files on 30 December 2026.
UKV = Grid("+proj=laea +lat_0=54.9 +lon_0=-2.5 +a=6378137 +b=6356752.314140356 +units=m",
           -1158000, 2000, 1042, -1036000, 2000, 970)
HADUK = Grid("EPSG:27700", -199500, 1000, 900, -199500, 1000, 1450)


def lattice(shape, spacing: float = SPACING) -> tuple[np.ndarray, np.ndarray]:
    """Points inside a polygon, on a square lattice."""
    import shapely
    west, south, east, north = shape.bounds
    x, y = np.meshgrid(np.arange(west + spacing / 2, east, spacing),
                       np.arange(south + spacing / 2, north, spacing))
    inside = shapely.contains_xy(shape, x, y)
    if not inside.any():
        raise ValueError("no lattice point falls inside the polygon")
    return x[inside], y[inside]


def weights(shapes, grid: Grid) -> dict[str, np.ndarray]:
    """Weights for polygons on the British National Grid.

    `cell` is a position in the flattened (y, x) grid. The cells of catchment i are at
    `first[i]` up to `first[i + 1]`, and their weights add up to one.
    """
    from pyproj import Transformer
    to_grid = Transformer.from_crs("EPSG:27700", grid.crs, always_xy=True)
    cells, shares, first = [], [], [0]
    for shape in shapes:
        x, y = to_grid.transform(*lattice(shape))
        i = np.rint((x - grid.x0) / grid.dx).astype(int)
        j = np.rint((y - grid.y0) / grid.dy).astype(int)
        if i.min() < 0 or j.min() < 0 or i.max() >= grid.nx or j.max() >= grid.ny:
            raise ValueError("a catchment reaches outside the grid")
        cell, n = np.unique(j * grid.nx + i, return_counts=True)
        cells.append(cell)
        shares.append(n / n.sum())
        first.append(first[-1] + len(cell))
    return {"cell": np.concatenate(cells).astype(np.int32),
            "share": np.concatenate(shares).astype(np.float32),
            "first": np.array(first, np.int32)}


def average(field: np.ndarray, w) -> np.ndarray:
    """Catchment averages of a (y, x) field. Cells with no value are left out."""
    x = np.asarray(field, float).ravel()[w["cell"]]
    seen = np.isfinite(x)
    total = np.add.reduceat(np.where(seen, x, 0) * w["share"], w["first"][:-1])
    share = np.add.reduceat(seen * w["share"], w["first"][:-1])
    return np.divide(total, share, out=np.full(len(total), np.nan), where=share > 0.5)


def catchment_weights(boundaries: Path, grid: Grid) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Gauge ids in order, and weights, from the CAMELS-GB boundary file."""
    import geopandas as gpd
    shapes = gpd.read_file(boundaries).to_crs("EPSG:27700")
    shapes = shapes.assign(gauge_id=shapes["ID"].astype(int).astype(str)).sort_values("gauge_id")
    return shapes.gauge_id.to_numpy(str), weights(shapes.geometry, grid)
