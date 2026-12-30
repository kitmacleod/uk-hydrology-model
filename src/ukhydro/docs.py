"""Fill the generated parts of the documentation from the code and `results/`.

    python -m ukhydro.docs           rewrite them
    python -m ukhydro.docs --check   change nothing, and fail if any are out of date

In a Markdown file, everything between the
lines `<!-- generated: NAME -->` and `<!-- end -->` is replaced by the output of BLOCKS[NAME].
"""
import argparse
import inspect
import json
import re
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from ukhydro import __version__, geology, hbv, regional, topmodel
from ukhydro import calibrate as cal
from ukhydro.protocol import PERIODS

ROOT = Path(__file__).parents[2]
BLOCK = re.compile(r"^(<!-- generated: ([\w-]+) -->\n)(?:(?!<!-- generated:).)*?^(<!-- end -->)$", re.S | re.M)

LOCAL, REGIONAL = "hbv_local", "hbv_regional"
TOPMODEL, MEAN = "topmodel_local", "hbv_topmodel_mean"
RANDOM_OUT, REGION_OUT = "hbv_ungauged", "hbv_ungauged_region"
REGION_OUT_AVERAGED = "hbv_ungauged_region_averaged"
NEAREST, NEAREST_REGION = "hbv_nearest", "hbv_nearest_region"


def scores(name: str, period: str = "test") -> pd.DataFrame:
    df = pd.read_csv(ROOT / "results" / f"{name}_scores.csv", dtype={"gauge_id": str})
    return df[df.period == period].set_index("gauge_id")


def table(header: list[str], rows: list[list]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(map(str, r)) + " |" for r in lines)


def number(x: float) -> str:
    return f"{x:.2f}"


def percent(x: float, digits: int = 0) -> str:
    return f"{round(x, digits) + 0.0:.{digits}f}%"  # adding 0.0 turns -0 into 0


# Each measure as (label, function of one period's scores).
COUNT = ("Catchments", lambda d: d.nse.count())
NSE = ("NSE", lambda d: number(d.nse.median()))
KGE = ("KGE", lambda d: number(d.kge.median()))
BOTH = ("NSE / KGE", lambda d: f"{number(d.nse.median())} / {number(d.kge.median())}")
BIAS = ("Flow bias", lambda d: percent(d.pbias.median(), 1))
ABS_BIAS = ("Absolute flow bias", lambda d: percent(d.pbias.abs().median(), 1))
PEAK = ("Error in yearly peak", lambda d: percent(d.peak_error.median()))
LOW = ("Bias on low-flow days", lambda d: percent(d.low_flow_bias.median()))
BELOW_ZERO = ("Catchments with NSE below 0", lambda d: (d.nse < 0).sum())


def by_measure(first: str, columns: dict[str, pd.DataFrame], measures: list) -> str:
    """One row per measure, one column per set of scores."""
    return table([first, *columns], [[label, *(f(d) for d in columns.values())] for label, f in measures])


def local_scores() -> str:
    periods = {"Train": "train", "Validation": "validation", "Test": "test"}
    return by_measure("Median", {k: scores(LOCAL, p) for k, p in periods.items()},
                      [COUNT, NSE, KGE, BIAS, PEAK, LOW])


def natural_catchments() -> set[str]:
    """Gauges in the UK Benchmark Network, from the website's copy of the CAMELS-GB flag."""
    site = json.loads((ROOT / "site/public/data/catchments.json").read_text())
    return {c["id"] for c in site["catchments"] if c["natural"]}


def local_scorecard() -> str:
    """The measures that the main table leaves out."""
    df = scores(LOCAL)
    natural = df.index.isin(natural_catchments())
    middle = lambda label, column, show: (label, lambda d: show(d[column].median()))
    return by_measure("Test medians", {"All": df, "Near-natural": df[natural], "Other": df[~natural]}, [
        COUNT,
        middle("KGE: timing (correlation)", "kge_r", number),
        middle("KGE: variability ratio", "kge_alpha", number),
        middle("KGE: volume ratio", "kge_beta", number),
        middle("NSE of log flow", "log_nse", number),
        middle("Highest 2% of flows, error", "fdc_high", percent),
        middle("Slope of flow duration curve, error", "fdc_mid", percent),
        middle("Lowest 30% of flows, error", "fdc_low", percent),
        middle("Baseflow index, error", "bfi_error", lambda x: f"{x:.3f}"),
        middle("Yearly peak timing, days out", "peak_timing", lambda x: f"{x:.1f}"),
    ])


def model_scores() -> str:
    """The calibrated models and their average, side by side."""
    middle = lambda label, column, show: (label, lambda d: show(d[column].median()))
    return by_measure("Test medians", {
        "HBV": scores(LOCAL), "TOPMODEL": scores(TOPMODEL), "Average of both": scores(MEAN),
    }, [COUNT, NSE, KGE, middle("NSE of log flow", "log_nse", number), BIAS, PEAK,
        middle("Highest 2% of flows, error", "fdc_high", percent),
        middle("Slope of flow duration curve, error", "fdc_mid", percent),
        middle("Lowest 30% of flows, error", "fdc_low", percent), BELOW_ZERO])


def regional_scores() -> str:
    return by_measure("Test medians", {
        "Calibrated per catchment": scores(LOCAL), "Learned, all catchments": scores(REGIONAL),
        "Learned, catchment held out": scores(RANDOM_OUT), "Copied from nearest gauge": scores(NEAREST),
    }, [NSE, KGE, ABS_BIAS, PEAK, BELOW_ZERO])


def region_scores() -> str:
    rows = [[f"{who}: {label}", f(scores(a)), f(scores(b))]
            for label, f in [BOTH, (BELOW_ZERO[0].lower().replace("nse", "NSE"), BELOW_ZERO[1])]
            for who, a, b in [("Learned", RANDOM_OUT, REGION_OUT), ("Nearest gauge", NEAREST, NEAREST_REGION)]]
    return table(["Test medians", "Random groups held out", "Regions held out"], rows)


def averaged_scores() -> str:
    return by_measure("Test medians", {
        "One network, old inputs": scores(REGION_OUT),
        "Four networks, bedrock in two": scores(REGION_OUT_AVERAGED),
    }, [COUNT, NSE, KGE, BELOW_ZERO, PEAK, LOW])


def summary_scores() -> str:
    """The table on the methods page: one row per way of setting the parameters."""
    rows = [("Gauged: calibrated on its own flow", LOCAL),
            ("Ungauged: learned, whole region held out", REGION_OUT_AVERAGED),
            ("Ungauged: copied from the nearest gauge outside the region", NEAREST_REGION)]
    measures = [COUNT, NSE, KGE, PEAK, LOW, BELOW_ZERO]
    return table(["River treated as", *(label for label, _ in measures)],
                 [[label, *(f(scores(name)) for _, f in measures)] for label, name in rows])


def periods() -> str:
    day = lambda s: f"{(d := date.fromisoformat(s)).day} {d:%B %Y}"
    return table(["Use", "From", "To"], [[k.replace("warmup", "warm-up").capitalize(), day(a), day(b)] for k, (a, b) in PERIODS.items()])


def parameters(model=hbv) -> str:
    """Names and ranges from PARAMS; meanings from the comment beside each entry."""
    meaning = dict(re.findall(r'^    "(\w+)": \(.*?\),  # (.+)$', inspect.getsource(model), re.M))
    return table(["Parameter", "Meaning", "Lowest", "Highest"], [
        [f"`{k}`", meaning[k].replace("degC", "°C"), f"{lo:g}", f"{hi:g}"]
        for k, (lo, hi) in model.PARAMS.items()])


def settings() -> str:
    default = {k: p.default for k, p in inspect.signature(cal.calibrate).parameters.items()}
    inputs = len(regional.STATIC) + len(geology.COLUMNS) + 6  # six climate inputs, made in `attributes`
    return table(["Setting", "Value"], [
        ["Flow needed to use or score a period", f"{cal.MIN_COVERAGE:.0%} of days"],
        ["Calibration: random starts per catchment", default["starts"]],
        ["Calibration: optimiser steps", default["steps"]],
        ["Learned parameters: most inputs to a network", inputs],
        ["Learned parameters: hidden layers", " and ".join(map(str, regional.HIDDEN)) + " units"],
    ])


def adr_index() -> str:
    """Every record's title and the first words of its status line."""
    rows = []
    for path in sorted((ROOT / "docs/adr").glob("[0-9]*.md")):
        text = path.read_text()
        title = re.match(r"# (\d{4})\. (.+)", text)
        status = re.search(r"^\*\*Status:\*\* ([^,.\n]+)", text, re.M)
        if not title or not status:
            raise ValueError(f"{path}: needs a '# NNNN. Title' heading and a '**Status:**' line")
        if not path.name.startswith(title[1]):
            raise ValueError(f"{path}: the number in the heading differs from the file name")
        rows.append([f"[{title[1]}]({path.name})", title[2], status[1]])
    numbers = [r[0][:5] for r in rows]
    if len(set(numbers)) < len(numbers):
        raise ValueError("two decision records share a number")
    return table(["No.", "Decision", "Status"], rows)


BLOCKS = {
    "version": lambda: f"Describes version {__version__} of the code.",
    "periods": periods,
    "hbv-parameters": parameters,
    "topmodel-parameters": lambda: parameters(topmodel),
    "model-scores": model_scores,
    "settings": settings,
    "summary-scores": summary_scores,
    "hbv-local-scores": local_scores,
    "hbv-local-scorecard": local_scorecard,
    "hbv-regional-scores": regional_scores,
    "hbv-region-scores": region_scores,
    "hbv-averaged-scores": averaged_scores,
    "adr-index": adr_index,
}


def fill(text: str) -> str:
    if len(re.findall("^<!-- generated:", text, re.M)) != len(BLOCK.findall(text)):
        raise ValueError("a generated block is malformed or has no <!-- end -->")
    return BLOCK.sub(lambda m: f"{m[1]}\n{BLOCKS[m[2]]()}\n\n{m[3]}", text)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    stale = []
    for path in sorted((ROOT / "docs").rglob("*.md")):
        old = path.read_text()
        new = fill(old)
        if new != old:
            stale.append(str(path.relative_to(ROOT)))
            if not args.check:
                path.write_text(new)
    if args.check and stale:
        sys.exit("Out of date: " + ", ".join(stale) + "\nRun `uv run python -m ukhydro.docs`, check that "
                 "the text around the new numbers still holds, and commit the result.")
    print("updated: " + ", ".join(stale) if stale else "documentation is up to date")


if __name__ == "__main__":
    main()
