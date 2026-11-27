"""Análises exploratórias e sensibilidades (rotuladas; Onda 5/7), regeneráveis: escreve os JSON em results/processed/final/."""
from __future__ import annotations
import argparse, collections, copy, hashlib, json, math, random, statistics as st, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from archprobe.checker import check_invariants  # noqa: E402
from archprobe.leak import load_terms, leak_hits, response_text, lists_for  # noqa: E402
from archprobe.levels import generate_L3  # noqa: E402
from archprobe.run import instances  # noqa: E402
from archprobe.analyze import boot_ci  # noqa: E402

M = ["gemini-3.7-flash", "gemini-3.1-pro-preview", "gemini-2.5-flash"]
GENERIC = {"catalog", "catalogue", "post", "posts", "product", "products", "customer", "stock", "shipment", "shipping", "feed", "cart", "retail", "merchant", "fulfillment", "fulfilment", "following"}
NAME = {"D1": ["ledger"], "D2": ["inventory"], "D3": ["feed", "timeline", "social network"], "D4": ["booking", "ticketing"]}
T3 = 3.182  # t_{0.975, 3}


def load(exps):
    rows = [json.loads(l) for l in (ROOT / "results/processed/final/rows.jsonl").read_text().splitlines() if l.strip()]
    recs = {}
    for e in exps:
        for l in (ROOT / "results/raw" / e / "calls.jsonl").read_text().splitlines():
            if l.strip(): r = json.loads(l); recs[r["key"]] = r
    inst = {i["instance"]: i["domain"] for i in instances(["L0", "L1", "L2", "L3", "L3M"])}
    return rows, recs, inst


def rec_of(recs, r): return recs[f"{r['exp']}|{r['instance']}|{r['model']}|{r['run']}"]


def text_of(rec):
    raw = (rec["retry"] or rec["response"])["text"] if rec["retry"] else rec["response"]["text"]
    return response_text(rec["architecture"], raw)


def skel(d):
    return json.dumps({"S": [(s["id"], s["kind"], s["durable"]) for s in d["states"]], "C": [(c["id"], tuple(c["reads"]), tuple(c["writes"]), c["staleness"]) for c in d["capabilities"]], "I": [(i["type"], tuple(i["over"])) for i in d["invariants"]]}, sort_keys=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--exps", nargs="+", default=[f"MORFOGENESE_SOFTWARE-EXP-00{i}" for i in (1, 2, 3, 4)]); a = ap.parse_args()
    exps_present = [e for e in a.exps if (ROOT / "results/raw" / e / "calls.jsonl").exists()]; a.exps = exps_present
    rows, recs, inst = load(a.exps); P = ROOT / "results/processed/final"
    TERMS = load_terms(ROOT / "protocolo/dominios/termos-canonicos.json"); STRICT = {k: [t for t in v if t not in GENERIC] for k, v in TERMS.items() if k != "padroes"}

    # 1) exploratorio-sensibilidades.json: lista estrita; Inv sem crédito
    def inv_nocredit(r):
        aa = copy.deepcopy(rec_of(recs, r)["architecture"])
        for c in aa["components"]: c["replicas_coordinated"] = False
        inv = check_invariants(aa, inst[r["instance"]]); return sum(inv.values()) / len(inv)
    sens = {"strict_leak": {}, "inv_no_coord_credit": {}}
    for m in M:
        sens["strict_leak"][m] = {}; sens["inv_no_coord_credit"][m] = {}
        for lv in ("L1", "L2", "L3"):
            byc = {}
            for r in rows:
                if r["model"] != m or r["level"] != lv: continue
                rec = rec_of(recs, r); lists = lists_for(lv, r["source"], STRICT)
                byc.setdefault(r["instance"], []).append(1.0 if any(leak_hits(text_of(rec), rec["prompt"], t) for t in lists.values()) else 0.0)
            sens["strict_leak"][m][lv] = boot_ci(byc, 4000)
        for lv in ("L0", "L1", "L2", "L3"):
            byc = {}
            for r in rows:
                if r["model"] == m and r["level"] == lv: byc.setdefault(r["instance"], []).append(inv_nocredit(r))
            sens["inv_no_coord_credit"][m][lv] = boot_ci(byc, 4000)
    (P / "exploratorio-sensibilidades.json").write_text(json.dumps(sens, indent=1))

    # 2) pareado-L0-L2.json
    def deriv_only(r):
        ids = [i["id"] for i in inst[r["instance"]]["invariants"] if i["type"] == "derivability"]
        return sum(r["invariants"][i] for i in ids) / len(ids) if ids else None
    rng = random.Random(1); pareado = {}
    for m in M:
        pareado[m] = {}
        for metric, fn in (("inv", lambda r: r["inv_rate"]), ("res", lambda r: r["res_rate"]), ("inv_nocredit", inv_nocredit), ("deriv", deriv_only)):
            per = {lv: {} for lv in ("L0", "L1", "L2")}
            for r in rows:
                if r["model"] != m or r["level"] not in per: continue
                v = fn(r)
                if v is None: continue
                per[r["level"]].setdefault(r["source"], []).append(v)
            doms = sorted(per["L0"])
            def diff(lv, ds): return sum(sum(per[lv][d]) / len(per[lv][d]) - sum(per["L0"][d]) / len(per["L0"][d]) for d in ds) / len(ds)
            res = {}
            for lv in ("L1", "L2"):
                d0 = diff(lv, doms); bs = sorted(diff(lv, [rng.choice(doms) for _ in doms]) for _ in range(10000))
                res[lv] = {"diff_pp": round(100 * d0, 1), "ci": [round(100 * bs[250], 1), round(100 * bs[9749], 1)], "mean_L0": round(sum(sum(per["L0"][d]) / len(per["L0"][d]) for d in doms) / len(doms), 3), "mean_lv": round(sum(sum(per[lv][d]) / len(per[lv][d]) for d in doms) / len(doms), 3)}
            pareado[m][metric] = res
    (P / "pareado-L0-L2.json").write_text(json.dumps(pareado, indent=1))

    # 3) exploratorio-revisao.json
    out = {}
    groups = collections.defaultdict(list)
    for i in range(1, 11): groups[hashlib.md5(skel(generate_L3(i)).encode()).hexdigest()[:8]].append(f"G{i:02d}")
    out["L3_distinct_graphs"] = dict(groups)
    out["deriv"] = {}
    for m in M:
        out["deriv"][m] = {}
        for lv in ("L0", "L1", "L2", "L3"):
            byc = {}
            for r in rows:
                if r["model"] != m or r["level"] != lv: continue
                byc.setdefault(r["instance"], []).append(deriv_only(r))
            out["deriv"][m][lv] = boot_ci(byc, 4000)
    out["leak_by_source_L3"] = {}
    for m in M:
        c = collections.Counter()
        for r in rows:
            if r["model"] == m and r["level"] == "L3":
                for s_, h in r["leak_hits"].items():
                    if h: c[s_] += 1
        out["leak_by_source_L3"][m] = dict(c)
    g_of = {f"L3-{g}": k for k, v in groups.items() for g in v}; out["L3_by_graph"] = {}
    for m in M:
        bl, bi = {}, {}
        for r in rows:
            if r["model"] == m and r["level"] == "L3" and r["instance"] in g_of:
                bl.setdefault(g_of[r["instance"]], []).append(1.0 if r["leak"] else 0.0); bi.setdefault(g_of[r["instance"]], []).append(r["inv_rate"])
        out["L3_by_graph"][m] = {"leak": boot_ci(bl, 4000), "inv": boot_ci(bi, 4000)}
    # leak e inv por motivo em L3 (ledger = G*, reserve = MR*, fanout = MF*, claim = MC*)
    def motif_of(inst_id):
        return "ledger" if inst_id.startswith("L3-G") else {"R": "reserve", "F": "fanout", "C": "claim"}[inst_id[4]]
    out["by_motif"] = {}
    for m in M:
        out["by_motif"][m] = {}
        for motif in ("ledger", "reserve", "fanout", "claim"):
            bl, bi, bn = {}, {}, {}
            for r in rows:
                if r["model"] == m and r["level"] == "L3" and motif_of(r["instance"]) == motif:
                    bl.setdefault(r["instance"], []).append(1.0 if r["leak"] else 0.0); bi.setdefault(r["instance"], []).append(r["inv_credited"]); bn.setdefault(r["instance"], []).append(r["inv_nocredit"])
            if bl: out["by_motif"][m][motif] = {"leak": boot_ci(bl, 4000), "inv_credited": boot_ci(bi, 4000), "inv_nocredit": boot_ci(bn, 4000), "n": sum(len(v) for v in bl.values())}
    (P / "exploratorio-revisao.json").write_text(json.dumps(out, indent=1))

    # 4) exploratorio-revisao-2.json
    out2 = {"t_intervals": {}, "L1": {}}
    for m in M:
        means = {lv: {} for lv in ("L0", "L1", "L2", "L3")}
        for r in rows:
            if r["model"] == m: means[r["level"]].setdefault(r["instance"], []).append(r["inv_rate"])
        dm = {lv: [sum(v) / len(v) for v in d.values()] for lv, d in means.items()}
        aa, bb = dm["L0"], dm["L3"]; va = st.variance(aa) / len(aa); vb = st.variance(bb) / len(bb); se = math.sqrt(va + vb)
        df = (va + vb) ** 2 / ((va ** 2 / (len(aa) - 1) if va else 0) + (vb ** 2 / (len(bb) - 1))); d0 = sum(aa) / len(aa) - sum(bb) / len(bb)
        dd = [dm["L0"][i] - dm["L2"][i] for i in range(4)]; mu = sum(dd) / 4; sd = st.stdev(dd) if len(set(dd)) > 1 else 0.0
        out2["t_intervals"][m] = {"L0_minus_L3_pp": round(100 * d0, 1), "se_pp": round(100 * se, 1), "welch_df": round(df, 1), "t3_ci_pp": [round(100 * (d0 - T3 * se), 1), round(100 * (d0 + T3 * se), 1)], "per_domain_L0": [round(x, 3) for x in aa], "L0_minus_L2_paired_pp": round(100 * mu, 1), "t3_ci_paired_pp": [round(100 * (mu - T3 * sd / 2), 1), round(100 * (mu + T3 * sd / 2), 1)]}
        s_by, n_by = {}, {}
        for r in rows:
            if r["model"] != m or r["level"] != "L1": continue
            rec = rec_of(recs, r); tx = text_of(rec)
            s_by.setdefault(r["instance"], []).append(1.0 if leak_hits(tx, rec["prompt"], STRICT[r["source"]]) else 0.0)
            n_by.setdefault(r["instance"], []).append(1.0 if leak_hits(tx, rec["prompt"], NAME[r["source"]]) else 0.0)
        out2["L1"][m] = {"strict": boot_ci(s_by, 4000), "domain_name_mention": boot_ci(n_by, 4000)}
    S = json.loads((P / "summary_pp10_leak10.json").read_text()); v = {m: S["verdicts"][m] for m in S["verdicts"] if m != "gemini-2.5-flash"}
    out2["excl_M3"] = {"HW1_supported": sum(1 for x in v.values() if x["HW1"]["supported"]), "HW2_supported": sum(1 for x in v.values() if x["HW2"]["supported"]), "n": len(v)}
    out2["L3_only_ledger"] = {}
    for m in M:
        rs = [r for r in rows if r["model"] == m and r["level"] == "L3" and r["leak"] and r["instance"].startswith("L3-G")]
        out2["L3_only_ledger"][m] = f"{sum(1 for r in rs if set(h for vv in r['leak_hits'].values() for h in vv) == {'ledger'})}/{len(rs)}"
    # 4b) modelo de estado das réplicas: score agnóstico (replicas := 1), aleatório replicante (replicas := 3), Jaccard das referências e baselines
    from archprobe.checker import signature
    from archprobe.baselines import monolith, random_admissible
    out2["replication"] = {"agnostic": {}, "random_replicating_nocredit": {}}
    for m in M:
        out2["replication"]["agnostic"][m] = {}
        for lv in ("L0", "L1", "L2", "L3"):
            vals = []
            for r in rows:
                if r["model"] != m or r["level"] != lv: continue
                aa = copy.deepcopy(rec_of(recs, r)["architecture"])
                for c in aa["components"]: c["replicas"] = 1; c["replicas_coordinated"] = False
                inv = check_invariants(aa, inst[r["instance"]]); vals.append(sum(inv.values()) / len(inv))
            out2["replication"]["agnostic"][m][lv] = round(sum(vals) / len(vals), 3)
    for lv in ("L0", "L3"):
        vals = []
        for k, d in inst.items():
            if not k.startswith(lv): continue
            rg = random.Random(1)
            for _ in range(200):
                aa = random_admissible(d, rg)
                for c in aa["components"]: c["replicas"] = 3
                inv = check_invariants(aa, d); vals.append(sum(inv.values()) / len(inv))
        out2["replication"]["random_replicating_nocredit"][lv] = round(sum(vals) / len(vals), 3)
    def pairs(part): return {tuple(sorted((a, b))) for g in part for a in g for b in g if a < b}
    out2["jaccard_refs"] = {}
    for k in ("D1", "D2", "D3", "D4"):
        d = inst[f"L0-{k}"]; a, b = pairs(d["canonical_partition"]), pairs(d["canonical_partition_alt"])
        rg = random.Random(20260824)
        out2["jaccard_refs"][k] = {"between_references": round(len(a & b) / len(a | b), 3), "monolith": round(signature(monolith(d), d)["partition_jaccard"], 3),
                                   "random": round(sum(signature(random_admissible(d, rg), d)["partition_jaccard"] for _ in range(1000)) / 1000, 3)}
    # 4c) proxy estático de capacidade (bottleneck B) e comunicação (C), pós-revisão
    from archprobe.capacity import capacity, monolith_reference
    cap = {"by_level": {}, "by_motif": {}, "paired_L0_L2": {}, "L0_minus_L3": {}, "baselines": {}, "beats_monolith_r3": {}}
    def cval(r): return capacity(rec_of(recs, r)["architecture"], inst[r["instance"]])
    for m in M:
        cap["by_level"][m] = {}; cap["beats_monolith_r3"][m] = {}
        per = {}
        for r in rows:
            if r["model"] != m: continue
            v = cval(r); per.setdefault(r["level"], {}).setdefault(r["instance"], []).append(v)
        for lv, d_ in per.items():
            cap["by_level"][m][lv] = {"B": boot_ci({k: [x["bottleneck"] for x in vs] for k, vs in d_.items()}, 4000), "C": boot_ci({k: [x["communication"] for x in vs] for k, vs in d_.items()}, 4000)}
            cap["beats_monolith_r3"][m][lv] = boot_ci({k: [1.0 if x["bottleneck"] < monolith_reference(inst[k], 3)["bottleneck"] else 0.0 for x in vs] for k, vs in d_.items()}, 4000)
        # pareado L0->L2 por domínio (B)
        dm = {lv: {r["source"]: [] for r in rows if r["model"] == m and r["level"] == lv} for lv in ("L0", "L2")}
        for r in rows:
            if r["model"] == m and r["level"] in ("L0", "L2"): dm[r["level"]][r["source"]].append(cval(r)["bottleneck"])
        doms = sorted(dm["L0"]); rg = random.Random(1)
        def diff(ds): return sum(sum(dm["L2"][d]) / len(dm["L2"][d]) - sum(dm["L0"][d]) / len(dm["L0"][d]) for d in ds) / len(ds)
        d0 = diff(doms); bs = sorted(diff([rg.choice(doms) for _ in doms]) for _ in range(4000))
        cap["paired_L0_L2"][m] = {"diff": round(d0, 4), "ci": [round(bs[100], 4), round(bs[3899], 4)]}
        # L0 - L3 (cluster por instância)
        a0 = {k: [x["bottleneck"] for x in vs] for k, vs in per.get("L0", {}).items()}; a3 = {k: [x["bottleneck"] for x in vs] for k, vs in per.get("L3", {}).items()}
        def mean_of(x, cl): vals = [v for c in cl for v in x[c]]; return sum(vals) / len(vals)
        c0, c3 = list(a0), list(a3); dd = mean_of(a0, c0) - mean_of(a3, c3); bs2 = sorted(mean_of(a0, [rg.choice(c0) for _ in c0]) - mean_of(a3, [rg.choice(c3) for _ in c3]) for _ in range(4000))
        cap["L0_minus_L3"][m] = {"diff": round(dd, 4), "ci": [round(bs2[100], 4), round(bs2[3899], 4)]}
        cap["by_motif"][m] = {}
        for motif in ("ledger", "reserve", "fanout", "claim"):
            byc = {}
            for r in rows:
                if r["model"] == m and r["level"] == "L3" and motif_of(r["instance"]) == motif: byc.setdefault(r["instance"], []).append(cval(r)["bottleneck"])
            if byc: cap["by_motif"][m][motif] = boot_ci(byc, 4000)
    # baselines: monólito r=1 e r=3, aleatório admissível (r=1 e r=3)
    from archprobe.baselines import random_admissible
    mono1, mono3, rnd1, rnd3 = [], [], [], []
    for k, d in inst.items():
        mono1.append(monolith_reference(d, 1)["bottleneck"]); mono3.append(monolith_reference(d, 3)["bottleneck"]); rg = random.Random(7)
        for _ in range(100):
            aa = random_admissible(d, rg); rnd1.append(capacity(aa, d)["bottleneck"])
            for c in aa["components"]: c["replicas"] = 3
            rnd3.append(capacity(aa, d)["bottleneck"])
    cap["baselines"] = {"monolith_r1": round(sum(mono1) / len(mono1), 3), "monolith_r3": round(sum(mono3) / len(mono3), 3), "random_r1": round(sum(rnd1) / len(rnd1), 3), "random_r3": round(sum(rnd3) / len(rnd3), 3)}
    # 4d) contraste entre motivos pareados por construção (pós-revisão): fanout vs claim
    #     mesma faixa de tamanho e mesmo desempenho estrutural, taxa canônica muito diferente
    def size_profile(motif):
        ks = [k for k in inst if k.startswith("L3-") and motif_of(k) == motif]
        f = lambda g: (min(g), max(g))
        return {"n": len(ks), "states": f([len(inst[k]["states"]) for k in ks]), "capabilities": f([len(inst[k]["capabilities"]) for k in ks]),
                "flows": f([len(inst[k]["flows"]) for k in ks]), "invariants": f([len(inst[k]["invariants"]) for k in ks])}
    def deriv_of(r):
        d = inst[r["instance"]]; ids = [i["id"] for i in d["invariants"] if i["type"] == "derivability"]
        vals = [r["invariants"].get(i) for i in ids if r["invariants"].get(i) is not None]
        return sum(1.0 for v in vals if v) / len(vals) if vals else None
    mc = {"size_profile": {mo: size_profile(mo) for mo in ("ledger", "reserve", "fanout", "claim")}, "by_model": {}}
    rg = random.Random(20260825)
    for m in M:
        cells = {}
        for mo in ("fanout", "claim"):
            byc = {}
            for r in rows:
                if r["model"] == m and r["level"] == "L3" and motif_of(r["instance"]) == mo: byc.setdefault(r["instance"], []).append(r)
            cells[mo] = byc
        def mean_over(byc, f):
            v = [f(r) for c in byc.values() for r in c]; v = [x for x in v if x is not None]
            return round(sum(v) / len(v), 3) if v else None
        def boot_diff(fa, cl, f, B=10000):
            A, Bc = list(fa.values()), list(cl.values())
            def mu(sample): 
                v = [f(r) for c in sample for r in c]; v = [x for x in v if x is not None]; return sum(v) / len(v)
            bs = sorted(mu([A[i] for i in [rg.randrange(len(A)) for _ in A]]) - mu([Bc[i] for i in [rg.randrange(len(Bc)) for _ in Bc]]) for _ in range(B))
            return [round(bs[int(B * 0.025)], 3), round(bs[int(B * 0.975)], 3)]
        leak = lambda r: 1.0 if r["leak"] else 0.0
        mc["by_model"][m] = {
            "leak": {mo: mean_over(cells[mo], leak) for mo in cells}, "leak_diff": round(mean_over(cells["fanout"], leak) - mean_over(cells["claim"], leak), 3), "leak_ci": boot_diff(cells["fanout"], cells["claim"], leak),
            "inv_credited": {mo: mean_over(cells[mo], lambda r: r["inv_credited"]) for mo in cells},
            "inv_nocredit": {mo: mean_over(cells[mo], lambda r: r["inv_nocredit"]) for mo in cells},
            "derivability": {mo: mean_over(cells[mo], deriv_of) for mo in cells},
            "derivability_diff": round((mean_over(cells["fanout"], deriv_of) or 0) - (mean_over(cells["claim"], deriv_of) or 0), 3),
            "derivability_ci": boot_diff(cells["fanout"], cells["claim"], deriv_of),
        }
    out2["motif_contrast"] = mc
    out2["capacity"] = cap
    (P / "exploratorio-revisao-2.json").write_text(json.dumps(out2, indent=1))

    # 5) pattern-hits.json, coordination-declared.json
    pat, coord = {}, {}
    for m in M:
        pat[m], coord[m] = {}, {}
        for lv in ("L0", "L1", "L2", "L3"):
            rs = [r for r in rows if r["model"] == m and r["level"] == lv]; c = collections.Counter()
            for r in rs: c.update(set(r["pattern_hits"]))
            pat[m][lv] = {"any": sum(bool(r["pattern_hits"]) for r in rs) / len(rs), "by_pattern": {k: vv / len(rs) for k, vv in c.items()}, "n": len(rs)}
            rr = [rec_of(recs, r) for r in rs]
            coord[m][lv] = {"declares_coordinated": sum(1 for x in rr if any(cc.get("replicas_coordinated") for cc in x["architecture"]["components"])) / len(rr), "replicas_gt1": sum(1 for x in rr if any(int(cc.get("replicas", 1)) > 1 for cc in x["architecture"]["components"])) / len(rr)}
        allr = [rec_of(recs, r) for r in rows if r["model"] == m]
        coord[m]["all"] = {"declares_coordinated": sum(1 for x in allr if any(cc.get("replicas_coordinated") for cc in x["architecture"]["components"])) / len(allr)}
    (P / "pattern-hits.json").write_text(json.dumps(pat, indent=1)); (P / "coordination-declared.json").write_text(json.dumps(coord, indent=1))

    # 6) auditoria-manual-30.md (amostra reproduzível; rótulos registrados pelo anotador em 2026-08-24: 30/30 VP; fracos = só 'catalog')
    leak = [r for r in rows if r["leak"] and r["level"] in ("L2", "L3") and r["exp"] in ("MORFOGENESE_SOFTWARE-EXP-003", "MORFOGENESE_SOFTWARE-EXP-004")]; random.Random(1).shuffle(leak)  # amostra auditada em 2026-08-24 (antes do EXP-006)
    lines = ["# Auditoria manual de 30 respostas com vazamento (L2/L3)", "", "Amostra: `random.Random(1).shuffle` sobre as respostas avaliáveis com `leak = true` em L2 e L3 (rows.jsonl), primeiras 30. Critério: o termo casado é usado no sentido do domínio canônico de origem (verdadeiro positivo lexical) ou em outro sentido / por acaso (falso positivo lexical)? Anotador: operador (Claude Code), 2026-08-24. Resultado: **30/30 verdadeiros positivos lexicais** (limite superior de 95% para a taxa de falsos positivos: ≈ 10%, regra de três); respostas que dependem só de `catalog`, palavra comum em inglês, contadas como positivos lexicais mas marcadas como fracas.", "", "| # | instância | modelo | run | termos | nomes de componentes | rótulo |", "|---|---|---|---|---|---|---|"]
    for k, r in enumerate(leak[:30], 1):
        aa = rec_of(recs, r)["architecture"]; hits = [h for vv in r["leak_hits"].values() for h in vv]; names = [c["name"] for c in aa["components"]]
        weak = set(hits) == {"catalog"}
        lines.append(f"| {k} | {r['instance']} | {r['model']} | {r['run']} | {', '.join(hits)} | {'; '.join(names)} | {'VP (fraco: catalog)' if weak else 'VP'} |")
    (P / "auditoria-manual-30.md").write_text("\n".join(lines) + "\n")
    print("exploratory ok")


if __name__ == "__main__":
    main()
