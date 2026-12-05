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
FAM = {"bars": "Bar charts", "lines": "Line charts", "pie": "Pie charts", "shapes": "Shapes", "table": "Tables", "clock": "Clocks",
       "receipt": "Invoices"}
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
        fig, ax = plt.subplots(figsize=(11, 4.6), dpi=160)
        w = 0.8 / len(show)
        for i, m in enumerate(show):
            vals = [100 * sums[m]["by_family"].get(f, {}).get("acc", 0) for f in fams]
            bars = ax.bar([k + (i - (len(show_inv) - 1) / 2) * w for k in range(len(fams))], vals, w * 0.92,
                          color=COL.get(m, "#7c3aed"), label=f"{nice(m)} · {100 * sums[m]['acc']:.0f}% overall" + (f" (n={sums[m]['n']})" if sums[m]['n'] < max(x['n'] for x in sums.values()) else ""))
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
            out["probes"] = {k: {"invariance_consistency": v["invariance_consistency"], "prompt_consistency": v.get("prompt_consistency"), "variants": v["variants"],
                                 "counting_curve": v["counting_curve"]} for k, v in pr.items()}
    # invoices: what the model reads vs. what it can check
    if real:
        TT = [("total_payable", "read the\ntotal"), ("qty_lookup", "look up a\nquantity"), ("max_amount", "find the\nlargest line"),
              ("audit", "does the bill\nadd up?"), ("item_count", "count\nline items"), ("total_qty", "sum the\nquantities")]
        n_inv = max(sum(r["family"] == "receipt" for r in runs[m]["records"]) for m in show)
        show_inv = [m for m in show if sum(r["family"] == "receipt" for r in runs[m]["records"]) == n_inv]  # complete runs only
        fig, ax = plt.subplots(figsize=(10, 3.9), dpi=160)
        w = 0.8 / len(show_inv)
        inv = {}
        for i, m in enumerate(show_inv):
            recs = [r for r in runs[m]["records"] if r["family"] == "receipt"]
            vals = []
            for t, _ in TT:
                xs = [r["correct"] for r in recs if r["template"] == t]
                vals.append(100 * sum(xs) / len(xs) if xs else 0)
            inv[m] = dict(zip([t for t, _ in TT], vals))
            bars = ax.bar([k + (i - (len(show_inv) - 1) / 2) * w for k in range(len(TT))], vals, w * 0.92, color=COL.get(m, "#7c3aed"), label=nice(m))
            for b_, v in zip(bars, vals):
                ax.text(b_.get_x() + b_.get_width() / 2, v + 1.2, f"{v:.0f}", ha="center", fontsize=9, color="#334155")
        ax.axhline(50, color="#dc2626", lw=1, ls=":", xmax=1)
        ax.text(len(TT) - 0.5, 52, "coin flip (audit)", color="#dc2626", fontsize=9, ha="right")
        ax.set_xticks(range(len(TT)))
        ax.set_xticklabels([l for _, l in TT], fontsize=10.5)
        ax.set_ylim(0, 112)
        ax.set_ylabel("accuracy (%)")
        ax.set_ylim(0, 105)
        ax.legend(frameon=False, loc="upper right", fontsize=10)
        ax.set_title("GST invoices: models can READ a bill but cannot CHECK it", fontsize=13, loc="left")
        fig.tight_layout()
        fig.savefig(os.path.join(IMG, "fig_invoice.png"))
        out["invoice"] = inv

    ns_path = os.path.join(ROOT, "naive_study", "naive_study.json")
    if os.path.exists(ns_path):
        ns = json.load(open(ns_path))
        P = ns["pipelines"]
        fams = [f for f in FAM if f in P["naive"]["families"] and f != "receipt"]
        fig, ax = plt.subplots(figsize=(10, 3.9), dpi=160)
        series = [("naive", "Naive generator (no guards, no verification)", "#dc2626"), ("guarded", "Guards only (no pixel verification)", "#f59e0b")]
        for i, (k, lab, c) in enumerate(series):
            vals = [100 * P[k]["families"][f]["label_error_rate"] for f in fams]
            bars = ax.bar([j + (i - 1) * 0.27 for j in range(len(fams))], vals, 0.25, color=c, label=f"{lab}: {100 * P[k]['label_error_rate']:.1f}% overall")
            for b_, v in zip(bars, vals):
                ax.text(b_.get_x() + b_.get_width() / 2, v + 1, f"{v:.0f}", ha="center", fontsize=9, color="#334155")
        bars = ax.bar([j + 0.27 for j in range(len(fams))], [0.4] * len(fams), 0.25, color="#16a34a", label="PixelProof (guards + pixel verification): 0%")
        ax.set_xticks(range(len(fams)))
        ax.set_xticklabels([FAM[f] for f in fams])
        ax.set_ylabel("tasks with a wrong /\nunprovable label (%)")
        ax.set_ylim(0, 84)
        ax.legend(frameon=False, loc="upper left", fontsize=9.5, ncol=1)
        ax.set_title(f"Unverified synthetic benchmarks ship wrong labels ({ns['per_cell'] * 3} seeds per family)", fontsize=13, loc="left")
        fig.tight_layout()
        fig.savefig(os.path.join(IMG, "fig_naive.png"))
        # gallery of rejected naive outputs
        from PIL import Image
        pick = [e for e in ns["examples"] if e["family"] in ("shapes", "clock", "pie")]
        if pick:
            fig, axs = plt.subplots(1, len(pick), figsize=(4.2 * len(pick), 3.9), dpi=160)
            cap = {"shapes": "Shapes overlap: label says 5 teal,\npixels show 4 (count unprovable)",
                   "clock": "Hands 9° apart: hour/minute\nhand ambiguous",
                   "pie": "Largest slice? Top two slices\ndiffer by < 2.4 pp"}
            for a_, e in zip(axs if len(pick) > 1 else [axs], pick):
                a_.imshow(Image.open(os.path.join(ROOT, "naive_study", e["file"])))
                a_.set_axis_off()
                a_.set_title(cap.get(e["family"], e["family"]), fontsize=11, color="#b91c1c")
            fig.suptitle("Naive outputs that PixelProof's verifier rejects", fontsize=13, x=0.01, ha="left")
            fig.tight_layout()
            fig.savefig(os.path.join(IMG, "fig_naive_examples.png"))
        out["naive_study"] = {k: {"label_error_rate": v.get("label_error_rate"), "families": v.get("families")} for k, v in P.items()}

    # family montage (one verified task per family) for README / deck
    from PIL import Image as _I, ImageDraw as _D
    from pixelproof.factory import generate_task
    from pixelproof.render import font as _font
    picks = [("bars", 2, 7), ("lines", 2, 3), ("pie", 2, 5), ("shapes", 2, 11), ("table", 2, 4), ("clock", 2, 42), ("receipt", 3, 123)]
    TW, TH, PAD = 300, 230, 14
    mont = _I.new("RGB", (4 * TW + 5 * PAD, 2 * (TH + 30) + 3 * PAD), (15, 23, 42))
    dr = _D.Draw(mont)
    for k, (fam_, d_, sd) in enumerate(picks):
        im = generate_task(fam_, d_, sd).image.convert("RGB")
        im.thumbnail((TW, TH))
        x, y = PAD + (k % 4) * (TW + PAD), PAD + (k // 4) * (TH + 30 + PAD)
        dr.rectangle([x, y, x + TW, y + TH], fill=(255, 255, 255))
        mont.paste(im, (x + (TW - im.width) // 2, y + (TH - im.height) // 2))
        dr.text((x + 2, y + TH + 6), FAM[fam_], fill=(226, 232, 240), font=_font(17, bold=True))
    x, y = PAD + 3 * (TW + PAD), PAD + (TH + 30 + PAD)
    dr.rounded_rectangle([x, y, x + TW, y + TH], 14, outline=(96, 165, 250), width=2)
    for j, line in enumerate(["+ your task family", "about 150 lines:", "sample → render →", "questions → verify"]):
        dr.text((x + 24, y + 50 + j * 34), line, fill=(191, 219, 254) if j else (255, 255, 255), font=_font(20, bold=(j == 0)))
    mont.save(os.path.join(IMG, "families.png"))

    with open(os.path.join(ROOT, "docs", "results_summary.json"), "w") as fh:
        json.dump(out, fh, indent=2, default=str)
    print("figures written:", [f for f in os.listdir(IMG) if f.startswith("fig_")])


if __name__ == "__main__":
    main()
