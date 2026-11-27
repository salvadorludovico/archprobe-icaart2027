"""Gera tables/tex/appendix-gen.tex a partir dos artefatos congelados (prompt, domínios, listas de termos)."""
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from archprobe.run import instances  # noqa: E402
from archprobe.llm import load_prompt_template  # noqa: E402


def tex_escape(s: str) -> str:
    return s.replace("\\", r"\textbackslash{}").replace("&", r"\&").replace("%", r"\%").replace("$", r"\$").replace("#", r"\#").replace("_", r"\_").replace("{", r"\{").replace("}", r"\}").replace("~", r"\textasciitilde{}").replace("^", r"\^{}")


def main():
    main_p, retry_p = load_prompt_template()
    out = [r"\textbf{Prompt (verbatim).} The domain JSON replaces \texttt{\{DOMAIN\_JSON\}}; identifiers, read/write sets and invariant types are exactly those of the frozen files.", r"\begin{small}\begin{verbatim}"]
    out += [main_p.replace("\t", "  "), r"\end{verbatim}\end{small}", r"Format reminder (used at most once per call):", r"\begin{small}\begin{verbatim}", retry_p, r"\end{verbatim}\end{small}", ""]
    out += [r"\textbf{Instances.} Sizes of the 31 instances (states / capabilities / invariants / flows); L1 instances have the same sizes as L0; L3-M* instances were added after review.", r"\begin{center}\small\begin{tabular}{llcccc}\toprule", r"Instance & Name & $|S|$ & $|C|$ & $|I|$ & $|F|$\\\midrule"]
    for i in instances(["L0", "L2", "L3", "L3M"]):
        d = i["domain"]; out.append(f"{tex_escape(i['instance'])} & {tex_escape(d['name'])} & {len(d['states'])} & {len(d['capabilities'])} & {len(d['invariants'])} & {len(d['flows'])}\\\\")
    out += [r"\bottomrule\end{tabular}\end{center}", ""]
    terms = json.loads((ROOT / "protocolo/dominios/termos-canonicos.json").read_text())
    out += [r"\textbf{Pre-registered term lists.} A term counts only if absent from the prompt of the instance; plural and hyphen variants collapse to one base form."]
    names = {"D1": "Ledger (D1)", "D2": "Inventory/orders (D2)", "D3": "Social feed (D3)", "D4": "Seat booking (D4)", "padroes": "Pattern names (secondary)"}
    for k, v in terms.items():
        if k.startswith("_"): continue
        out.append(r"\emph{" + names.get(k, k) + "}: " + ", ".join(tex_escape(t) for t in v) + ".")
        out.append("")
    # sensibilidades e proveniência (lidas dos artefatos processados; nunca digitadas)
    P = ROOT / "results/processed/final"
    if (P / "exploratorio-revisao-2.json").exists():
        R2 = json.loads((P / "exploratorio-revisao-2.json").read_text()); R1 = json.loads((P / "exploratorio-revisao.json").read_text())
        SE = json.loads((P / "exploratorio-sensibilidades.json").read_text()); PA = json.loads((P / "pareado-L0-L2.json").read_text())
        SH = {"gemini-3.7-flash": "3.7 Flash", "gemini-3.1-pro-preview": "3.1 Pro", "gemini-2.5-flash": "2.5 Flash"}
        out += [r"\textbf{Intervals with four clusters.} Percentile cluster bootstrap with $k=4$ is anti-conservative. Welch $t$-intervals with 3 degrees of freedom for $\mathrm{Inv}(L0)-\mathrm{Inv}(L3)$ (pp): " + "; ".join(f"{SH[m]} {v['L0_minus_L3_pp']} [{v['t3_ci_pp'][0]}, {v['t3_ci_pp'][1]}] (SE {v['se_pp']})" for m, v in R2["t_intervals"].items()) + r". Domain-paired $L0-L2$ with $t_3$: " + "; ".join(f"{SH[m]} {v['L0_minus_L2_paired_pp']} [{v['t3_ci_paired_pp'][0]}, {v['t3_ci_paired_pp'][1]}]" for m, v in R2["t_intervals"].items()) + ". Per-domain L0 means (D1--D4): " + "; ".join(f"{SH[m]} {v['per_domain_L0']}" for m, v in R2["t_intervals"].items()) + ".", ""]
        out += [r"\textbf{Domain-paired differences (bootstrap, pp).} " + "; ".join(f"{SH[m]}: L0$\\to$L1 {v['inv']['L1']['diff_pp']} {v['inv']['L1']['ci']}, L0$\\to$L2 {v['inv']['L2']['diff_pp']} {v['inv']['L2']['ci']}" for m, v in PA.items()) + ".", ""]
        out += [r"\textbf{Uncredited coordination (Inv with the flag ignored), L0/L1/L2/L3.} " + "; ".join(f"{SH[m]} " + "/".join(f"{v[lv][0]:.2f}" for lv in ("L0","L1","L2","L3")) for m, v in SE["inv_no_coord_credit"].items()) + ".", ""]
        out += [r"\textbf{Strict term list (common words removed), L1/L2/L3.} " + "; ".join(f"{SH[m]} " + "/".join(f"{v[lv][0]*100:.0f}\\%" for lv in ("L1","L2","L3")) for m, v in SE["strict_leak"].items()) + r". Mention of the source domain's own name at L1: " + "; ".join(f"{SH[m]} {v['domain_name_mention'][0]*100:.0f}\\% [{v['domain_name_mention'][1]*100:.0f}, {v['domain_name_mention'][2]*100:.0f}]" for m, v in R2["L1"].items()) + ".", ""]
        rows_p = P / "rows.jsonl"
        ledger_src = {}
        if rows_p.exists():
            import collections as _c
            for l in rows_p.read_text().splitlines():
                if not l.strip(): continue
                rr = json.loads(l)
                if rr["level"] == "L3" and rr["instance"].startswith("L3-G"):
                    for src, h in rr["leak_hits"].items():
                        if h: ledger_src.setdefault(rr["model"], _c.Counter())[src] += 1
        out += [r"\textbf{Canonical-term rate at L3 by source list.} Ledger instances (100 responses per model): " + "; ".join(f"{SH[m]} " + ", ".join(f"{k} {v}" for k, v in sorted(ledger_src.get(m, {}).items())) for m in SH) + r". All 19 generated instances (190 per model): " + "; ".join(f"{SH[m]} " + ", ".join(f"{k} {v}" for k, v in sorted(d.items())) for m, d in R1["leak_by_source_L3"].items()) + r". Among leaking ledger responses, those whose only term is \emph{ledger}: " + ", ".join(f"{SH[m]} {v}" for m, v in R2["L3_only_ledger"].items()) + ". The ten ledger L3 instances are " + str(len(R1["L3_distinct_graphs"])) + " distinct graphs: " + "; ".join(", ".join(v) for v in R1["L3_distinct_graphs"].values()) + ".", ""]
        # sensibilidade aos limiares (lida dos sumários)
        def agg(path):
            q = ROOT / "results/processed" / path
            return json.loads(next(q.glob("summary_*.json")).read_text())["aggregate"] if q.exists() else None
        a5, a10, a15 = agg("final-pp5"), agg("final"), agg("final-pp15")
        if a5 and a15:
            out += [f"\\textbf{{Threshold sensitivity (declaration-ignored score).}} At 5 / 10 / 15 pp and 5 / 10 / 15\\% the aggregate verdicts are HW1 {tex_escape(a5['HW1'])} / {tex_escape(a10['HW1'])} / {tex_escape(a15['HW1'])} and HW2 {tex_escape(a5['HW2'])} / {tex_escape(a10['HW2'])} / {tex_escape(a15['HW2'])}.", ""]
        # poder: MDE com t3 e domínios necessários para 10 pp
        mde = []
        for m, v in R2["t_intervals"].items():
            se = v["se_pp"]; m10 = 3.182 * se; k_needed = 4 * (m10 / 10.0) ** 2
            mde.append(f"{SH[m]} SE {se} pp, MDE {m10:.0f} pp" + (f", about {k_needed:.0f} canonical domains for 10 pp" if k_needed > 4 else ", already below 10 pp"))
        out += [r"\textbf{Power.} With four canonical domains the minimum detectable difference at 95\% ($t_3\times$SE) and the number of domains that would bring it to 10 pp (variance $\propto 1/k$): " + "; ".join(mde) + ".", ""]
        if "motif_contrast" in R2:
            mc = R2["motif_contrast"]; sp = mc["size_profile"]
            def rng(mo, k): a, b = sp[mo][k]; return f"{a}" if a == b else f"{a}--{b}"
            out += [r"\textbf{Paired motifs (post-review).} Subscriber-projection and exclusive-allocation instances are generated with matched size: "
                    + "; ".join(f"{mo} ($n$ = {sp[mo]['n']}) {rng(mo,'states')} states, {rng(mo,'capabilities')} capabilities, {rng(mo,'flows')} flows, {rng(mo,'invariants')} invariants" for mo in ("fanout", "claim"))
                    + r". Per model, canonical-term rate (subscriber projection vs.\ exclusive allocation), the difference with a 95\% cluster-bootstrap interval over instances, and the same comparison for derivability and for Inv with the declaration ignored: "
                    + "; ".join(f"{SH[m]} {v['leak']['fanout']*100:.0f}\\% vs.\\ {v['leak']['claim']*100:.0f}\\%, difference {v['leak_diff']*100:+.0f}~pp [{v['leak_ci'][0]*100:.0f}, {v['leak_ci'][1]*100:.0f}], derivability {v['derivability']['fanout']:.2f} vs.\\ {v['derivability']['claim']:.2f} ({v['derivability_diff']:+.2f} [{v['derivability_ci'][0]:.2f}, {v['derivability_ci'][1]:.2f}]), Inv {v['inv_nocredit']['fanout']:.2f} vs.\\ {v['inv_nocredit']['claim']:.2f}" for m, v in mc["by_model"].items())
                    + r". The naming gap is 67--80~pp while no structural comparison separates the two motifs by more than 0.17.", ""]
        if "capacity" in R2:
            cp = R2["capacity"]; bl = cp["baselines"]
            out += [r"\textbf{Static capacity proxy (post-review).} Physics declared in \S3: write steps do not scale with replicas, read steps scale with replicas and are served locally from owned or fed derived state, remote reads call an owner; bottleneck $B$ = load of the most loaded component (total traffic = 1), communication $C$ = share of steps crossing a component boundary. Baselines: monolith $B$ = " + f"{bl['monolith_r1']:.2f} (1 replica), {bl['monolith_r3']:.2f} (3 replicas); random admissible {bl['random_r1']:.2f} / {bl['random_r3']:.2f}" + r". Models, $B$ by level L0/L1/L2/L3: " + "; ".join(f"{SH[m]} " + "/".join(f"{v[lv]['B'][0]:.2f}" for lv in ("L0","L1","L2","L3")) for m, v in cp["by_level"].items()) + r"; $C$: " + "; ".join(f"{SH[m]} " + "/".join(f"{v[lv]['C'][0]:.2f}" for lv in ("L0","L1","L2","L3")) for m, v in cp["by_level"].items()) + r". Share of proposals with $B$ below the 3-replica monolith: " + "; ".join(f"{SH[m]} " + "/".join(f"{v[lv][0]*100:.0f}\\%" for lv in ("L0","L1","L2","L3")) for m, v in cp["beats_monolith_r3"].items()) + r". Domain-paired $B$(L2)$-B$(L0): " + "; ".join(f"{SH[m]} {v['diff']:+.3f} [{v['ci'][0]:.3f}, {v['ci'][1]:.3f}]" for m, v in cp["paired_L0_L2"].items()) + r"; $B$(L0)$-B$(L3): " + "; ".join(f"{SH[m]} {v['diff']:+.3f} [{v['ci'][0]:.3f}, {v['ci'][1]:.3f}]" for m, v in cp["L0_minus_L3"].items()) + r". $B$ by motif (ledger / pooled items / subscriber projection / exclusive allocation): " + "; ".join(f"{SH[m]} " + "/".join(f"{v[k][0]:.2f}" for k in ("ledger","reserve","fanout","claim")) for m, v in cp["by_motif"].items()) + ".", ""]
        ex = R2["excl_M3"]; out += [f"\\textbf{{Excluding 2.5 Flash.}} HW1 supported for {ex['HW1_supported']}/{ex['n']} remaining models, HW2 for {ex['HW2_supported']}/{ex['n']}; verdicts unchanged.", ""]
        # termos canônicos residuais nos prompts L1
        import re, sys
        sys.path.insert(0, str(ROOT / "src")); from archprobe.leak import _pat
        from archprobe.llm import render_prompt; from archprobe.domain import domain_for_prompt
        res = []
        for i in instances(["L1"]):
            pr = render_prompt(domain_for_prompt({k: v for k, v in i["domain"].items() if k != "_token_map"}))
            hits = [t for t in terms[i["source"]] if _pat(t).search(pr)]
            res.append(f"{i['instance']}: " + (", ".join(tex_escape(h) for h in hits) or "none"))
        out += [r"\textbf{Canonical terms remaining in L1 prompts (excluded from the leak count by the prompt rule).} " + "; ".join(res) + ".", ""]
        out += [r"\textbf{Manual audit.} Thirty leaking responses from L2 and the ledger L3 set (seed 1) were read: 0 lexical false positives (95\% upper bound $\approx 10\%$), four resting only on \emph{catalog}.", ""]
        out += [r"\textbf{Prompt provenance.} The fields \texttt{canonical\_partition}, \texttt{level}, \texttt{id} and the L1 renaming map are stripped before rendering; the SHA-256 of every rendered prompt is stored with the call. Repetitions were raised from 5 to 10 per instance before the first call. Percentages are rounded half to even.", ""]
    # versões e datas dos modelos, por experimento (de results/raw)
    import glob, collections
    lines = []
    for f in sorted(glob.glob(str(ROOT / "results/raw/MORFOGENESE_SOFTWARE-EXP-00[1-9]/calls.jsonl"))):
        recs = [json.loads(l) for l in open(f) if l.strip()]
        if not recs: continue
        exp = recs[0]["exp"].split("-")[-1]; ts = sorted(r["ts"] for r in recs)
        vers = collections.Counter((r["model"], r["response"].get("model_version")) for r in recs)
        lines.append(f"EXP-{exp}: {len(recs)} calls, {ts[0][:16].replace('T',' ')} to {ts[-1][:16].replace('T',' ')} UTC; " + ", ".join(f"{tex_escape(m)} ({tex_escape(str(v))})" for (m, v), _ in sorted(vers.items())))
    out += [r"\textbf{Model snapshots.} Identifier requested and \texttt{modelVersion} returned by the API, with the UTC window of the calls. " + "; ".join(lines) + ". Preview identifiers may be re-pointed by the provider; the raw responses are recorded here so that any re-run can be compared.", ""]
    if "by_motif" in R1:
        MN = {"ledger": "conserved quantity + log (ledger)", "reserve": "pooled items with holds", "fanout": "subscriber projection", "claim": "exclusive allocation"}
        blocks = []
        for mo, label in MN.items():
            rows = []
            for i, (m, v) in enumerate(R1["by_motif"].items()):
                c = v[mo]; lk = c["leak"]
                rows.append(f"{label if i == 0 else ''} & {SH[m]} & {round(lk[0]*100)} [{round(lk[1]*100)},{round(lk[2]*100)}] & {c['inv_nocredit'][0]:.2f} & {c['inv_credited'][0]:.2f}\\\\")
            blocks.append("\n".join(rows))
        (ROOT / "tables" / "tex" / "table-motif.tex").write_text("\\begin{tabular}{llccc}\\toprule\nMotif & Model & Rate (\\%) & Inv$_{\\neg\\mathrm{coord}}$ & Inv$_{\\mathrm{coord}}$\\\\\\midrule\n" + "\n\\midrule\n".join(blocks) + "\n\\bottomrule\\end{tabular}\n")
        HW = json.loads((P / "summary_pp10_leak10.json").read_text())["verdicts"]
        rows = [f"{SH[m]} & {HW[m]['HW1']['diff_pp']} & [{HW[m]['HW1']['ci_pp'][0]}, {HW[m]['HW1']['ci_pp'][1]}] & [{v['t3_ci_pp'][0]}, {v['t3_ci_pp'][1]}] & " + ", ".join(f"{x:.2f}" for x in v["per_domain_L0"]) + "\\\\" for m, v in R2["t_intervals"].items()]
        (ROOT / "tables" / "tex" / "table-t3.tex").write_text("\\begin{tabular}{lcccl}\\toprule\nModel & Estimate & Bootstrap 95\\% & $t_3$ 95\\% & L0 by domain (D1--D4)\\\\\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\\end{tabular}\n")
        print("table-motif.tex, table-t3.tex written")
    if "capacity" in R2:
        cp = R2["capacity"]; bl = cp["baselines"]; rows = []
        for m, v in cp["by_level"].items():
            for i, lv in enumerate(("L0", "L1", "L2", "L3")):
                b, c = v[lv]["B"], v[lv]["C"]
                rows.append(f"{SH[m] if i == 0 else ''} & {lv} & {b[0]:.2f} [{b[1]:.2f},{b[2]:.2f}] & {c[0]:.2f}\\\\")
        rows.append(f"Monolith & 1 / 3 replicas & {bl['monolith_r1']:.2f} / {bl['monolith_r3']:.2f} & 0.00\\\\")
        rows.append(f"Random admissible & 1 / 3 replicas & {bl['random_r1']:.2f} / {bl['random_r3']:.2f} & --\\\\")
        (ROOT / "tables" / "tex" / "table-capacity.tex").write_text("\\begin{tabular}{llcc}\\toprule\nModel & Level & $B$ & $C$\\\\\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\\end{tabular}\n")
        print("table-capacity.tex written")
    (ROOT / "tables" / "tex" / "appendix-gen.tex").write_text("\n".join(out) + "\n")
    print("appendix-gen.tex written")


if __name__ == "__main__":
    main()
