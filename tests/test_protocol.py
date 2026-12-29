import pandas as pd
import pytest

from ukhydro.protocol import PERIODS, folds, regions, select


@pytest.fixture
def df():
    dates = pd.date_range("1970-10-01", "2022-09-30", name="date")
    return pd.DataFrame({"q": range(len(dates))}, index=dates)


def test_locked_period_refused(df):
    with pytest.raises(PermissionError):
        select(df, "locked")
    assert len(select(df, "locked", unlock=True)) == 5021


def test_select_includes_both_ends(df):
    out = select(df, "train")
    assert str(out.index[0].date()) == "1988-01-01"
    assert str(out.index[-1].date()) == "1997-12-31"


def test_periods_do_not_overlap():
    spans = sorted(PERIODS.values())
    for (_, end), (start, _) in zip(spans, spans[1:]):
        assert end < start


def test_folds_stable():
    ids = [str(i) for i in range(1000, 1671)]
    a, b = folds(ids), folds(ids[::-1])
    assert a == b
    sizes = pd.Series(a).value_counts()
    assert set(sizes.index) == set(range(5)) and sizes.max() - sizes.min() <= 1


def test_regions_keep_river_basins_whole():
    ids = [f"{area}{n:03d}" for area in (*range(1, 98), 101) for n in range(1, 8)]
    got = regions(ids)
    assert got == regions(ids[::-1])
    assert set(got.values()) == set(range(10))
    by_area = {}
    for g, r in got.items():
        by_area.setdefault(g[:-3], set()).add(r)
    assert all(len(r) == 1 for r in by_area.values())
    sizes = pd.Series(got).value_counts()
    assert sizes.max() <= 1.5 * sizes.min()


def test_islands_go_with_the_nearest_mainland():
    ids = [f"{area}{n:03d}" for area in (*range(1, 98), 101, 102) for n in range(1, 8)]
    got = regions(ids)
    assert got["101001"] == got["42001"]  # Isle of Wight with Hampshire
    assert got["102001"] == got["65001"]  # Anglesey with north-west Wales
