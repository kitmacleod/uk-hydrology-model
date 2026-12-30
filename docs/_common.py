"""Numbers and figures shared by the documentation pages, read from `results/` as they are built."""
import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from IPython.display import Markdown

from ukhydro import docs

plt.rcParams.update({
    "font.size": 11, "axes.labelsize": 11, "xtick.labelsize": 10, "ytick.labelsize": 10,
    "axes.spines.top": False, "axes.spines.right": False, "figure.constrained_layout.use": True,
    "axes.titlelocation": "left", "axes.titlesize": 11, "svg.fonttype": "path",
})

CALIBRATED, LEARNED, FIRST, COPIED = "#1b1b1b", "#0b6fb8", "#7fb2d9", "#b5541c"


def nse(name: str) -> str:
    """Median test NSE of one table in `results/`."""
    return docs.number(docs.scores(name).nse.median())


def below_zero(name: str) -> str:
    return str(int((docs.scores(name).nse < 0).sum()))


def peak_timing(name: str) -> str:
    """Median error in the timing of yearly peaks, in days."""
    return f"{docs.scores(name).peak_timing.median():.1f}"


def share_beating(name: str, *others: str) -> str:
    """Share of catchments where one table's NSE is above that of all the others."""
    d = pd.DataFrame({n: docs.scores(n).nse for n in (name, *others)}).dropna()
    return docs.percent(100 * (d[name] > d[list(others)].max(axis=1)).mean())


def topmodel_wins(kind: str, name: str, group: str = "all") -> str:
    """Share of catchments where TOPMODEL has a smaller error than HBV in the test years."""
    d = pd.read_csv(docs.ROOT / "results/compare_test.csv").set_index(["kind", "class", "group", "model"])
    return docs.percent(100 * d.better[kind, name, group, "topmodel"])


def recession_exponents() -> list[list[str]]:
    """Median exponent of falling flow by type of catchment, in the test years."""
    d = pd.read_csv(docs.ROOT / "results/compare_test.csv").query("kind == 'recession exponent'")
    d = d.set_index(["group", "model"])
    names = {"wet": "Wet", "middling": "Middling", "dry": "Dry, not Chalk", "Chalk": "Chalk"}
    return [[label, f"{d.observed[g, 'hbv']:.1f}", *(f"{d.simulated[g, m]:.1f}" for m in ("hbv", "topmodel"))]
            for g, label in names.items()]


def nse_near_natural(name: str, group: str) -> str:
    """Median test NSE in one type of near-natural catchment."""
    kind = pd.read_csv(docs.ROOT / "results/glue_topmodel.csv", dtype={"gauge_id": str}).set_index("gauge_id").group
    return docs.number(docs.scores(name).nse.reindex(kind.index[kind == group]).median())


def identified(model: str) -> str:
    """Parameters the flow record narrows down (distance over 0.2) in the median catchment."""
    d = pd.read_csv(docs.ROOT / f"results/glue_{model}.csv").filter(regex="^d_(?!.*_(half|twice)$)")
    return f"{(d > 0.2).sum(axis=1).median():.0f} of {d.shape[1]}"


def baseflow_index() -> pd.Series:
    """The `baseflow_index_ceh` attribute, from the website's data."""
    data = json.loads((docs.ROOT / "site/public/data/catchments.json").read_text())
    return pd.Series({c["id"]: c["bfi"] for c in data["catchments"]})


GROUPS = ["up to 0.4", "0.4 to 0.6", "0.6 to 0.8", "above 0.8"]


def by_baseflow(names: dict[str, str]) -> tuple[pd.DataFrame, pd.Series]:
    """Median test NSE for each baseflow index group and set of scores, and the group sizes."""
    table = pd.DataFrame({label: docs.scores(name).nse for label, name in names.items()}).dropna()
    group = pd.cut(baseflow_index().reindex(table.index), [0, 0.4, 0.6, 0.8, 1], labels=GROUPS)
    grouped = table.groupby(group, observed=True)
    return grouped.median(), grouped.size()


def share_above(ax, name: str, colour: str, style: str, label: str) -> None:
    """Share of catchments scoring at least each NSE."""
    x = np.sort(docs.scores(name).nse.dropna())
    ax.plot(x, 100 * (1 - np.arange(len(x)) / len(x)), color=colour, ls=style, lw=2, label=label)
