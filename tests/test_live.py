import io
import json
import re
from datetime import date, datetime, timedelta, timezone

import netCDF4
import numpy as np
import pytest

from ukhydro import gauges, grids, hbv, live, live_setup, pet, ukv

N = 2
NOW = datetime(2026, 10, 12, 10, 30, tzinfo=timezone.utc)
AMPLE = lambda: 900


class Bucket:
    def __init__(self):
        self.files = {}

    def get(self, key):
        return self.files.get(key)

    def put(self, key, body, kind=""):
        self.files[key] = body


def make_setup(start="2026-10-01"):
    middle = 1.0
    params = {f"param_{k}": np.full(N, {"tt": 0.0, "maxbas": 2.0, "gw_loss": 0.0}.get(k, np.sqrt(lo * hi) if lo > 0 else middle))
              for k, (lo, hi) in hbv.PARAMS.items()}
    return {"gauge_id": np.array(["1001", "2001"]), "area": np.array([86.4, 172.8]),
            "latitude": np.array([51.0, 57.0]), "start_day": np.datetime64(start),
            "rain_factor": np.ones((12, N)), "temperature_shift": np.zeros((12, N)),
            "pet_factor": np.ones((12, N)), "series": np.array(["ea:m-one", ""]),
            "cell": np.array([0, 1, 5]), "share": np.array([0.25, 0.75, 1.0]),
            "first": np.array([0, 2, 3])} | params | {f"store_{k}": np.full(N, 10.0) for k in hbv.STORES}


def file_for(name, moved=0):
    """A UKV file: 0.5 mm of rain each hour, or 10 degC."""
    rain = ukv.RAIN in name
    d = netCDF4.Dataset("x", "w", memory=1)
    d.createDimension("y", grids.UKV.ny)
    d.createDimension("x", grids.UKV.nx)
    for axis, g0, step in (("x", grids.UKV.x0, grids.UKV.dx), ("y", grids.UKV.y0, grids.UKV.dy)):
        v = d.createVariable(f"projection_{axis}_coordinate", "f4", (axis,))
        v[:] = moved + g0 + step * np.arange(len(d.dimensions[axis]))
    v = d.createVariable("field", "f4", ("y", "x"), zlib=True)
    v.units = "m" if rain else "K"
    v[:] = 0.0005 if rain else 283.15
    return bytes(d.close())


@pytest.fixture(scope="module")
def files():
    return {f: file_for(f) for f in (ukv.RAIN, ukv.TEMPERATURE)}


@pytest.fixture
def weather(files):
    return lambda name: files[ukv.RAIN if ukv.RAIN in name else ukv.TEMPERATURE]


def flows(url):
    if "sepa" in url:
        ts = re.search(r"ts_id=(\d+)", url).group(1)
        return json.dumps([{"ts_id": ts, "data": [["2026-10-01T09:00:00.000Z", 3.0],
                                                  ["2026-10-02T09:00:00.000Z", None]]}])
    first, last = (date.fromisoformat(d) for d in re.findall(r"date=(\S{10})", url))
    head = "measure,dateTime,date,value,completeness,quality,qcode\n"
    days = [first + timedelta(days=k) for k in range((last - first).days + 1)]
    return head + "".join(f"http://x/m-one,{d}T09:00:00,{d},2.0,Complete,Unchecked,\n" for d in days)


def test_needed_files_cover_the_day_once():
    items = ukv.needed(date(2026, 12, 28))
    ends = sorted(run + timedelta(hours=h) for run, h, f in items if f == ukv.RAIN)
    assert ends == [datetime(2026, 12, 28, 10) + timedelta(hours=k) for k in range(24)]
    assert len(items) == 32
    assert ukv.name(*items[0]) == ("20261228T0900Z/20261228T1000Z-PT0001H00M-"
                                   "precipitation_accumulation-PT01H.nc")


def test_day_weather_units_and_fallback(weather):
    setup = make_setup()
    missing = "20261228T0900Z/20261228T1000Z"
    rain, temperature, replaced = ukv.day_weather(
        date(2026, 12, 28), setup, lambda n: None if n.startswith(missing) else weather(n))
    assert rain == pytest.approx([12, 12], rel=1e-4)
    assert temperature == pytest.approx([10, 10], abs=1e-3)
    assert replaced == 1
    with pytest.raises(ukv.Missing):
        ukv.day_weather(date(2026, 12, 28), setup, lambda n: None)


def test_grid_change_is_refused():
    with pytest.raises(ValueError, match="moved"):
        ukv.read(file_for(ukv.RAIN, moved=2000))


def test_average_uses_shares_and_skips_missing_cells():
    w = make_setup()
    field = np.array([[4.0, 8.0, 0, 0], [0, 3.0, 0, 0]])
    assert grids.average(field, w) == pytest.approx([7, 3])
    field[0, 0] = np.nan  # a quarter of the first catchment
    assert grids.average(field, w) == pytest.approx([8, 3])
    field[1, 1] = np.nan
    assert np.isnan(grids.average(field, w)[1])


def test_weights_of_a_square_catchment():
    from shapely import box
    grid = grids.Grid("EPSG:27700", 500, 1000, 10, 500, 1000, 10)
    w = grids.weights([box(2000, 3000, 4000, 4000)], grid)
    assert w["cell"].tolist() == [32, 33] and w["share"].tolist() == [0.5, 0.5]


@pytest.mark.parametrize("hour, day", [(8, 28), (9, 29), (23, 29)])
def test_last_complete_day(hour, day):
    now = datetime(2026, 12, 30, hour, 30, tzinfo=timezone.utc)
    assert live.last_complete_day(now) == date(2026, 12, day)


def test_flow_units_and_incomplete_days():
    get = lambda url: flows(url).replace("10-02,2.0,Complete", "10-02,2.0,Incomplete")
    q, problems = gauges.daily_flows(["2026-10-01", "2026-10-02"], ["ea:m-one", "", "sepa:77"],
                                     [86.4, 1, 86.4], get)
    assert not problems
    assert q[0] == pytest.approx([2, np.nan, 3], nan_ok=True)  # 2 m3/s over 86.4 km2 is 2 mm a day
    assert np.isnan(q[1]).all()


def test_one_flow_service_can_fail_alone():
    def get(url):
        return '{"type": "error", "message": "no credit"}' if "sepa" in url else flows(url)
    q, problems = gauges.daily_flows(["2026-10-01"], ["ea:m-one", "sepa:77"], [86.4, 86.4], get)
    assert q[0, 0] == pytest.approx(2) and np.isnan(q[0, 1])
    assert len(problems) == 1 and "SEPA flows not updated" in problems[0]


def test_run_catches_up_then_repeats_exactly(weather):
    b = Bucket()
    live.run(b, NOW, AMPLE, weather, flows, make_setup())
    first = json.loads(b.files[live.LATEST])
    assert first["days"] == [f"2026-10-{d:02d}" for d in range(8, 12)]
    assert first["catchments"]["1001"]["observed"] == [2.0] * 4
    assert "observed" not in first["catchments"]["2001"]
    assert first["version"] and "commit" in first

    def no_download(name):
        raise AssertionError("weather already held was read again")
    live.run(b, NOW, AMPLE, no_download, flows, make_setup())
    assert json.loads(b.files[live.LATEST]) == first


def test_two_short_runs_equal_one_long_run(weather):
    one, two = Bucket(), Bucket()
    live.run(one, NOW, AMPLE, weather, flows, make_setup())
    live.run(two, NOW - timedelta(days=3), AMPLE, weather, flows, make_setup())
    live.run(two, NOW, AMPLE, weather, flows, make_setup())
    assert json.loads(one.files[live.LATEST])["catchments"] == json.loads(two.files[live.LATEST])["catchments"]


def test_missing_weather_publishes_what_it_can_then_fails(weather):
    b = Bucket()
    late = lambda n: None if n[:8] >= "20261010" else weather(n)
    with pytest.raises(RuntimeError, match="stop at 2026-10-09"):
        live.run(b, NOW, AMPLE, late, flows, make_setup())
    out = json.loads(b.files[live.LATEST])
    assert out["days"][-1] == "2026-10-09" and "stops early" in out["notes"][0]


def test_flow_service_failure_does_not_stop_the_run(weather):
    def down(url):
        raise OSError("429")
    b = Bucket()
    live.run(b, NOW, AMPLE, weather, down, make_setup())
    assert "not updated" in json.loads(b.files[live.LATEST])["notes"][0]


def test_new_setup_starts_again(weather):
    b = Bucket()
    live.run(b, NOW, AMPLE, weather, flows, make_setup())
    live.run(b, NOW, AMPLE, weather, flows, make_setup("2026-10-03"))
    with np.load(io.BytesIO(b.files[live.WEATHER])) as z:
        assert z["day"][0] == np.datetime64("2026-10-04")


def test_out_of_time_keeps_progress(weather):
    left = iter([900, 900, 900] + [10] * 50)
    b = Bucket()
    with pytest.raises(RuntimeError, match="stop at 2026-10-04"):
        live.run(b, NOW, lambda: next(left), weather, flows, make_setup())
    live.run(b, NOW, AMPLE, weather, flows, make_setup())
    assert json.loads(b.files[live.LATEST])["days"][-1] == "2026-10-11"


def test_evaporation_formula_and_scaling():
    # FAO 56, example 8: 20 degrees south on 3 September gives 32.2 MJ/m2/day.
    assert pet.sunshine([-20], [246])[0, 0] * 2.45 == pytest.approx(32.2, abs=0.1)
    month = np.repeat(np.arange(1, 13), 10)
    raw = np.random.default_rng(1).uniform(1, 2, (120, N))
    scale = pet.monthly_scale(raw, 3 * raw, month)
    assert scale == pytest.approx(np.full((12, N), 3))


def test_adjustments_recover_a_known_difference():
    day = np.arange(np.datetime64("2025-01-01"), np.datetime64("2026-01-01"))
    x = np.random.default_rng(2).gamma(1, 3, (365, N))
    assert live_setup.rain_factor(x, 1.2 * x) == pytest.approx(np.full((12, N), 1.2))
    shift = live_setup.month(day)[:, None] / 10
    assert live_setup.monthly_shift(x, x + shift, day)[:, 0] == pytest.approx(np.arange(12) / 10)


def test_gauge_lookup_takes_daily_mean_flow_only():
    station = {"nrfaStationID": 1001, "measures": [{"@id": f"http://x/{m}"} for m in (
        "a-temp-m-86400-C-qualified", "a-flow-max-86400-m3s-qualified", "a-flow-m-86400-m3s-qualified")]}
    assert live_setup.england_series(["1001", "2001"], [station]) == ["ea:a-flow-m-86400-m3s-qualified", ""]


def test_only_recent_days_are_published(weather, monkeypatch):
    monkeypatch.setattr(live, "PUBLISH", 2)
    b = Bucket()
    live.run(b, NOW, AMPLE, weather, flows, make_setup())
    out = json.loads(b.files[live.LATEST])
    assert out["days"] == ["2026-10-10", "2026-10-11"]
    assert out["layout"] == 1 and out["forecast_from"] is None
    assert all(len(c["simulated"]) == len(c["rain"]) == 2 for c in out["catchments"].values())
