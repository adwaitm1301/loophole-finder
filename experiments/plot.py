"""Turn results/scores.csv into a summary table and a chart."""

import csv
from pathlib import Path
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RESULTS = Path(__file__).resolve().parents[1] / "results"
ORDER = ["raw translation", "completion", "loophole finder", "finder + completion"]


def main():
    with (RESULTS / "scores.csv").open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    groups = {}
    for row in sorted(rows, key=lambda r: ORDER.index(r["method"])):
        label = row["method"]
        if "finder" in label:  # only the finder depends on the judge
            label += f" ({row['judge'].split(':')[0]} judge)"
        key = (row["translator"], row["domain"], row["style"], row["seed"])
        groups.setdefault(label, {})[key] = row

    figure, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    for axis, column, title in zip(axes, ["loopholes", "wrong_blocks"],
                                   ["Loopholes", "Wrong blocks"]):
        values = [mean(int(r[column]) for r in g.values()) for g in groups.values()]
        axis.bar_label(axis.barh(list(groups), values, color="#2a78d6"), fmt="%.1f", padding=3)
        axis.set_title(title + " per translation (lower is better)", fontsize=10)
        axis.spines[["top", "right"]].set_visible(False)
        axis.margins(x=0.15)
        print(title, {label: round(v, 2) for label, v in zip(groups, values)})
    axes[0].invert_yaxis()
    figure.tight_layout()
    figure.savefig(RESULTS / "mistakes.png", dpi=160)


if __name__ == "__main__":
    main()
