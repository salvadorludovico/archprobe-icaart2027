"""Acoplamento vocabulário–projeto (post hoc, exploratório): em L3, respostas que vazam termo canônico
propõem arquiteturas diferentes das que não vazam, na mesma instância? Responde à objeção "o nome pode ser
abstração razoável". Diferença pareada dentro da instância (vaza − não vaza), média sobre instâncias com os
dois grupos, bootstrap sobre instâncias. Escreve results/processed/final/leak-coupling.json."""
from __future__ import annotations
import json, random, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from archprobe.exploratory import load, rec_of, M  # noqa: E402
from archprobe.capacity import capacity  # noqa: E402

EXPS = [f"MORFOGENESE_SOFTWARE-EXP-00{i}" for i in (1, 2, 3, 4, 6)]


def motif_of(i): return "ledger" if i.startswith("L3-G") else {"R": "reserve", "F": "fanout", "C": "claim"}[i[4]]


def main():
    exps = [e for e in EXPS if (ROOT / "results/raw" / e / "calls.jsonl").exists()]
    rows, recs, inst = load(exps)

    def deriv(r):
        ids = [i["id"] for i in inst[r["instance"]]["invariants"] if i["type"] == "derivability"]
        v = [r["invariants"][i] for i in ids if r["invariants"].get(i) is not None]
        return sum(v) / len(v) if v else None

    def comp_derived(r):  # componentes que mantêm cópia derivada: a decisão estrutural típica de "feed"/"catalog"
        return sum(1 for c in rec_of(recs, r)["architecture"]["components"] if c.get("derived"))

    feats = {"n_components": lambda r: r["signature"]["N"], "n_derived": lambda r: r["signature"]["n_derived"],
             "components_with_copy": comp_derived, "derivability": deriv, "inv_nocredit": lambda r: r["inv_nocredit"],
             "bottleneck_B": lambda r: capacity(rec_of(recs, r)["architecture"], inst[r["instance"]])["bottleneck"]}
    rg = random.Random(20260929)

    def paired(rs):
        by = {}
        for r in rs: by.setdefault(r["instance"], {True: [], False: []})[bool(r["leak"])].append(r)
        both = {k: v for k, v in by.items() if v[True] and v[False]}
        out = {"instances_with_both": len(both), "n_leak": sum(len(v[True]) for v in both.values()), "n_noleak": sum(len(v[False]) for v in both.values())}
        if not both: return out
        for name, f in feats.items():
            def d(v):
                a = [f(r) for r in v[True]]; b = [f(r) for r in v[False]]
                a = [x for x in a if x is not None]; b = [x for x in b if x is not None]
                return sum(a) / len(a) - sum(b) / len(b) if a and b else None
            ds = [x for x in (d(v) for v in both.values()) if x is not None]
            if not ds: continue
            bs = sorted(sum(s) / len(s) for s in ([ds[rg.randrange(len(ds))] for _ in ds] for _ in range(10000)))
            out[name] = {"diff": round(sum(ds) / len(ds), 3), "ci95": [round(bs[250], 3), round(bs[9750], 3)]}
        return out

    l3 = [r for r in rows if r["level"] == "L3" and r["evaluable"]]
    res = {"by_model": {m: paired([r for r in l3 if r["model"] == m]) for m in M},
           "pooled": paired(l3),
           "by_motif_pooled": {mo: paired([r for r in l3 if motif_of(r["instance"]) == mo]) for mo in ("ledger", "reserve", "fanout", "claim")}}
    (ROOT / "results/processed/final/leak-coupling.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
