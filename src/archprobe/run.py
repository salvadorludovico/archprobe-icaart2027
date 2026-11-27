"""Executor da matriz (Ondas 3 e 4): uma chamada por (instância, modelo, execução), com uma repetição de formato."""
from __future__ import annotations
import argparse, json, os, sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from archprobe.domain import load_domain, domain_for_prompt, extract_architecture, validate_architecture, normalize_architecture  # noqa: E402
from archprobe.levels import to_L1, generate_L3, generate_L3_motif  # noqa: E402
from archprobe.llm import Gemini, render_prompt, load_prompt_template, call_key, load_done, append, now, sha  # noqa: E402

DOM = ROOT / "protocolo" / "dominios"


def instances(levels: list[str], n_L3: int = 10, seed: int = 20260824) -> list[dict]:
    out = []
    for lv in levels:
        if lv in ("L0", "L2"):
            for k in ("D1", "D2", "D3", "D4"):
                d = load_domain(DOM / f"{lv}-{k}.json"); out.append({"instance": f"{lv}-{k}", "level": lv, "source": k, "domain": d})
        elif lv == "L1":
            for k in ("D1", "D2", "D3", "D4"):
                d = to_L1(load_domain(DOM / f"L0-{k}.json"), seed); out.append({"instance": f"L1-{k}", "level": "L1", "source": k, "domain": d})
        elif lv == "L3":
            for i in range(1, n_L3 + 1):
                d = generate_L3(i, seed); out.append({"instance": f"L3-G{i:02d}", "level": "L3", "source": None, "motif": "ledger", "domain": d})
        elif lv == "L3M":   # motivos não-ledger (EXP-006, desvio aprovado 2026-08-25)
            for motif in ("reserve", "fanout", "claim"):
                for i in range(1, 4):
                    d = generate_L3_motif(motif, i, seed); out.append({"instance": f"L3-{d['id']}", "level": "L3", "source": None, "motif": motif, "domain": d})
    return out


def one_call(g: Gemini, exp: str, inst: dict, model: str, run: int, temperature: float) -> dict:
    d = inst["domain"]; dm = domain_for_prompt({k: v for k, v in d.items() if k != "_token_map"})
    prompt = render_prompt(dm)
    r1 = g.generate(model, prompt, temperature)
    arch = extract_architecture(r1["text"]) if r1["text"] else None
    arch = normalize_architecture(arch, d) if arch is not None else None
    probs = validate_architecture(arch, d) if arch is not None else ["sem JSON"]
    r2 = None
    if probs and not r1["error"]:
        _, retry = load_prompt_template()
        from google.genai import types
        convo = [types.Content(role="user", parts=[types.Part(text=prompt)]),
                 types.Content(role="model", parts=[types.Part(text=r1["text"])]),
                 types.Content(role="user", parts=[types.Part(text=retry)])]
        r2 = g.generate(model, convo, temperature)
        arch2 = extract_architecture(r2["text"]) if r2["text"] else None
        arch2 = normalize_architecture(arch2, d) if arch2 is not None else None
        probs2 = validate_architecture(arch2, d) if arch2 is not None else ["sem JSON"]
        if not probs2:
            arch, probs = arch2, []
    rec = {"key": call_key(exp, inst["instance"], model, run), "exp": exp, "instance": inst["instance"], "level": inst["level"],
           "source": inst["source"], "model": model, "run": run, "ts": now(), "prompt_sha": sha(prompt), "prompt": prompt,
           "response": r1, "retry": r2, "architecture": arch if not probs else None, "evaluable": not probs, "problems": probs,
           "cost_usd": round(r1["cost_usd"] + (r2["cost_usd"] if r2 else 0.0), 6)}
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", required=True); ap.add_argument("--levels", nargs="+", required=True)
    ap.add_argument("--models", nargs="+", required=True); ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--n-l3", type=int, default=10); ap.add_argument("--instances", nargs="*", default=None)
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--temperature", type=float, default=1.0)
    ap.add_argument("--budget-usd", type=float, default=40.0); ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    out = ROOT / "results" / "raw" / a.exp / "calls.jsonl"
    done = load_done(out)
    insts = instances(a.levels, a.n_l3)
    if a.instances: insts = [i for i in insts if i["instance"] in a.instances]
    jobs = [(i, m, r) for i in insts for m in a.models for r in range(1, a.runs + 1) if call_key(a.exp, i["instance"], m, r) not in done]
    spent = sum(v.get("cost_usd", 0) for v in done.values())
    print(f"{len(done)} feitas, {len(jobs)} pendentes, gasto acumulado US$ {spent:.4f}")
    if a.dry_run:
        for i in insts: print(i["instance"], len(i["domain"]["states"]), len(i["domain"]["capabilities"]), len(i["domain"]["invariants"]))
        return
    g = Gemini()
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(one_call, g, a.exp, i, m, r, a.temperature): (i, m, r) for i, m, r in jobs}
        for f in as_completed(futs):
            rec = f.result(); append(out, rec); spent += rec["cost_usd"]
            print(f"{rec['instance']:8s} {rec['model']:24s} r{rec['run']} eval={rec['evaluable']} tok={rec['response']['tokens_in']}/{rec['response']['tokens_out']}+{rec['response']['tokens_thinking']} US$ {rec['cost_usd']:.4f} acum {spent:.3f} {rec['response']['error'] or ''}")
            if spent > a.budget_usd:
                print("TETO ATINGIDO; parando"); ex.shutdown(cancel_futures=True); break
    print(f"gasto total US$ {spent:.4f}")


if __name__ == "__main__":
    main()
