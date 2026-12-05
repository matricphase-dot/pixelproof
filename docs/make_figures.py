"""Builds data-driven figures for README / deck from bench + probes results (python docs/make_figures.py)."""
import json
import os
import sys

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl")
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from pixelproof.diagnose import diagnose  # noqa: E402
from pixelproof.evaluate import load_runs, summarize  # noqa: E402

IMG = os.path.join(ROOT, "docs", "img")
FAM = {"bars": "Bar charts", "lines": "Line charts", "pie": "Pie charts", "shapes": "Shapes", "table": "Tables", "clock": "Clocks"}
COL = {"local:smolvlm-500m": "#2563eb", "local:smolvlm-256m": "#16a34a", "random": "#94a3b8"}
plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False, "font.family": "DejaVu Sans"})


def nice(m):
    return {"local:smolvlm-256m": "SmolVLM-256M (real)", "local:smolvlm-500m": "SmolVLM-500M (real)", "random": "Random chance"}.get(m, m)


def main():
    bench = os.path.join(ROOT, "bench")
    runs = load_runs(bench)
    real = sorted([m for m in runs if runs[m]["meta"].get("kind") == "api"], reverse=True)
    show = real + (["random"] if "random" in runs else [])
    out = {}
    if real:
        sums = {m: summarize(runs[m]["records"]) for m in show}
        fams = list(FAM)
        fig, ax = plt.subplots(figsize=(10, 4.6), dpi=160)
        w = 0.8 / len(show)
        for i, m in enumerate(show):
            vals = [100 * sums[m]["by_family"].get(f, {}).get("acc", 0) for f in fams]
            bars = ax.bar([k + (i - (len(show) - 1) / 2) * w for k in range(len(fams))], vals, w * 0.92,
                          color=COL.get(m, "#7c3aed"), label=f"{nice(m)} · {100 * sums[m]['acc']:.0f}% overall" + (f" (n={sums[m]['n']})" if sums[m]['n'] < 906 else ""))
            for b_, v in zip(bars, vals):
                ax.text(b_.get_x() + b_.get_width() / 2, v + 1.2, f"{v:.0f}", ha="center", fontsize=9, color="#334155")
        ax.set_xticks(range(len(fams)))
        ax.set_xticklabels([FAM[f] for f in fams])
        ax.set_ylabel("accuracy (%)")
        ax.set_ylim(0, 105)
        ax.legend(frameon=False, loc="upper right", fontsize=10)
        ax.set_title("Real vision-language models on PixelProof (verified ground truth)", fontsize=13, loc="left")
        fig.tight_layout()
        fig.savefig(os.path.join(IMG, "fig_leaderboard.png"))
        out["leaderboard"] = {m: {"acc": sums[m]["acc"], "n": sums[m]["n"], "ci": sums[m]["ci"],
                                  "by_family": {f: v["acc"] for f, v in sums[m]["by_family"].items()},
                                  "by_skill": {f: v["acc"] for f, v in sums[m]["by_skill"].items()},
                                  "by_difficulty": {f: v["acc"] for f, v in sums[m]["by_difficulty"].items()}} for m in show}
        out["diagnosis"] = {m: v for m, v in diagnose(bench).items() if m in show}

    pdir = os.path.join(ROOT, "probes")
    if os.path.exists(os.path.join(pdir, "runs")):
        from pixelproof.probes import analyze_probes
        pr = analyze_probes(pdir)
        pm = [m for m in pr if pr[m].get("kind") == "api"]
        if pm:
            m = pm[0]
            vs = pr[m]["variants"]
            order = [v for v in ["theme", "noise", "layout", "labels_off", "labels_on", "numerals_off"] if v in vs]
            fig, ax = plt.subplots(figsize=(10, 4.2), dpi=160)
            lab = {"theme": "colour theme\nswapped", "noise": "noise + blur\n+ JPEG", "layout": "layout\nchanged",
                   "labels_off": "value labels\nremoved", "labels_on": "value labels\nadded", "numerals_off": "clock numerals\nremoved"}
            vals = [100 * vs[v]["flip_rate"] for v in order]
            bars = ax.bar(range(len(order)), vals, 0.6, color=["#dc2626" if vs[v]["kind"] == "invariance" else "#d97706" for v in order])
            for b_, v, o in zip(bars, vals, order):
                ax.text(b_.get_x() + b_.get_width() / 2, v + 0.8, f"{v:.0f}%\n({100 * vs[o]['base_acc']:.0f}→{100 * vs[o]['var_acc']:.0f}% acc)",
                        ha="center", fontsize=9, color="#334155")
            ax.set_xticks(range(len(order)))
            ax.set_xticklabels([lab[v] for v in order], fontsize=10)
            ax.set_ylabel("answers flipped (%)")
            ax.set_ylim(0, max(vals + [10]) * 1.35)
            ax.set_title(f"{nice(m)}: same scene, one change, answer must stay identical (red)", fontsize=12.5, loc="left")
            fig.tight_layout()
            fig.savefig(os.path.join(IMG, "fig_probes.png"))
            cc = pr[m]["counting_curve"]
            if cc:
                fig, ax = plt.subplots(figsize=(10, 3.8), dpi=160)
                xs = sorted(cc, key=int)
                xi = [int(x) for x in xs]
                ax.plot(xi, xi, "--", color="#94a3b8", lw=2, label="perfect counting")
                ax.plot(xi, [cc[x]["mean_pred"] for x in xs], "-o", color="#16a34a", lw=2.5, label=f"{nice(m)}: mean answer")
                ax.set_xlabel("true number of objects (everything else fixed)")
                ax.set_ylabel("model's answer")
                ax.set_xticks(xi)
                ax.legend(frameon=False, loc="upper left")
                ax.set_title("Counting capability curve: small counts over-estimated, large counts under-counted by ~40%", fontsize=12.5, loc="left")
                fig.tight_layout()
                fig.savefig(os.path.join(IMG, "fig_counting.png"))
            out["probes"] = {k: {"invariance_consistency": v["invariance_consistency"], "variants": v["variants"],
                                 "counting_curve": v["counting_curve"]} for k, v in pr.items()}
    with open(os.path.join(ROOT, "docs", "results_summary.json"), "w") as fh:
        json.dump(out, fh, indent=2, default=str)
    print("figures written:", [f for f in os.listdir(IMG) if f.startswith("fig_")])


if __name__ == "__main__":
    main()
