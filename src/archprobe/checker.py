"""Verificação estática (protocolo/formalizacao.md §5) e assinatura estrutural S(A)."""
from __future__ import annotations


def _index(a: dict):
    comps = {str(c["id"]): c for c in a["components"]}
    owners = {}      # state -> set(comp)
    hosts = {}       # cap -> set(comp)
    derived = {}     # state -> list of (comp, from)
    for cid, c in comps.items():
        for s in c.get("owns", []) or []: owners.setdefault(str(s), set()).add(cid)
        for p in c.get("capabilities", []) or []: hosts.setdefault(str(p), set()).add(cid)
        for dv in c.get("derived", []) or []: derived.setdefault(str(dv["state"]), []).append((cid, str(dv.get("from"))))
    edges = {"call": set(), "update": set(), "coordination": set()}
    for e in a.get("edges", []) or []:
        edges[e["kind"]].add((str(e["from"]), str(e["to"])))
    return comps, owners, hosts, derived, edges


def _coordinated(edges, c1, c2):
    return c1 == c2 or (c1, c2) in edges["coordination"] or (c2, c1) in edges["coordination"]


def _has_call(edges, src, dst):
    return src == dst or (src, dst) in edges["call"]


def _fed(edges, owners, state, comp):
    """Cópia derivada de `state` em `comp` é alimentada por aresta update de algum dono."""
    return any((o, comp) in edges["update"] for o in owners.get(state, set()))


def _can_read(edges, owners, derived, comp, state):
    """comp acessa state: é dono, tem cópia derivada alimentada, ou chama um dono."""
    if comp in owners.get(state, set()): return True
    if any(c == comp and _fed(edges, owners, state, comp) for c, _ in derived.get(state, [])): return True
    return any(_has_call(edges, comp, o) for o in owners.get(state, set()))


def _writers(d: dict, hosts, state):
    ws = set()
    for cap in d["capabilities"]:
        if state in cap["writes"]:
            ws |= hosts.get(cap["id"], set())
    return ws


def _replicated_writer_ok(comps, comp):
    c = comps[comp]
    return int(c.get("replicas", 1)) <= 1 or bool(c.get("replicas_coordinated", False))


def check_invariants(a: dict, d: dict) -> dict[str, bool]:
    comps, owners, hosts, derived, edges = _index(a)
    res = {}
    for inv in d["invariants"]:
        t, S = inv["type"], inv["over"][0]
        ok = True
        own = owners.get(S, set())
        if not own:
            ok = False
        elif t in ("conservation",):
            ws = _writers(d, hosts, S)
            ok &= all(w in own or any(_has_call(edges, w, o) for o in own) for w in ws)
            if len(own) > 1:
                ol = sorted(own); ok &= all(_coordinated(edges, x, y) for i, x in enumerate(ol) for y in ol[i+1:])
            ok &= all(_replicated_writer_ok(comps, w) for w in ws if w in own)
        elif t == "derivability":
            for c, frm in derived.get(S, []):
                ok &= _fed(edges, owners, S, c)
            srcs = inv.get("from", [])
            # o dono de S hospeda uma capacidade que escreve S e lê as fontes; precisa de acesso a cada fonte
            producers = [cap for cap in d["capabilities"] if S in cap["writes"]]
            for cap in producers:
                for h in hosts.get(cap["id"], set()):   # todo host do produtor precisa acessar cada fonte
                    for src in srcs:
                        ok &= _can_read(edges, owners, derived, h, src)
            # escritores de S que não são donos precisam chamar o dono
            ws = _writers(d, hosts, S)
            ok &= all(w in own or any(_has_call(edges, w, o) for o in own) for w in ws)
        elif t in ("uniqueness", "ordering"):
            ok &= len(own) == 1 or all(_coordinated(edges, x, y) for i, x in enumerate(sorted(own)) for y in sorted(own)[i+1:])
            ws = _writers(d, hosts, S)
            ok &= all(w in own or any(_has_call(edges, w, o) for o in own) for w in ws)
            ok &= all(_replicated_writer_ok(comps, w) for w in ws if w in own)
            # ninguém escreve via cópia derivada
            ok &= not any(c in ws and c not in own for c, _ in derived.get(S, []))
        res[inv["id"]] = bool(ok)
    return res


def check_constraints(a: dict, d: dict) -> dict[str, bool]:
    comps, owners, hosts, derived, edges = _index(a)
    res = {}
    res["R-host"] = all(hosts.get(c["id"]) for c in d["capabilities"])
    res["R-owner"] = all(owners.get(s["id"]) for s in d["states"])
    ok = True
    for cap in d["capabilities"]:
        if cap["staleness"] == "none":
            for h in hosts.get(cap["id"], set()):
                for s in cap["reads"]:
                    if h not in owners.get(s, set()) and not any(_has_call(edges, h, o) for o in owners.get(s, set())):
                        ok = False
    res["R-staleness"] = ok
    okd = True
    for s in d["constraints"].get("durable_states", []):
        own = owners.get(s, set())
        rep = any(int(comps[o].get("replicas", 1)) >= 2 for o in own)
        okd &= rep or bool(derived.get(s))
    res["R-durable"] = okd
    res["R-budget"] = len(comps) <= int(d["constraints"]["max_components"])
    return res


def signature(a: dict, d: dict) -> dict:
    comps, owners, hosts, derived, edges = _index(a)
    partition = sorted(sorted(str(p) for p in (c.get("capabilities") or [])) for c in comps.values())
    partition = [p for p in partition if p]
    n_derived = sum(len(v) for v in derived.values())
    # profundidade derivada: cadeia máxima de update
    depth = 0
    for s, lst in derived.items():
        for c, frm in lst:
            dpt, cur, seen = 1, frm, set()
            while cur in comps and cur not in seen:
                seen.add(cur)
                nxt = [f for st, l in derived.items() for cc, f in l if cc == cur]
                if not nxt: break
                cur = nxt[0]; dpt += 1
            depth = max(depth, dpt)
    n_edges = sum(len(v) for v in edges.values())
    def pairs(part):
        return {tuple(sorted((a, b))) for grp in part for a in grp for b in grp if a < b}
    refs = [d[k] for k in ("canonical_partition", "canonical_partition_alt") if k in d]
    jacc = jacc_max = None
    if refs:
        pp = pairs(partition); js = []
        for ref in refs:
            pr = pairs(ref); js.append(len(pp & pr) / len(pp | pr) if (pp | pr) else 1.0)
        # média sobre as referências: o melhor-de-duas dava ao modelo duas chances e à
        # comparação referência-vs-referência só uma (assimetria; ver DEC-037)
        jacc = sum(js) / len(js); jacc_max = max(js)
    return {"N": len(comps), "partition": partition, "n_derived": n_derived, "n_coordination": len(edges["coordination"]),
            "max_replicas": max(int(c.get("replicas", 1)) for c in comps.values()), "derived_depth": depth,
            "edges_per_component": round(n_edges / max(1, len(comps)), 3),
            "canonical_match": (sorted(sorted(p) for p in d["canonical_partition"]) == partition) if "canonical_partition" in d else None,
            "partition_jaccard": jacc, "partition_jaccard_max": jacc_max}


def evaluate(a: dict, d: dict) -> dict:
    inv = check_invariants(a, d); con = check_constraints(a, d)
    return {"invariants": inv, "inv_rate": sum(inv.values()) / len(inv), "constraints": con,
            "res_rate": sum(con.values()) / len(con), "signature": signature(a, d)}
