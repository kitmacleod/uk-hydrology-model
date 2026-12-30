"""Draw the figures for ../compare-models.md: `uv run python docs/results/figures/compare_models.py`."""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

HERE = Path(__file__).parent
RESULTS = HERE.parents[2] / "results"
GROUPS = {"wet": "Wet", "middling": "Middling", "dry": "Dry, not Chalk", "Chalk": "Chalk"}
DAYS = [("season", "winter", "Winter"), ("season", "spring", "Spring"), ("season", "summer", "Summer"),
        ("season", "autumn", "Autumn"), None,
        ("wetness", "wet", "After a wet 90 days"), ("wetness", "middling", "After a middling 90 days"),
        ("wetness", "dry", "After a dry 90 days"), None,
        ("phase", "rising", "Flow rising"), ("phase", "falling, high", "Falling, above median"),
        ("phase", "falling, low", "Falling, below median")]


def style():
    plt.rcParams.update({"font.size": 10, "axes.labelsize": 10, "axes.titlesize": 11, "axes.titlelocation": "left",
                         "xtick.labelsize": 9, "ytick.labelsize": 10, "legend.fontsize": 10, "legend.frameon": False,
                         "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 200})


def who_is_better():
    data = {p: pd.read_csv(RESULTS / f"compare_{p}.csv").query("model == 'topmodel'")
            .set_index(["kind", "class", "group"]) for p in ("validation", "test")}
    fig, axes = plt.subplots(1, 4, figsize=(9.5, 4.6), sharex=True, sharey=True, layout="constrained")
    rows = [(-i, r) for i, r in enumerate(DAYS) if r]
    for ax, (key, name) in zip(axes, GROUPS.items()):
        ax.axvline(50, color="#6B6B6B", lw=1, zorder=0)
        for y, (kind, cls, _) in rows:
            a, b = (100 * data[p].better[kind, cls, key] for p in data)
            ax.plot([a, b], [y, y], color="#B0B0B0", lw=2, zorder=1)
            ax.plot(a, y, "o", ms=7, mfc="white", mec="#0B5C8A", mew=1.6, label="1975–1980" if y == 0 else None)
            ax.plot(b, y, "o", ms=7, color="#0B5C8A", label="1998–2008" if y == 0 else None)
        n = [int(data[p].catchments["season", "winter", key]) for p in data]
        ax.set_title(f"{name}\n{n[0]} and {n[1]} catchments")
        ax.set_xlim(0, 80)
        ax.set_xticks([0, 25, 50, 75])
        ax.grid(axis="x", color="#E6E6E6", lw=0.8)
        ax.set_axisbelow(True)
    axes[0].set_yticks([y for y, _ in rows], [r[2] for _, r in rows])
    fig.supxlabel("Catchments where TOPMODEL has the smaller error than HBV (%)", fontsize=10)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside upper right", ncols=2)
    return fig


def identifiability():
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 4.6), width_ratios=[8, 14], layout="constrained")
    for ax, (model, title) in zip(axes, {"topmodel": "TOPMODEL, 8 parameters", "hbv": "HBV, 14 parameters"}.items()):
        d = pd.read_csv(RESULTS / f"glue_{model}.csv")
        names = [c[2:] for c in d if c.startswith("d_") and not c.endswith(("_half", "_twice"))]
        table = d.groupby("group")[[f"d_{k}" for k in names]].median().loc[list(GROUPS)]
        image = ax.imshow(table, cmap="Blues", vmin=0, vmax=0.7, aspect="auto")
        for i, row in enumerate(table.to_numpy()):
            for j, v in enumerate(row):
                ax.text(j, i, f"{v:.1f}", ha="center", va="center", fontsize=9, color="white" if v > 0.4 else "black")
        ax.set_xticks(range(len(names)), names, rotation=60, ha="right", rotation_mode="anchor")
        counts = d.group.value_counts()
        ax.set_yticks(range(4), [f"{v} ({counts[k]})" for k, v in GROUPS.items()] if model == "topmodel" else [])
        ax.set_title(title)
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0)
    fig.colorbar(image, ax=axes, shrink=0.8, label="Change from the range tried\n(0 = flow says nothing about it)")
    return fig


if __name__ == "__main__":
    style()
    for name, draw in {"who-is-better": who_is_better, "identifiability": identifiability}.items():
        draw().savefig(HERE / f"{name}.png", bbox_inches="tight")
