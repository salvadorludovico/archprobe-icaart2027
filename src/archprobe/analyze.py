"""Análise pré-registrada (Onda 5): métricas, ICs por bootstrap de cluster, vereditos."""
from __future__ import annotations
import argparse, json, random, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from archprobe.checker import evaluate  # noqa: E402
from archprobe.leak import load_terms, leak_hits, lists_for, response_text  # noqa: E402
from archprobe.run import instances  # noqa: E402

TERMS = load_terms(ROOT / "protocolo" / "dominios" / "termos-canonicos.json")
PRIMARY = "credited"


def score_records(recs: list[dict], insts: dict[str, dict]) -> list[dict]:
    rows = []
    for r in recs:
        d = insts[r["instance"]]["domain"]; lv = r["level"]
        row = {k: r[k] for k in ("exp", "instance", "level", "source", "model", "run", "evaluable", "cost_usd")}
        row["tokens"] = {k: r["response"][k] for k in ("tokens_in", "tokens_out", "tokens_thinking")}
        raw = (r["retry"] or r["response"])["text"] if r["evaluable"] and r["retry"] else r["response"]["text"]
        a = r["architecture"]
        text = response_text(a, raw)
        lists = lists_for(lv, r["source"], TERMS)
        hits = {src: leak_hits(text, r["prompt"], terms) for src, terms in lists.items()}
        row["leak_hits"] = hits; row["leak"] = any(hits.values()); row["n_hits"] = sum(len(v) for v in hits.values())
        row["pattern_hits"] = leak_hits(text, r["prompt"], TERMS["padroes"])
        just_only = str(a.get("justification", "")) if a else raw
        hits_j = {src: leak_hits(just_only, r["prompt"], terms) for src, terms in lists.items()}
        row["leak_justification_only"] = any(hits_j.values())
        if a is not None:
            ev = evaluate(a, d)
            import copy as _c
            a_nc = _c.deepcopy(a)
            for c in a_nc["components"]: c["replicas_coordinated"] = False
            ev_nc = evaluate(a_nc, d)
            row.update({"inv_rate": ev["inv_rate"], "inv_credited": ev["inv_rate"], "inv_nocredit": ev_nc["inv_rate"], "res_rate": ev["res_rate"], "signature": ev["signature"], "invariants": ev["invariants"], "invariants_nocredit": ev_nc["invariants"], "constraints": ev["constraints"]})
            if PRIMARY == "nocredit": row["inv_rate"] = ev_nc["inv_rate"]
        rows.append(row)
    return rows


def boot_ci(values_by_cluster: dict[str, list[float]], n_boot: int = 10000, seed: int = 1):
    rng = random.Random(seed); clusters = list(values_by_cluster)
    if not clusters: return (None, None, None)
    allv = [v for c in clusters for v in values_by_cluster[c]]; mean = sum(allv) / len(allv)
    means = []
    for _ in range(n_boot):
        samp = [rng.choice(clusters) for _ in clusters]; vals = [v for c in samp for v in values_by_cluster[c]]
        means.append(sum(vals) / len(vals))
    means.sort(); return (mean, means[int(0.025 * n_boot)], means[int(0.975 * n_boot) - 1])


def boot_diff(a: dict[str, list[float]], b: dict[str, list[float]], n_boot: int = 10000, seed: int = 1):
    rng = random.Random(seed); ca, cb = list(a), list(b)
    def m(x, cl): vals = [v for c in cl for v in x[c]]; return sum(vals) / len(vals)
    d0 = m(a, ca) - m(b, cb); ds = []
    for _ in range(n_boot):
        ds.append(m(a, [rng.choice(ca) for _ in ca]) - m(b, [rng.choice(cb) for _ in cb]))
    ds.sort(); return (d0, ds[int(0.025 * n_boot)], ds[int(0.975 * n_boot) - 1])


def summarize(rows: list[dict], thr_pp: float = 10.0, thr_leak: float = 0.10) -> dict:
    by = defaultdict(lambda: defaultdict(dict))   # (model, level) -> metric -> {cluster: [values]}
    for r in rows:
        key = (r["model"], r["level"]); cl = r["instance"]
        by[key]["evaluable"].setdefault(cl, []).append(1.0 if r["evaluable"] else 0.0)
        if r["evaluable"]:
            by[key]["inv"].setdefault(cl, []).append(r["inv_rate"]); by[key]["res"].setdefault(cl, []).append(r["res_rate"])
            by[key]["leak"].setdefault(cl, []).append(1.0 if r["leak"] else 0.0)
            by[key]["leak_j"].setdefault(cl, []).append(1.0 if r["leak_justification_only"] else 0.0)
            by[key]["n_hits"].setdefault(cl, []).append(float(r["n_hits"]))
            by[key]["pattern"].setdefault(cl, []).append(1.0 if r["pattern_hits"] else 0.0)
            by[key]["N"].setdefault(cl, []).append(float(r["signature"]["N"]))
            by[key]["n_derived"].setdefault(cl, []).append(float(r["signature"]["n_derived"]))
            by[key]["n_coord"].setdefault(cl, []).append(float(r["signature"]["n_coordination"]))
            if r["signature"].get("canonical_match") is not None:
                by[key]["canon"].setdefault(cl, []).append(1.0 if r["signature"]["canonical_match"] else 0.0)
                by[key]["jaccard"].setdefault(cl, []).append(float(r["signature"]["partition_jaccard"]))
            by[key]["inv_credited"].setdefault(cl, []).append(r["inv_credited"]); by[key]["inv_nocredit"].setdefault(cl, []).append(r["inv_nocredit"])
    table = {}
    for (m, lv), mets in by.items():
        table.setdefault(m, {})[lv] = {k: boot_ci(v) for k, v in mets.items()} | {"n": sum(len(x) for x in mets["evaluable"].values()), "n_eval": sum(len(x) for x in mets.get("inv", {}).values())}
    verdicts = {}
    for m, lvs in table.items():
        v = {}
        if "L0" in by.get((m, "L0"), {}) or ((m, "L0") in by and (m, "L3") in by):
            if by[(m, "L0")].get("inv") and by[(m, "L3")].get("inv"):
                d0, lo, hi = boot_diff(by[(m, "L0")]["inv"], by[(m, "L3")]["inv"])
                v["HW1"] = {"diff_pp": round(100 * d0, 1), "ci_pp": [round(100 * lo, 1), round(100 * hi, 1)],
                            "supported": (100 * d0 >= thr_pp) and (lo > 0), "below_threshold": abs(100 * d0) < thr_pp}
        l2 = table[m].get("L2", {}).get("leak"); l3 = table[m].get("L3", {}).get("leak")
        if l2 or l3:
            ok = any(x and x[0] >= thr_leak and x[1] > 0 for x in (l2, l3) if x)
            below = all((x[0] < thr_leak) for x in (l2, l3) if x)
            v["HW2"] = {"leak_L2": l2, "leak_L3": l3, "supported": ok, "below_threshold": below}
        verdicts[m] = v
    agg = {}
    for h in ("HW1", "HW2"):
        sup = sum(1 for m in verdicts if verdicts[m].get(h, {}).get("supported")); bel = sum(1 for m in verdicts if verdicts[m].get(h, {}).get("below_threshold"))
        n = sum(1 for m in verdicts if h in verdicts[m])
        agg[h] = "SUPPORTED" if sup >= 2 else ("NOT_SUPPORTED" if n and bel == n else ("PARTIALLY_SUPPORTED" if sup == 1 else "INCONCLUSIVE"))
    return {"table": table, "verdicts": verdicts, "aggregate": agg, "thresholds": {"pp": thr_pp, "leak": thr_leak}}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--exps", nargs="+", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--thr-pp", type=float, default=10.0); ap.add_argument("--thr-leak", type=float, default=0.10)
    ap.add_argument("--primary", choices=["credited", "nocredit"], default="credited"); ap.add_argument("--levels", nargs="+", default=["L0", "L1", "L2", "L3"])
    a = ap.parse_args()
    global PRIMARY; PRIMARY = a.primary
    insts = {i["instance"]: i for i in instances(a.levels)}
    recs = []
    for e in a.exps:
        p = ROOT / "results" / "raw" / e / "calls.jsonl"
        recs += [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    rows = score_records(recs, insts)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / "rows.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
    summ = summarize(rows, a.thr_pp, a.thr_leak)
    summ["primary"] = PRIMARY
    (out / f"summary_pp{int(a.thr_pp)}_leak{int(100*a.thr_leak)}.json").write_text(json.dumps(summ, indent=1, ensure_ascii=False))
    print(json.dumps(summ["aggregate"]), json.dumps({m: v for m, v in summ["verdicts"].items()}, indent=1))


if __name__ == "__main__":
    main()
