import io
import zipfile

import numpy as np
import pytest

from ukhydro import terrain


def test_index_on_a_plane():
    # Falls 1 m per 50 m cell to the south, so each row passes on its water in full.
    dem = np.repeat(100.0 - np.arange(40)[:, None], 90, axis=1).astype(np.float32)
    ti = terrain.topographic_index(dem)
    row = np.arange(5, 35)
    want = np.log((row + 1) * 50 / 0.02)
    np.testing.assert_allclose(ti[row, 45], want, atol=0.01)


def test_flat_ground_and_hollows_stay_finite():
    dem = np.full((30, 30), 10.0, np.float32)
    dem[10:15, 10:15] = 5.0
    assert np.isfinite(terrain.topographic_index(dem)).all()


def test_water_is_neither_lost_nor_made():
    rng = np.random.default_rng(0)
    dem = rng.random((40, 50)).astype(np.float32) * 100  # full of hollows
    area, out = terrain.accumulate(dem)
    assert out == pytest.approx(dem.size)
    assert area.min() >= 1


def test_missing_cells_are_missing():
    dem = np.repeat(100.0 - np.arange(10)[:, None], 10, axis=1).astype(np.float32)
    dem[:, 7:] = terrain.NODATA
    ti = terrain.topographic_index(dem)
    assert np.isnan(ti[:, 7:]).all() and np.isfinite(ti[:, :7]).all()


def test_exceedance():
    ti = np.array([4.0, 6.0, 8.0, 14.0])  # mean 8
    mean, share = terrain.exceedance(ti)
    assert mean == pytest.approx(8)
    assert len(share) == len(terrain.STEPS)
    assert share[0] == pytest.approx(0.5)  # at or above the mean
    assert share[terrain.STEPS == 6][0] == pytest.approx(0.25)
    assert share[-1] == 0
    assert (np.diff(share) <= 0).all()


def test_mosaic_places_tiles_by_grid_position(tmp_path):
    def tile(x, y, value):
        text = f"ncols 200\r\nnrows 200\r\nxllcorner {x}\r\nyllcorner {y}\r\ncellsize 50\r\n"
        grid = np.full((200, 200), float(value))
        grid[0, 0] = value + 0.5  # the north-west corner
        text += "\r\n".join(" ".join(map(str, r)) for r in grid)
        inner = io.BytesIO()
        with zipfile.ZipFile(inner, "w") as z:
            z.writestr("T.asc", text)
        return inner.getvalue()
    with zipfile.ZipFile(tmp_path / "t.zip", "w") as z:
        z.writestr("data/a/a.zip", tile(0, 0, 1))
        z.writestr("data/b/b.zip", tile(10000, 10000, 2))
    dem = terrain.mosaic(tmp_path / "t.zip")
    assert dem.shape == terrain.SHAPE
    r = terrain.SHAPE[0] - 200
    assert dem[r, 0] == 1.5 and dem[-1, 199] == 1
    assert dem[r - 200, 200] == 2.5
    assert dem[0, 0] == terrain.NODATA
