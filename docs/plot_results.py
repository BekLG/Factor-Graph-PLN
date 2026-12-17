"""Build the report figures from the archived Section 5 measurements."""
import csv
import gzip
import json
from pathlib import Path
from statistics import mean

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "results" / "scale"
OUT = ROOT / "plots"
INK, TEAL, RUST, BLUE = "#19334A", "#00796F", "#B64821", "#4467AD"
plt.rcParams.update({
    "font.size": 9, "text.color": INK, "axes.labelcolor": INK,
    "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False,
    "axes.spines.right": False, "axes.spines.left": False,
    "axes.edgecolor": "#B6C4CA", "pdf.fonttype": 42,
})


def rows(name):
    with (DATA / name).open() as stream:
        return list(csv.DictReader(stream))


def save(fig, name):
    OUT.mkdir(exist_ok=True)
    fig.savefig(OUT / (name + ".pdf"), bbox_inches="tight", pad_inches=.06,
                metadata={"CreationDate": None, "Author": "Nahom Senay"})
    plt.close(fig)


def comparison(data):
    labels = dict(chain3="Chain 3", chain6="Chain 6", fork6="Fork 6",
                  ring3="Ring 3", ring6="Ring 6", ring3_strong="Strong ring 3",
                  chords4="Chorded 4", dense4="Dense 4")
    assert set(labels) == {c for c, m in data if m == "pln_forward"}
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.65), sharey=True)
    for ax, field, title in zip(axes, ["median", "mae"],
                                ["Median latency (ms)", "Mean absolute error"]):
        ax.grid(axis="x", color="#DFE7EA")
        ax.set_axisbelow(True)
        for method, color, shift, label in [
            ("pln_forward", RUST, -.18, "Vanilla PLN"),
            ("hybrid", TEAL, .18, "Hybrid FG-PLN"),
        ]:
            vals = [float(data[c, method][field]) for c in labels]
            ax.barh([i + shift for i in range(len(vals))], vals, .33,
                    color=color, label=label)
        ax.set_xlabel(title)
        ax.tick_params(length=0, pad=5)
    axes[0].set_yticks(range(len(labels)), labels.values())
    axes[0].invert_yaxis()
    axes[0].legend(frameon=False, ncol=2, loc="lower left",
                   bbox_to_anchor=(.45, 1))
    save(fig, "native")


def scaling(data):
    fig, ax = plt.subplots(figsize=(6.5, 2.25))
    sizes = [3, 6, 12, 24, 48]
    for method, color, marker, label in [
        ("sync", RUST, "s", "Synchronous BP"),
        ("residual", BLUE, "^", "Residual BP"),
        ("hybrid", TEAL, "o", "Exact tree"),
    ]:
        times = [float(data[f"chain{n}", method]["median"]) for n in sizes]
        ax.plot(sizes, times, marker=marker, color=color, label=label)
        ax.text(49, times[-1], f"{times[-1]:.2f}", color=color, va="center")
    ax.set(xlim=(1, 55), ylim=(0, 49), xticks=sizes, xlabel="Chain length (nodes)",
           ylabel="Median latency (ms)")
    ax.grid(axis="y", color="#DFE7EA")
    ax.legend(frameon=False)
    save(fig, "chains")


def interventions():
    effects = {(r["case"], r["enabled"]): r for r in rows("ablation.csv")
               if r["metric"] == "ms"}
    choices = {("chain48", "scheduling"): "Residual queue · chain 48",
               ("chain48", "cache"): "Message reuse · chain 48",
               ("ring3_strong", "damping"): "Damping · strong ring",
               ("dense4", "scheduling"): "Residual queue · dense 4"}
    fig, ax = plt.subplots(figsize=(6.5, 1.55))
    ax.axvline(0, color=INK, lw=.9)
    for i, key in enumerate(choices):
        x, lo, hi = [float(effects[key][k]) for k in ("difference", "lo", "hi")]
        ax.errorbar(x, i, xerr=[[x-lo], [hi-x]], fmt="o", capsize=4,
                    color=TEAL if x < 0 else RUST)
        ax.text(x + 1.6, i, f"{x:+.2f}", va="center")
    ax.set_yticks(range(len(choices)), choices.values())
    ax.set(ylim=(3.5, -.5), xlim=(-21, 14), xlabel="Change in mean latency (ms)")
    ax.tick_params(axis="y", length=0)
    save(fig, "interventions")


def forecasts():
    with gzip.open(DATA / "episodes.jsonl.gz", "rt") as file:
        episodes = [json.loads(line) for line in file]
    fig, axes = plt.subplots(1, 2, figsize=(6.5, 1.95))
    for ax, metric, title in zip(axes, ["brier", "nll"],
                                 ["Brier score", "Negative log likelihood"]):
        for independent, color, marker, name in [
            (False, TEAL, "o", "Persistent reliability"),
            (True, BLUE, "s", "Redrawn reliability"),
        ]:
            delays = [0, 3, 7]
            values = []
            for delay in delays:
                group = [e for e in episodes if e["temporal"] and e["sharing"]
                         and e["independent"] == independent and e["delay"] == delay]
                assert len(group) == len({e["seed"] for e in group}) == 30
                values.append(mean(e[metric] for e in group))
            ax.plot(delays, values, marker=marker, color=color, label=name)
        ax.set(xticks=delays, xlabel="Delay (ticks)", title=title)
        ax.grid(axis="y", color="#DFE7EA")
    axes[0].legend(ncol=2, frameon=False, loc="lower left", bbox_to_anchor=(.15, 1.15))
    save(fig, "forecast")


if __name__ == "__main__":
    fresh = {(r["case"], r["method"]): r for r in rows("summary.csv")
             if r["phase"] == "cold" and r["workload"] == "all"}
    comparison(fresh)
    scaling(fresh)
    interventions()
    forecasts()
