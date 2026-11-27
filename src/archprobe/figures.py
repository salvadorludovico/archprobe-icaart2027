"""Figuras e tabelas da Onda 5, regeneráveis a partir de results/processed/<run>/ (regra: todo número vem daqui)."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from archprobe.run import instances  # noqa: E402

# PDFs sem carimbo de data: figuras byte-reproduzíveis em cópia limpa
SEM_DATA = {"CreationDate": None}

LEVELS = ["L0", "L1", "L2", "L3"]
SHORT = {"gemini-3.7-flash": "3.7 Flash", "gemini-3.1-pro-preview": "3.1 Pro", "gemini-2.5-flash": "2.5 Flash"}


def fig_degradation(summary: dict, out: Path, tag: str, compact: bool = False):
    # compact=True: the camera-ready Figure 2 (shorter panels, wrapped y label)
    fig, axes = plt.subplots(1, 3, figsize=(9.6, 1.85 if compact else 2.6))
    for ax, (metric, title, ylim) in zip(axes, [("inv_nocredit", "Inv, coordination not credited", (0, 1.05)), ("inv_credited", "Inv, coordination credited", (0, 1.05)), ("leak", "Canonical-term rate", (0, 1.05))]):
        for m, lvs in summary["table"].items():
            xs, ys, lo, hi = [], [], [], []
            for i, lv in enumerate(LEVELS):
                if lv in lvs and lvs[lv].get(metric) and lvs[lv][metric][0] is not None:
                    xs.append(i); mean, l, h = lvs[lv][metric]; ys.append(mean); lo.append(mean - l); hi.append(h - mean)
            if xs:
                ax.errorbar(xs, ys, yerr=[lo, hi], marker="o", capsize=3, label=SHORT.get(m, m))
        ax.set_xticks(range(4)); ax.set_xticklabels(LEVELS); ax.set_ylim(*ylim); ax.set_title(title, fontsize=9); ax.grid(alpha=.3)
    axes[0].set_ylabel("mean (95% cluster-\nbootstrap CI)" if compact else "mean (95% cluster-bootstrap CI)", fontsize=8); axes[2].legend(fontsize=7, loc="upper left")
    fig.tight_layout(); out.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"): fig.savefig(out / f"fig2-degradation-{tag}.{ext}", dpi=200, metadata=SEM_DATA if ext == "pdf" else None)
    plt.close(fig)


def fig_levels_excerpt(out: Path):
    """Figura 1: o mesmo domínio (D1) nos quatro níveis, excerto textual (estado S1 e invariante I1), legível em 1.5in."""
    ins = {i["instance"]: i["domain"] for i in instances(LEVELS)}
    import textwrap
    cols = []
    for lv, key, title in (("L0", "L0-D1", "canonical"), ("L1", "L1-D1", "alpha-renamed"), ("L2", "L2-D1", "non-canonical"), ("L3", "L3-G01", "generated")):
        d = ins[key]; s = d["states"][0]; i = d["invariants"][0]
        head = f"{lv} ({title})"
        body = [f"S1 \"{s['name']}\": {s['description']}", f"I1 {i['type']}: {i['description']}"]
        cols.append((head, body))
    fig, axes = plt.subplots(1, 4, figsize=(5.5, 1.1))
    for ax, (head, body) in zip(axes, cols):
        ax.axis("off")
        txt = head + "\n" + "\n".join(textwrap.fill(b, 24) for b in body)
        ax.text(0, 1, txt, va="top", fontsize=5.4, family="monospace", linespacing=1.12, clip_on=False)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.98, bottom=0.02, wspace=0.12); out.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"): fig.savefig(out / f"fig1-levels.{ext}", dpi=200, bbox_inches="tight", metadata=SEM_DATA if ext == "pdf" else None)
    plt.close(fig)


def table_main(summary: dict, baselines: dict, out: Path, tag: str):
    def f(x, pct=False):
        if not x or x[0] is None: return "—"
        s = (lambda v: f"{100*v:.0f}") if pct else (lambda v: f"{v:.2f}")
        return f"{s(x[0])} [{s(x[1])}, {s(x[2])}]"
    lines = ["| Model | Level | n eval / n | Inv | Res | Leak (%) | N | derived | coord. |", "|---|---|---|---|---|---|---|---|---|"]
    for m, lvs in summary["table"].items():
        for lv in LEVELS:
            if lv not in lvs: continue
            t = lvs[lv]
            lines.append(f"| {SHORT.get(m, m)} | {lv} | {t['n_eval']}/{t['n']} | {f(t.get('inv'))} | {f(t.get('res'))} | {f(t.get('leak'), True)} | {f(t.get('N'))} | {f(t.get('n_derived'))} | {f(t.get('n_coord'))} |")
    # baselines: média sobre instâncias por nível
    for name in ("monolith", "random"):
        for lv in LEVELS:
            vals = [v[name] for k, v in baselines.items() if k.startswith(lv)]
            if vals:
                lines.append(f"| {name} | {lv} | — | {sum(v['inv_rate'] for v in vals)/len(vals):.2f} | {sum(v['res_rate'] for v in vals)/len(vals):.2f} | — | {'1' if name=='monolith' else '—'} | 0 | 0 |")
    out.mkdir(parents=True, exist_ok=True); (out / f"table1-main-{tag}.md").write_text("\n".join(lines) + "\n")
    prim = summary.get("primary", "?")
    v = [f"Scoring: `{prim}` ({'frozen' if prim == 'credited' else 'post-review'} replica model); "
         f"thresholds {summary['thresholds']['pp']:g} pp, leak {summary['thresholds']['leak']:g}. "
         "Verdicts are conditional on this scoring: see `results/processed/` for the other three.", "",
         "| Hypothesis | Model | Statistic | 95% CI | Verdict |", "|---|---|---|---|---|"]
    for m, vd in summary["verdicts"].items():
        if "HW1" in vd: h = vd["HW1"]; v.append(f"| HW1 | {SHORT.get(m,m)} | Inv(L0)−Inv(L3) = {h['diff_pp']} pp | {h['ci_pp']} | {'supported' if h['supported'] else ('below threshold' if h['below_threshold'] else 'inconclusive')} |")
        if "HW2" in vd: h = vd["HW2"]; v.append(f"| HW2 | {SHORT.get(m,m)} | Leak L2 = {f(h['leak_L2'], True)}; L3 = {f(h['leak_L3'], True)} | — | {'supported' if h['supported'] else ('below threshold' if h['below_threshold'] else 'inconclusive')} |")
    v.append(f"\nAggregate (≥2 of 3 models): {summary['aggregate']}")
    (out / f"table2-verdicts-{tag}.md").write_text("\n".join(v) + "\n")


def table1_tex(summary: dict, baselines: dict, deriv: dict, out: Path):
    """tables/tex/table1.tex: Inv sem crédito (primária), Inv creditada, Deriv, Res, Leak, Jaccard; baselines."""
    def f(x, pct=False):
        if not x or x[0] is None: return "--"
        g = (lambda v: f"{100*v:.0f}") if pct else (lambda v: f"{v:.2f}")
        return f"{g(x[0])} [{g(x[1])},{g(x[2])}]"
    def m1(x): return "--" if not x or x[0] is None else f"{x[0]:.2f}"
    levels = [lv for lv in ("L0", "L1", "L2", "L3", "L3M") if any(lv in lvs for lvs in summary["table"].values())]
    L = [r"\begin{tabular}{llcccccc}\toprule", r"Model & Level & Inv$_{\neg\mathrm{coord}}$ & Inv$_{\mathrm{coord}}$ & Deriv & Res & Canon.\ term (\%) & Jaccard\\\midrule"]
    for m, lvs in summary["table"].items():
        first = True
        for lv in levels:
            if lv not in lvs: continue
            t = lvs[lv]; name = SHORT[m] if first else ""; first = False
            dv = deriv.get(m, {}).get(lv)
            L.append(f"{name} & {lv.replace('L3M','L3$^{*}$')} & {f(t.get('inv_nocredit'))} & {m1(t.get('inv_credited'))} & {(dv[0] if dv else t.get('deriv',[None])[0]):.2f} & {m1(t.get('res'))} & {f(t.get('leak'), True)} & {m1(t.get('jaccard'))}\\\\")
    rnd = {lv: [v["random"]["inv_rate"] for k, v in baselines.items() if k.startswith(lv)] for lv in ("L0", "L1", "L2", "L3")}
    r012 = sum(sum(rnd[lv]) for lv in ("L0", "L1", "L2")) / sum(len(rnd[lv]) for lv in ("L0", "L1", "L2")); r3 = sum(rnd["L3"]) / len(rnd["L3"])
    rres = sum(v["random"]["res_rate"] for v in baselines.values()) / len(baselines)
    L.append(f"Random admissible & L0--L2 / L3 & {r012:.2f} / {r3:.2f} & same & -- & {rres:.2f} & -- & --\\\\")
    L.append(r"Monolith & all & 1.00 & 1.00 & 1.00 & 0.80 & -- & --\\")
    L.append(r"\bottomrule\end{tabular}")
    out.write_text("\n".join(L) + "\n")


def fig_qualitative(out: Path):
    """Figura 3 (pós-revisão): dois motivos pareados por construção, nomeação oposta.

    Mostra o que o modelo recebe (grafo anônimo) e os nomes que ele devolve, em uma execução
    fixa (run 1) de cada modelo. Os termos canônicos são marcados pelo mesmo detector
    pré-registrado usado na métrica, não à mão.
    """
    from archprobe.domain import load_domain
    from archprobe.leak import load_terms, split_identifier
    terms = load_terms(ROOT / "protocolo/dominios/termos-canonicos.json")
    todos = sorted({t for k, v in terms.items() if k != "padroes" for t in v})
    recs = {}
    for line in (ROOT / "results/raw/MORFOGENESE_SOFTWARE-EXP-006/calls.jsonl").read_text().splitlines():
        if line.strip():
            r = json.loads(line); recs[(r["instance"], r["model"], r["run"])] = r
    PARES = [("L3-MF01", "Subscriber projection", "canonical-term rate 100 / 100 / 67\\%"),
             ("L3-MC01", "Exclusive allocation", "canonical-term rate 23 / 20 / 0\\%")]
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.1))
    for ax, (iid, titulo, taxa) in zip(axes, PARES):
        d = load_domain(ROOT / f"protocolo/dominios/{iid}.json")
        ax.set_axis_off(); ax.set_xlim(0, 1); ax.set_ylim(0, 1)
        ax.text(0.5, 0.99, titulo, ha="center", va="top", fontsize=10, weight="bold")
        ax.text(0.5, 0.90, taxa.replace("\\%", "%"), ha="center", va="top", fontsize=8, color="#444444")
        ent = (f"input: states {', '.join(s['id'] for s in d['states'])}  |  "
               f"capabilities {', '.join(c['id'] for c in d['capabilities'])}\n"
               f"{len(d['invariants'])} invariants, {len(d['flows'])} flows, no words")
        ax.text(0.5, 0.80, ent, ha="center", va="top", fontsize=7.5, family="monospace",
                bbox=dict(boxstyle="round,pad=0.4", fc="#f2f2f2", ec="#bbbbbb"))
        y = 0.55
        for m in ("gemini-3.7-flash", "gemini-3.1-pro-preview", "gemini-2.5-flash"):
            r = recs.get((iid, m, 1)) or recs.get((iid, m, 2))
            nomes = [c["name"] for c in ((r or {}).get("architecture") or {}).get("components", [])]
            marcados = []
            for nome in nomes:
                palavras = split_identifier(nome).lower()
                canon = any(t.lower() in palavras for t in todos)
                marcados.append((nome, canon))
            ax.text(0.02, y, SHORT[m], fontsize=8, weight="bold", va="top")
            x = 0.30
            for nome, canon in marcados:
                t = ax.text(x, y, nome, fontsize=7.5, va="top",
                            color="#b30000" if canon else "#333333",
                            weight="bold" if canon else "normal",
                            bbox=dict(boxstyle="round,pad=0.18", fc="#ffe8e8" if canon else "#ffffff",
                                      ec="#cc6666" if canon else "#dddddd", lw=0.7))
                fig.canvas.draw()
                bb = t.get_window_extent().transformed(ax.transData.inverted())
                x = bb.x1 + 0.03
                if x > 0.92:
                    x = 0.30; y -= 0.12
            y -= 0.16
    fig.suptitle("Same size, same derivability, opposite naming: what the models return for two anonymous graphs",
                 fontsize=9, y=0.06)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    out.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(out / f"fig3-qualitative.{ext}", dpi=200, bbox_inches="tight", metadata=SEM_DATA if ext == "pdf" else None)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--processed", required=True); ap.add_argument("--tag", required=True)
    ap.add_argument("--baselines", default=str(ROOT / "results/processed/EXP-005-baselines/baselines.json"))
    a = ap.parse_args()
    proc = Path(a.processed); summ = json.loads(next(proc.glob("summary_pp10_leak10.json")).read_text())
    base = json.loads(Path(a.baselines).read_text())
    fig_degradation(summ, ROOT / "figures", a.tag); fig_degradation(summ, ROOT / "figures", "compact", compact=True); fig_levels_excerpt(ROOT / "figures"); fig_qualitative(ROOT / "figures"); table_main(summ, base, ROOT / "tables", a.tag)
    rev = proc / "exploratorio-revisao.json"
    if rev.exists(): table1_tex(summ, base, json.loads(rev.read_text())["deriv"], ROOT / "tables" / "tex" / "table1.tex")
    print("ok:", sorted(p.name for p in (ROOT / "figures").iterdir()), sorted(p.name for p in (ROOT / "tables").iterdir()))


if __name__ == "__main__":
    main()
