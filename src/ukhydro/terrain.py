"""Topographic index of each catchment, from Ordnance Survey 50 m terrain.

    python -m ukhydro.terrain terr50_gagg_gb.zip DATA_ROOT

The zip is OS Terrain 50, ASCII grid (Open Government Licence), from
https://osdatahub.os.uk/downloads/open/Terrain50

The index is ln(a / tan b): `a` is the area draining through a unit width of hillside and
`tan b` the local slope. High values mark ground that wets up first. TOPMODEL needs only its
distribution, kept here as the share of the catchment at least x above the catchment mean.
"""
import heapq
import io
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numba
import numpy as np
import pandas as pd

FILE = "Derived/topographic_index.csv"
CELL = 50.0
SHAPE = (26000, 14000)  # rows from 1300 km north down to 0, columns from 0 to 700 km east
NODATA = -9999.0
MIN_SLOPE = 0.001
MARGIN = 40  # cells around the catchment, so that flow is not cut at its edge
STEPS = np.arange(0, 20.25, 0.25)


def mosaic(path: Path) -> np.ndarray:
    """All tiles in one national grid, row 0 in the north."""
    dem = np.full(SHAPE, NODATA, np.float32)
    with zipfile.ZipFile(path) as outer:
        for name in outer.namelist():
            if not name.endswith(".zip"):
                continue
            with zipfile.ZipFile(io.BytesIO(outer.read(name))) as z:
                lines = z.read(next(n for n in z.namelist() if n.endswith(".asc"))).split(b"\n", 5)
            head = {k.lower(): float(v) for k, v in (line.split() for line in lines[:5])}
            grid = np.array(lines[5].split(), np.float32).reshape(int(head[b"nrows"]), int(head[b"ncols"]))
            left, bottom = int(head[b"xllcorner"] / CELL), int(head[b"yllcorner"] / CELL)
            top = SHAPE[0] - bottom - grid.shape[0]
            dem[top:top + grid.shape[0], left:left + grid.shape[1]] = grid
    return dem


_STEP_R = np.array([-1, -1, -1, 0, 0, 1, 1, 1])
_STEP_C = np.array([-1, 0, 1, -1, 1, -1, 0, 1])
_DISTANCE = np.where((_STEP_R != 0) & (_STEP_C != 0), np.sqrt(2.0), 1.0)
# Width of contour that flow in each direction crosses, in cells (Quinn et al., 1991).
_WIDTH = np.where(_DISTANCE > 1, np.sqrt(2.0) / 4, 0.5)


@numba.njit(cache=True)
def _accumulate(dem, nodata):
    """Cells draining through each cell, sum of slope x width, and cells leaving the grid."""
    rows, cols = dem.shape
    level = dem.astype(np.float64)
    seen = np.zeros(dem.shape, np.bool_)
    order = np.empty(dem.size, np.int64)
    # Start from every cell at an edge or beside missing ground, and work inland from the
    # lowest, raising each hollow just enough to drain (Barnes et al., 2014).
    heap = [(0.0, np.int64(0)) for _ in range(0)]
    for r in range(rows):
        for c in range(cols):
            if dem[r, c] == nodata:
                seen[r, c] = True
                continue
            for k in range(8):
                y, x = r + _STEP_R[k], c + _STEP_C[k]
                if y < 0 or x < 0 or y >= rows or x >= cols or dem[y, x] == nodata:
                    heapq.heappush(heap, (level[r, c], np.int64(r * cols + c)))
                    seen[r, c] = True
                    break
    n = 0
    while heap:
        _, i = heapq.heappop(heap)
        order[n] = i
        n += 1
        r, c = i // cols, i % cols
        for k in range(8):
            y, x = r + _STEP_R[k], c + _STEP_C[k]
            if 0 <= y < rows and 0 <= x < cols and not seen[y, x]:
                seen[y, x] = True
                level[y, x] = max(level[y, x], level[r, c] + 1e-5)
                heapq.heappush(heap, (level[y, x], np.int64(y * cols + x)))
    area = np.where(dem == nodata, 0.0, 1.0)
    steepness = np.zeros(dem.shape)
    out = 0.0
    share = np.empty(8)
    for i in order[:n][::-1]:  # highest first, so all inflow has arrived
        r, c = i // cols, i % cols
        total = 0.0
        for k in range(8):
            y, x = r + _STEP_R[k], c + _STEP_C[k]
            share[k] = 0.0
            if 0 <= y < rows and 0 <= x < cols and dem[y, x] != nodata:
                drop = level[r, c] - level[y, x]
                if drop > 0:
                    share[k] = drop / _DISTANCE[k] * _WIDTH[k]
                    total += share[k]
        steepness[r, c] = total
        if total == 0:
            out += area[r, c]
            continue
        for k in range(8):
            if share[k] > 0:
                area[r + _STEP_R[k], c + _STEP_C[k]] += area[r, c] * share[k] / total
    return area, steepness, out


def accumulate(dem: np.ndarray) -> tuple[np.ndarray, float]:
    """Cells draining through each cell, and the number of cells' water that leaves the grid."""
    area, _, out = _accumulate(dem, NODATA)
    return area, out


def topographic_index(dem: np.ndarray) -> np.ndarray:
    """ln(a / tan b) for every cell, sharing flow between all lower neighbours."""
    area, steepness, _ = _accumulate(dem, NODATA)
    # steepness is in metres of fall per cell, so dividing by CELL gives slope x width.
    ti = np.log(np.maximum(area, 1) * CELL / np.maximum(steepness / CELL, MIN_SLOPE))
    return np.where(dem == NODATA, np.nan, ti)


def exceedance(ti: np.ndarray) -> tuple[float, np.ndarray]:
    """Mean index, and the share of cells at least each of STEPS above it."""
    ti = np.sort(ti)
    mean = float(ti.mean())
    return mean, 1 - np.searchsorted(ti, mean + STEPS, side="left") / len(ti)


def shares(root: Path, gauge_ids: list[str]) -> np.ndarray:
    """The table `ukhydro.topmodel` reads, shaped (step, catchment)."""
    table = pd.read_csv(root / FILE, dtype={"gauge_id": str}).set_index("gauge_id")
    return table.loc[gauge_ids, [f"above_{s:g}" for s in STEPS]].to_numpy().T


_dem = None


def _open(path: Path) -> None:
    global _dem
    _dem = np.load(path, mmap_mode="r")


def _catchment(item) -> dict:
    import shapely

    gauge, shape = item
    x0, y0, x1, y1 = shape.bounds
    left, right = int(x0 / CELL) - MARGIN, int(x1 / CELL) + 1 + MARGIN
    top, bottom = SHAPE[0] - int(y1 / CELL) - 1 - MARGIN, SHAPE[0] - int(y0 / CELL) + MARGIN
    left, top = max(left, 0), max(top, 0)
    dem = np.array(_dem[top:bottom, left:right])
    x = (left + np.arange(dem.shape[1]) + 0.5) * CELL
    y = (SHAPE[0] - top - np.arange(dem.shape[0]) - 0.5) * CELL
    shapely.prepare(shape)
    inside = shapely.contains_xy(shape, *np.meshgrid(x, y)) & (dem != NODATA)
    mean, share = exceedance(topographic_index(dem)[inside])
    return {"gauge_id": gauge, "ti_mean": mean} | {f"above_{s:g}": v for s, v in zip(STEPS, share)}


def main() -> None:
    import geopandas as gpd

    from ukhydro.geology import BOUNDARIES

    root = Path(sys.argv[2])
    (root / FILE).parent.mkdir(exist_ok=True)
    grid = root / "Derived/terrain50.npy"
    if not grid.exists():
        np.save(grid, mosaic(Path(sys.argv[1])))
    basins = gpd.read_file(root / BOUNDARIES).to_crs(27700)
    items = sorted(zip(basins.ID_STRING.astype(str), basins.make_valid()), key=lambda i: -i[1].area)
    with ProcessPoolExecutor(3, initializer=_open, initargs=(grid,)) as pool:
        rows = list(pool.map(_catchment, items))
    pd.DataFrame(rows).set_index("gauge_id").sort_index().to_csv(root / FILE, float_format="%.5f")


if __name__ == "__main__":
    main()
