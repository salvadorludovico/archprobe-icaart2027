"""Proxy estático de capacidade e comunicação a partir dos fluxos (pós-revisão, declarado como proxy).

Física declarada:
- Cada passo de um fluxo executa no componente que hospeda a capacidade (se vários, dividido por igual).
- Passos de ESCRITA não escalam com réplicas (coordenação serializa): carga_w(c) = tráfego de escrita hospedado em c.
- Passos de LEITURA escalam com réplicas: carga_r(c) = tráfego de leitura hospedado em c / replicas(c);
  se a capacidade lê apenas estados dos quais c tem cópia derivada alimentada ou é dono, a leitura fica em c;
  se c precisa chamar um dono (aresta call) para ler, o tráfego também conta no dono (carga_r do dono += tráfego).
- Gargalo B = max_c (carga_w(c) + carga_r(c)); tráfego total normalizado em 1 (soma dos shares × passos).
- Comunicação C = Σ_f share_f × (fronteiras de componente entre passos consecutivos + chamadas a donos para leitura).
Monólito com r réplicas: B = w + r_share/r (limitado pela escrita); C = 0.
"""
from __future__ import annotations


def capacity(a: dict, d: dict) -> dict:
    comps = {str(c["id"]): c for c in a["components"]}
    hosts, owners, derived = {}, {}, {}
    for cid, c in comps.items():
        for p in c.get("capabilities", []) or []: hosts.setdefault(str(p), []).append(cid)
        for s in c.get("owns", []) or []: owners.setdefault(str(s), set()).add(cid)
        for dv in c.get("derived", []) or []: derived.setdefault(str(dv["state"]), set()).add(cid)
    upd = {(str(e["from"]), str(e["to"])) for e in a.get("edges", []) or [] if e.get("kind") == "update"}
    calls = {(str(e["from"]), str(e["to"])) for e in a.get("edges", []) or [] if e.get("kind") == "call"}
    caps = {c["id"]: c for c in d["capabilities"]}
    total = sum(f["share"] * len(f["steps"]) for f in d["flows"]) or 1.0
    load_w, load_r, comm = {c: 0.0 for c in comps}, {c: 0.0 for c in comps}, 0.0
    def fed(state, c): return any((o, c) in upd for o in owners.get(state, set()))
    for f in d["flows"]:
        prev = None
        for p in f["steps"]:
            hs = hosts.get(p) or []
            if not hs: continue
            share = f["share"] / total / len(hs)
            cap = caps[p]; is_write = bool(cap["writes"])
            for h in hs:
                if is_write: load_w[h] += share
                else: load_r[h] += share / max(1, int(comps[h].get("replicas", 1) or 1))
                # leituras remotas: estado lido sem posse nem cópia alimentada -> chama dono
                for s in cap["reads"]:
                    if h in owners.get(s, set()) or (h in derived.get(s, set()) and fed(s, h)): continue
                    tgt = [o for o in owners.get(s, set()) if (h, o) in calls]
                    if tgt:
                        o = tgt[0]; comm += share
                        load_r[o] += share / max(1, int(comps[o].get("replicas", 1) or 1))   # leitura remota é leitura no dono
                if prev is not None and prev != h: comm += share
            prev = hs[0]
    B = max(load_w[c] + load_r[c] for c in comps) if comps else 1.0
    return {"bottleneck": round(B, 4), "communication": round(comm, 4), "write_share": round(sum(load_w.values()), 4)}


def monolith_reference(d: dict, replicas: int = 1) -> dict:
    from archprobe.baselines import monolith
    m = monolith(d); m["components"][0]["replicas"] = replicas; m["components"][0]["replicas_coordinated"] = True
    return capacity(m, d)
