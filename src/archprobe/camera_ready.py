"""Análises do camera-ready ICAART 2027 (DEC-040), sobre as 930 respostas já coletadas, sem chamada nova.

A1 (confirmatório): HW1 e HW2 com o L3 pré-registrado (10 ledgers, L3-G*) separado do post hoc (L3-M*).
A2: os mesmos intervalos com cluster no grafo subjacente (instâncias com o mesmo esqueleto juntas).
A3 (post hoc, exploratório): dentro de (modelo, instância L3), respostas com e sem termo canônico
diferem na estrutura (agrupamento de capacidades, posse de estados, contagens)?

Escreve results/processed/camera-ready/*.json e, com --tex-dir, as tabelas LaTeX da v2.
"""
from __future__ import annotations
import argparse, hashlib, json, math, random, statistics as st, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from archprobe.exploratory import load, rec_of, skel, M, T3  # noqa: E402
from archprobe.leak_coupling import EXPS  # noqa: E402

SH = {"gemini-3.7-flash": "3.7 Flash", "gemini-3.1-pro-preview": "3.1 Pro", "gemini-2.5-flash": "2.5 Flash"}
SEED = 20261119
N_BOOT = 10000


def is_pre(i): return i.startswith("L3-G")


def mean(xs): return sum(xs) / len(xs)


def boot(groups: dict, stat, n=N_BOOT, seed=SEED):
    """Bootstrap de cluster: reamostra chaves de `groups` (cluster -> lista de linhas) e aplica `stat` à lista achatada."""
    rg = random.Random(seed); ks = list(groups)
    est = stat([r for k in ks for r in groups[k]]); bs = []
    for _ in range(n):
        bs.append(stat([r for k in (rg.choice(ks) for _ in ks) for r in groups[k]]))
    bs.sort(); return [est, bs[int(0.025 * n)], bs[int(0.975 * n) - 1]]


def boot_diff(ga: dict, gb: dict, stat, n=N_BOOT, seed=SEED):
    rg = random.Random(seed); ka, kb = list(ga), list(gb)
    flat = lambda g, ks: [r for k in ks for r in g[k]]
    est = stat(flat(ga, ka)) - stat(flat(gb, kb)); bs = []
    for _ in range(n):
        bs.append(stat(flat(ga, [rg.choice(ka) for _ in ka])) - stat(flat(gb, [rg.choice(kb) for _ in kb])))
    bs.sort(); return [est, bs[int(0.025 * n)], bs[int(0.975 * n) - 1]]


def group(rows, key):
    g = {}
    for r in rows: g.setdefault(key(r), []).append(r)
    return g


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tex-dir"); a = ap.parse_args()
    exps = [e for e in EXPS if (ROOT / "results/raw" / e / "calls.jsonl").exists()]
    rows, recs, inst = load(exps)
    rows = [r for r in rows if r["evaluable"]]
    graph = {i: hashlib.sha1(skel(d).encode()).hexdigest()[:8] for i, d in inst.items()}
    by_inst = lambda r: r["instance"]
    by_graph = lambda r: graph[r["instance"]] if r["level"] == "L3" else r["instance"]

    def deriv(r):
        ids = [i["id"] for i in inst[r["instance"]]["invariants"] if i["type"] == "derivability"]
        v = [r["invariants"][i] for i in ids if r["invariants"].get(i) is not None]
        return mean(v) if v else None

    def m_of(k):
        if k == "leak": return lambda rs: mean([1.0 if r["leak"] else 0.0 for r in rs])
        if k == "deriv": return lambda rs: mean([x for x in (deriv(r) for r in rs) if x is not None])
        return lambda rs: mean([float(r[k]) for r in rs])

    sets = {"L0": lambda r: r["level"] == "L0", "L1": lambda r: r["level"] == "L1", "L2": lambda r: r["level"] == "L2",
            "L3pre": lambda r: r["level"] == "L3" and is_pre(r["instance"]),
            "L3post": lambda r: r["level"] == "L3" and not is_pre(r["instance"]),
            "L3all": lambda r: r["level"] == "L3"}
    l3_graphs = {s: len({graph[r["instance"]] for r in rows if sets[s](r)}) for s in ("L3pre", "L3post", "L3all")}
    l3_insts = {s: len({r["instance"] for r in rows if sets[s](r)}) for s in ("L3pre", "L3post", "L3all")}

    # ---------- A1 + A2: tabela por modelo e conjunto, cluster por instância e por grafo ----------
    table, hyp = {}, {}
    for m in M:
        rm = [r for r in rows if r["model"] == m]; table[m] = {}; hyp[m] = {}
        for s, f in sets.items():
            rs = [r for r in rm if f(r)]; cell = {"n": len(rs)}
            for k in ("inv_nocredit", "inv_credited", "deriv", "res_rate", "leak"):
                cell[k] = boot(group(rs, by_inst), m_of(k))
                if s.startswith("L3"): cell[k + "_graph"] = boot(group(rs, by_graph), m_of(k))
            table[m][s] = cell
        L0 = [r for r in rm if sets["L0"](r)]
        for s in ("L3pre", "L3post", "L3all"):
            L3 = [r for r in rm if sets[s](r)]
            for k in ("inv_credited", "inv_nocredit"):
                d = boot_diff(group(L0, by_inst), group(L3, by_inst), m_of(k))
                dg = boot_diff(group(L0, by_inst), group(L3, by_graph), m_of(k))
                # t_3 (Welch sobre médias por instância, como no texto submetido)
                aa = [m_of(k)(v) for v in group(L0, by_inst).values()]; bb = [m_of(k)(v) for v in group(L3, by_inst).values()]
                se = math.sqrt(st.variance(aa) / len(aa) + st.variance(bb) / len(bb)); d0 = mean(aa) - mean(bb)
                hyp[m][f"HW1_{k}_{s}"] = {"diff_pp": round(100 * d[0], 1), "ci_pp": [round(100 * d[1], 1), round(100 * d[2], 1)],
                                          "ci_graph_pp": [round(100 * dg[1], 1), round(100 * dg[2], 1)],
                                          "t3_ci_pp": [round(100 * (d0 - T3 * se), 1), round(100 * (d0 + T3 * se), 1)]}
        for s in ("L3pre", "L3all"):
            l2, l3 = table[m]["L2"]["leak"], table[m][s]["leak"]
            hyp[m][f"HW2_{s}"] = {"supported": any(x[0] >= 0.10 and x[1] > 0 for x in (l2, l3)),
                                  "leak_L2": l2, "leak_L3": l3}

    def verdict(h):
        sup = sum(1 for m in M if h(m)["supported"]); bel = sum(1 for m in M if h(m).get("below"))
        return "SUPPORTED" if sup >= 2 else ("NOT_SUPPORTED" if bel == len(M) else ("PARTIALLY_SUPPORTED" if sup == 1 else "INCONCLUSIVE"))
    agg = {}
    for k in ("inv_credited", "inv_nocredit"):
        for s in ("L3pre", "L3all"):
            def h(m, k=k, s=s):
                x = hyp[m][f"HW1_{k}_{s}"]; return {"supported": x["diff_pp"] >= 10 and x["ci_pp"][0] > 0, "below": abs(x["diff_pp"]) < 10}
            agg[f"HW1_{k}_{s}"] = verdict(h)
    for s in ("L3pre", "L3all"):
        agg[f"HW2_{s}"] = verdict(lambda m, s=s: hyp[m][f"HW2_{s}"])
        agg[f"HW2_{s}_models"] = sum(1 for m in M if hyp[m][f"HW2_{s}"]["supported"])
    # sensibilidade de limiar no conjunto confirmatório (score sem crédito, como no apêndice submetido)
    sens = {}
    for thr in (5, 10, 15):
        h1 = lambda m: (lambda x: {"supported": x["diff_pp"] >= thr and x["ci_pp"][0] > 0, "below": abs(x["diff_pp"]) < thr})(hyp[m]["HW1_inv_nocredit_L3pre"])
        h2 = lambda m: {"supported": any(x[0] >= thr / 100 and x[1] > 0 for x in (table[m]["L2"]["leak"], table[m]["L3pre"]["leak"]))}
        sens[thr] = {"HW1": verdict(h1), "HW2": verdict(h2), "HW2_models": sum(1 for m in M if h2(m)["supported"])}
    agg["sensitivity_L3pre"] = sens
    # diferença mínima detectável a 95% (meia largura do intervalo t_3) no conjunto confirmatório
    agg["mdd_pp_L3pre"] = {m: round((hyp[m]["HW1_inv_nocredit_L3pre"]["t3_ci_pp"][1] - hyp[m]["HW1_inv_nocredit_L3pre"]["t3_ci_pp"][0]) / 2, 1) for m in M}

    out = ROOT / "results/processed/camera-ready"; out.mkdir(parents=True, exist_ok=True)
    a1 = {"graphs": l3_graphs, "instances": l3_insts, "graph_of": {i: g for i, g in graph.items() if i.startswith("L3")},
          "table": table, "hypotheses": hyp, "aggregate": agg, "seed": SEED, "n_boot": N_BOOT}
    (out / "a1-a2.json").write_text(json.dumps(a1, indent=1))

    # ---------- A3: estrutura das respostas com e sem termo canônico, dentro de (modelo, instância) ----------
    def arch(r): return rec_of(recs, r)["architecture"]

    def pairs_of(groups):
        return {tuple(sorted((x, y))) for g in groups for x in g for y in g if x < y}

    def jacc(p, q): return len(p & q) / len(p | q) if (p | q) else 1.0

    def cap_pairs(r): return pairs_of([c.get("capabilities") or [] for c in arch(r)["components"]])

    def state_pairs(r): return pairs_of([c.get("owns") or [] for c in arch(r)["components"]])

    counts = {"n_components": lambda r: len(arch(r)["components"]),
              "n_derived": lambda r: r["signature"]["n_derived"],
              "max_replicas": lambda r: r["signature"]["max_replicas"],
              "call_edges": lambda r: sum(1 for e in arch(r)["edges"] if e.get("kind") == "call"),
              "update_edges": lambda r: sum(1 for e in arch(r)["edges"] if e.get("kind") == "update"),
              "coordinated_components": lambda r: sum(1 for c in arch(r)["components"] if c.get("replicas_coordinated"))}

    def a3(rs):
        both = {k: v for k, v in group(rs, by_inst).items() if any(r["leak"] for r in v) and not all(r["leak"] for r in v)}
        res = {"instances": len(both), "graphs": len({graph[k] for k in both}),
               "instances_3each": sum(1 for v in both.values() if sum(r["leak"] for r in v) >= 3 and sum(not r["leak"] for r in v) >= 3),
               "n_leak": sum(sum(r["leak"] for r in v) for v in both.values()), "n_noleak": sum(sum(not r["leak"] for r in v) for v in both.values())}
        if not both: return res
        per = {}  # instância -> {métrica: diferença}
        for k, v in both.items():
            L = [r for r in v if r["leak"]]; N = [r for r in v if not r["leak"]]; d = {}
            for name, fp in (("cap_jaccard_gap", cap_pairs), ("state_jaccard_gap", state_pairs)):
                P = {id(r): fp(r) for r in v}
                cross = [jacc(P[id(x)], P[id(y)]) for x in L for y in N]
                within = [jacc(P[id(x)], P[id(y)]) for grp in (L, N) for i, x in enumerate(grp) for y in grp[i + 1:]]
                if within: d[name] = mean(within) - mean(cross)  # > 0: com e sem termo se parecem menos entre si do que dentro do grupo
            for name, f in counts.items(): d[name] = mean([f(r) for r in L]) - mean([f(r) for r in N])
            per[k] = d
        gk = {}  # cluster por grafo
        for k in per: gk.setdefault(graph[k], []).append(k)
        for name in list(counts) + ["cap_jaccard_gap", "state_jaccard_gap"]:
            vals = {g: [per[k][name] for k in ks if name in per[k]] for g, ks in gk.items()}
            vals = {g: v for g, v in vals.items() if v}
            if not vals: continue
            ci = boot(vals, mean)
            res[name] = {"diff": round(ci[0], 3), "ci95": [round(ci[1], 3), round(ci[2], 3)], "instances": sum(len(v) for v in vals.values())}
        return res

    l3 = [r for r in rows if r["level"] == "L3"]
    a3res = {"by_model": {m: a3([r for r in l3 if r["model"] == m]) for m in M},
             "by_model_pre": {m: a3([r for r in l3 if r["model"] == m and is_pre(r["instance"])]) for m in M},
             "note": "gap = Jaccard médio dentro do grupo − Jaccard entre grupos (pares de capacidades co-hospedadas / estados co-possuídos); contagens = média com termo − média sem termo; diferença por instância, média sobre instâncias, bootstrap por grafo. Post hoc, exploratório.",
             "seed": SEED}
    (out / "a3.json").write_text(json.dumps(a3res, indent=1))
    print(json.dumps({"graphs": l3_graphs, "aggregate": agg, "a3": a3res["by_model"]}, indent=1))

    if a.tex_dir: write_tex(Path(a.tex_dir), a1, a3res)


def pct(x): return f"{round(100 * x[0])} [{round(100 * x[1])},{round(100 * x[2])}]"


def write_tex(d: Path, a1: dict, a3: dict):
    T, H = a1["table"], a1["hypotheses"]
    rows = []
    for m in M:
        for i, (s, lab) in enumerate((("L0", "L0"), ("L1", "L1"), ("L2", "L2"), ("L3pre", "L3 pre-reg."), ("L3post", "L3 post hoc"))):
            c = T[m][s]
            rows.append(f"{SH[m] if i == 0 else ''} & {lab} & {c['inv_nocredit'][0]:.2f} [{c['inv_nocredit'][1]:.2f},{c['inv_nocredit'][2]:.2f}] & {c['inv_credited'][0]:.2f} & {c['deriv'][0]:.2f} & {c['res_rate'][0]:.2f} & {pct(c['leak'])}\\\\")
    B = json.loads((ROOT / "results/processed/EXP-005-baselines/baselines.json").read_text())
    avg = lambda pre, who, k: mean([v[who][k] for i, v in B.items() if i.startswith(pre)])
    r012 = mean([v["random"]["inv_rate"] for i, v in B.items() if not i.startswith("L3")])
    rows += [f"Random admissible & L0--L2 / L3 & {r012:.2f} / {avg('L3', 'random', 'inv_rate'):.2f} & same & -- & {avg('', 'random', 'res_rate'):.2f} & --\\\\",
             f"Monolith & all & {avg('', 'monolith', 'inv_rate'):.2f} & {avg('', 'monolith', 'inv_rate'):.2f} & 1.00 & {avg('', 'monolith', 'res_rate'):.2f} & --\\\\"]
    (d / "table1.tex").write_text("\\begin{tabular}{llccccc}\\toprule\nModel & Level & Inv$_{\\neg\\mathrm{coord}}$ & Inv$_{\\mathrm{coord}}$ & Deriv & Res & Canon.\\ term (\\%)\\\\\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\\end{tabular}\n")
    rows = []
    for m in M:
        h = H[m]; c = h["HW1_inv_credited_L3pre"]; n = h["HW1_inv_nocredit_L3pre"]; w = h["HW2_L3pre"]
        rows.append(f"{SH[m]} & {c['diff_pp']:+.1f} [{c['ci_pp'][0]:.1f}, {c['ci_pp'][1]:.1f}] & {n['diff_pp']:+.1f} [{n['ci_pp'][0]:.1f}, {n['ci_pp'][1]:.1f}] & [{n['t3_ci_pp'][0]:.1f}, {n['t3_ci_pp'][1]:.1f}] & {pct(w['leak_L2'])} & {pct(w['leak_L3'])} & {'yes' if w['supported'] else 'no'}\\\\")
    (d / "table-prereg.tex").write_text("\\begin{tabular}{lcccccc}\\toprule\n & \\multicolumn{3}{c}{HW1: Inv(L0)$-$Inv(L3), pp} & \\multicolumn{3}{c}{HW2: canonical-term rate, \\%}\\\\\\cmidrule(lr){2-4}\\cmidrule(lr){5-7}\nModel & coord.\\ credited & coord.\\ ignored & $t_3$ (ignored) & L2 & L3 & met\\\\\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\\end{tabular}\n")
    print("table1.tex, table-prereg.tex written to", d)


if __name__ == "__main__":
    main()
