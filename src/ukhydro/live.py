"""The daily live run: yesterday's weather in, simulated and measured flows out.

Runs in AWS Lambda once a day (infra/bootstrap.yaml). It keeps the catchment weather since a
fixed start date in the data bucket, adds any days that are missing, and runs HBV over the
whole span from stored starting conditions. Nothing else is carried from one day to the next,
so a failed day is repaired by the next run, and running twice gives the same answer.

Needs only numpy and netCDF4. boto3 is supplied by Lambda.
"""
import io
import json
import os
from datetime import date, datetime, timedelta, timezone
from importlib.metadata import version
from pathlib import Path

import numpy as np

from ukhydro import gauges, hbv, pet, ukv

SETUP = Path(__file__).with_name("live_setup.npz")  # written by ukhydro.live_setup
BUILD = Path(__file__).with_name("build.json")  # written when the job is packaged
WEATHER, LATEST = "live/weather.npz", "live/latest.json"
LAYOUT = 1  # raise when latest.json changes in a way that readers must know about
PUBLISH = 90  # days in latest.json; the full weather record stays in weather.npz
RECHECK = 10  # days of measured flow to fetch again, because values are revised
CHUNK = 31  # days of measured flow in one request
SPARE = 180  # seconds kept back: longer than one flow request with its retry, then the model


class Bucket:
    """The few S3 calls the job makes."""
    def __init__(self, name: str):
        import boto3
        self.s3, self.name = boto3.client("s3"), name

    def get(self, key: str) -> bytes | None:
        try:
            return self.s3.get_object(Bucket=self.name, Key=key)["Body"].read()
        except self.s3.exceptions.NoSuchKey:
            return None

    def put(self, key: str, body: bytes, kind: str = "application/octet-stream") -> None:
        self.s3.put_object(Bucket=self.name, Key=key, Body=body, ContentType=kind)


def last_complete_day(now: datetime) -> date:
    """The latest day, 09:00 to 09:00 UTC, that has ended."""
    return (now - timedelta(hours=9)).date() - timedelta(days=1)


def load_weather(body: bytes | None, setup) -> dict[str, np.ndarray]:
    n = len(setup["gauge_id"])
    if body is not None:
        with np.load(io.BytesIO(body)) as z:
            kept = {k: z[k] for k in z.files}
        if (kept.pop("gauge_id").tolist() == setup["gauge_id"].tolist()
                and kept.pop("start_day") == setup["start_day"]):
            return kept
        print("The set-up has changed, so the weather is read again from the start")
    return {"day": np.empty(0, "datetime64[D]"), "rain": np.empty((0, n), np.float32),
            "temperature": np.empty((0, n), np.float32), "flow": np.empty((0, n), np.float32)}


def save_weather(kept, setup) -> bytes:
    out = io.BytesIO()
    np.savez_compressed(out, gauge_id=setup["gauge_id"], start_day=setup["start_day"], **kept)
    return out.getvalue()


def add_weather(kept, setup, until: date, seconds_left, get=ukv.fetch) -> list[str]:
    """Append each missing day in order. Stops early if time runs out."""
    weights = {k: setup[k] for k in ("cell", "share", "first")}
    notes = []
    day = setup["start_day"].astype(date) + timedelta(days=1 + len(kept["day"]))
    while day <= until:
        if seconds_left() < SPARE:
            notes.append(f"out of time before {day}; the next run continues")
            break
        rain, temperature, replaced = ukv.day_weather(day, weights, get)
        if not (np.isfinite(rain).all() and np.isfinite(temperature).all()):
            raise ValueError(f"{day}: weather has gaps")
        if replaced:
            notes.append(f"{day}: {replaced} weather files taken from an earlier forecast")
        kept["day"] = np.append(kept["day"], np.datetime64(day))
        for name, x in (("rain", rain), ("temperature", temperature),
                        ("flow", np.full(len(rain), np.nan))):
            kept[name] = np.vstack([kept[name], x[None].astype(np.float32)])
        day += timedelta(days=1)
    return notes


def add_flows(kept, setup, seconds_left, get=gauges.fetch) -> list[str]:
    """Fetch measured flow for recent days, and for older ones that have none yet."""
    empty = np.flatnonzero(np.isnan(kept["flow"]).all(1))
    n = len(kept["day"])
    end, stop = n, min([n - RECHECK, *empty])
    while end > max(stop, 0):
        if seconds_left() < SPARE:
            return ["out of time for measured flows; the next run continues"]
        part = slice(max(end - CHUNK, 0), end)
        try:
            new = gauges.daily_flows(kept["day"][part], setup["measure"], setup["area"], get)
        except (OSError, KeyError, ValueError) as e:  # flows are a check, not an input
            return [f"measured flows not updated: {type(e).__name__}: {e}"]
        kept["flow"][part] = np.where(np.isnan(new), kept["flow"][part], new)
        end = part.start
    return []


def forcing(rain, temperature, day, setup):
    """Live weather adjusted to match, on average, the data HBV was calibrated on."""
    day = np.asarray(day, "datetime64[D]")
    month = day.astype("datetime64[M]").astype(int) % 12
    day_of_year = (day - day.astype("datetime64[Y]")).astype(int) + 1
    t = temperature + setup["temperature_shift"][month]
    p = rain * setup["rain_factor"][month]
    return p, pet.oudin(t, setup["latitude"], day_of_year) * setup["pet_factor"][month], t


def simulate(kept, setup) -> np.ndarray:
    """Daily flow in mm, shaped (day, catchment)."""
    params = {k: setup[f"param_{k}"] for k in hbv.PARAMS}
    start = {k: setup[f"store_{k}"] for k in hbv.STORES}
    flow, _ = hbv.simulate(params, *forcing(kept["rain"], kept["temperature"], kept["day"], setup),
                           start=start, xp=np)
    if not np.isfinite(flow).all():
        raise ValueError("the model produced a missing flow")
    return flow


def report(kept, setup, flow, now: datetime, notes: list[str]) -> dict:
    """What the website reads. Flows are in mm/day; multiply by area / 86.4 for m3/s."""
    tidy = lambda x: [None if np.isnan(v) else float(f"{v:.3g}") for v in x.tolist()]
    # Routed flow is only approximate at the very start.
    skip = max(hbv.MAX_ROUTING_DAYS - 1, len(kept["day"]) - PUBLISH)
    build = json.loads(BUILD.read_text()) if BUILD.exists() else {}
    return {"layout": LAYOUT, "model": "hbv_local", "version": version("ukhydro"), "commit": build.get("commit"),
            "made_at": now.isoformat(timespec="seconds"), "units": "mm/day",
            "forecast_from": None,  # the first forecast day, once forecasts are added
            "days": [str(d) for d in kept["day"][skip:]], "notes": notes,
            "catchments": {g: {"simulated": tidy(flow[skip:, i]), "rain": tidy(kept["rain"][skip:, i])}
                           | ({"observed": tidy(kept["flow"][skip:, i])} if setup["measure"][i] else {})
                           for i, g in enumerate(setup["gauge_id"].tolist())}}


def run(bucket, now: datetime, seconds_left, get_weather=ukv.fetch, get_flow=gauges.fetch,
        setup=None) -> dict:
    if setup is None:
        with np.load(SETUP) as z:
            setup = {k: z[k] for k in z.files}
    until = last_complete_day(now)
    kept = load_weather(bucket.get(WEATHER), setup)
    failure, notes = None, []
    try:
        notes += add_weather(kept, setup, until, seconds_left, get_weather)
    except (ukv.Missing, OSError, ValueError) as e:
        failure = e
        notes.append(f"weather stops early: {type(e).__name__}: {e}")
    if not len(kept["day"]):
        raise RuntimeError("no weather could be read") from failure
    bucket.put(WEATHER, save_weather(kept, setup))  # safe, whatever happens next
    notes += add_flows(kept, setup, seconds_left, get_flow)
    bucket.put(WEATHER, save_weather(kept, setup))

    out = report(kept, setup, simulate(kept, setup), now, notes)
    body = json.dumps(out, separators=(",", ":"), allow_nan=False).encode()
    bucket.put(LATEST, body, "application/json")
    bucket.put(f"live/runs/{kept['day'][-1]}.json", body, "application/json")
    summary = {"last_day": out["days"][-1] if out["days"] else None, "wanted": str(until),
               "version": out["version"], "commit": out["commit"], "notes": notes}
    print(json.dumps(summary))
    if kept["day"][-1] < np.datetime64(until):
        # Everything possible is saved by now. Failing raises the alarm, and makes Lambda try
        # twice more, which also finishes a long catch-up.
        raise RuntimeError(f"live flows stop at {kept['day'][-1]}, wanted {until}") from failure
    return summary


def handler(event, context):
    return run(Bucket(os.environ["BUCKET"]), datetime.now(timezone.utc),
               lambda: context.get_remaining_time_in_millis() / 1000)
