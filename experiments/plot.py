"""Turn the result files into summary tables and charts, one column per rule."""

import csv
from pathlib import Path
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RESULTS = Path(__file__).resolve().parents[1] / "results"
DOMAINS = {"cancel": "Cancel", "modify_flights": "Modify flights",
           "compensation": "Compensation"}


def read(name):
    with (RESULTS / name).open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def chart(name, rows, group, labels, metrics):
    """Bars for each setup: metrics go down the side, rules go across."""
    figure, axes = plt.subplots(len(metrics), len(DOMAINS), figsize=(12, 5),
                                sharey=True, sharex="row", squeeze=False)
    for line, (column, title) in zip(axes, metrics.items()):
        for axis, (domain, heading) in zip(line, DOMAINS.items()):
            values = [mean(float(r[column]) for r in rows
                           if r["domain"] == domain and r[group] == key) for key in labels]
            bars = axis.barh(list(labels.values()), values, color="#2a78d6", height=0.6)
            axis.bar_label(bars, labels=[f"{v:.1f}" for v in values], padding=3)
            axis.set_title(f"{heading}: {title}", fontsize=10)
            axis.spines[["top", "right"]].set_visible(False)
            axis.margins(x=0.2)
            print(name, heading, title, [round(v, 2) for v in values])
    axes[0][0].invert_yaxis()
    figure.tight_layout()
    figure.savefig(RESULTS / name, dpi=160)


def main():
    scores = [r for r in read("scores.csv") if r["judge"].startswith("qwen")]
    chart("mistakes.png", scores, "method",
          {"raw translation": "raw translation", "completion": "completion",
           "loophole finder": "loophole finder"},
          {"loopholes": "loopholes", "wrong_blocks": "wrong blocks"})
    if (RESULTS / "agent.csv").exists():
        labels = ["agent alone", "guard, raw translation", "guard, after loophole finder"]
        chart("agent.png", read("agent.csv"), "setup", dict(zip(labels, labels)),
              {"broke_policy": "policy broken", "wrongly_refused": "wrongly refused"})


if __name__ == "__main__":
    main()
