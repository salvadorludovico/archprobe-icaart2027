"""Baselines triviais: monólito e aleatório admissível (EXP-005)."""
from __future__ import annotations
import random
from .checker import evaluate


def monolith(d: dict) -> dict:
    return {"components": [{"id": "C1", "name": "all", "capabilities": [c["id"] for c in d["capabilities"]],
                            "owns": [s["id"] for s in d["states"]], "derived": [], "replicas": 1, "replicas_coordinated": False}],
            "edges": [], "justification": ""}


def random_admissible(d: dict, rng: random.Random) -> dict:
    caps = [c["id"] for c in d["capabilities"]]; states = [s["id"] for s in d["states"]]
    k = rng.randint(1, len(caps))
    comps = [{"id": f"C{i+1}", "name": f"c{i+1}", "capabilities": [], "owns": [], "derived": [], "replicas": 1, "replicas_coordinated": False} for i in range(k)]
    for p in caps: rng.choice(comps)["capabilities"].append(p)
    for s in states: rng.choice(comps)["owns"].append(s)
    comps = [c for c in comps if c["capabilities"] or c["owns"]]
    return {"components": comps, "edges": [], "justification": ""}


def baseline_stats(d: dict, n: int = 1000, seed: int = 20260824) -> dict:
    rng = random.Random(seed)
    mono = evaluate(monolith(d), d)
    rs = [evaluate(random_admissible(d, rng), d) for _ in range(n)]
    return {"monolith": {"inv_rate": mono["inv_rate"], "res_rate": mono["res_rate"]},
            "random": {"inv_rate": sum(r["inv_rate"] for r in rs) / n, "res_rate": sum(r["res_rate"] for r in rs) / n, "n": n}}
