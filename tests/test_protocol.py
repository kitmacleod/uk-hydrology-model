import pandas as pd
import pytest

from ukhydro.protocol import PERIODS, folds, select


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
