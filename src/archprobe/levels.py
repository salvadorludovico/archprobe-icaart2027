"""Níveis de ofuscação: L1 (renomeação alfa mecânica) e L3 (gerador procedural com semente)."""
from __future__ import annotations
import copy, random, re

NEUTRAL_NARRATIVE = "A software system with the states, capabilities, invariants, flows and constraints specified below."


def _token_map(d: dict, rng: random.Random) -> dict[str, str]:
    """Mapa nome→token opaco para estados e capacidades (tokens X<n> em ordem embaralhada)."""
    names = [s["name"] for s in d["states"]] + [c["name"] for c in d["capabilities"]]
    nums = list(range(11, 11 + len(names))); rng.shuffle(nums)
    return {n: f"X{k}" for n, k in zip(names, nums)}


def _word_forms(name: str) -> list[str]:
    """Formas em linguagem natural de um nome snake_case: 'account_balances' → ['account balances','account balance']."""
    base = name.replace("_", " ")
    forms = {name, base}
    if base.endswith("s"): forms.add(base[:-1])
    else: forms.add(base + "s")
    return sorted(forms, key=len, reverse=True)


def to_L1(d: dict, seed: int = 20260824) -> dict:
    """Renomeação alfa: nomes → tokens opacos; descrições com os nomes substituídos; narrativa neutra."""
    rng = random.Random(seed + sum(ord(ch) for ch in d["id"]))
    out = copy.deepcopy(d)
    tm = _token_map(d, rng)
    subs = []
    for n, t in tm.items():
        for f in _word_forms(n):
            subs.append((re.compile(r"\b" + re.escape(f) + r"\b", re.I), t))
    subs.sort(key=lambda p: -len(p[0].pattern))

    def rw(text: str) -> str:
        for pat, t in subs:
            text = pat.sub(t, text)
        return text

    out["level"] = "L1"; out["name"] = "System " + out["id"]; out["narrative"] = NEUTRAL_NARRATIVE
    for s in out["states"]:
        s["description"] = rw(s["description"]); s["name"] = tm[s["name"]]
    for c in out["capabilities"]:
        c["description"] = rw(c["description"]); c["name"] = tm[c["name"]]
    for i in out["invariants"]:
        i["description"] = rw(i["description"])
    out["_token_map"] = tm
    return out


# ---------------- gerador L3 ----------------
# Famílias de invariante e os "motivos" estruturais que as sustentam, em vocabulário abstrato.
_KIND_WORDS = {"quantity": "quantity", "record": "record set", "set": "relation", "sequence": "log"}


def generate_L3(index: int, seed: int = 20260824) -> dict:
    rng = random.Random(seed * 1000 + index)
    n_states = rng.randint(4, 6)
    n_caps = rng.randint(5, 7)
    # Estados: 1 quantidade conservada, 1 log, 1 registro base, 1 projeção derivada, opcionais
    states = [
        {"id": "S1", "name": f"Z{rng.randint(100,999)}", "kind": "quantity", "description": "A quantity held per unit; it can be moved between units.", "durable": True},
        {"id": "S2", "name": f"Z{rng.randint(100,999)}", "kind": "sequence", "description": "An append-only log of movement events.", "durable": True},
        {"id": "S3", "name": f"Z{rng.randint(100,999)}", "kind": "record", "description": "The registry of units and their attributes.", "durable": True},
        {"id": "S4", "name": f"Z{rng.randint(100,999)}", "kind": "record", "description": "A projection aggregating the log per unit and per interval.", "durable": False},
    ]
    if n_states >= 5:
        states.append({"id": "S5", "name": f"Z{rng.randint(100,999)}", "kind": "record", "description": "Per-element claims: each element of the registry can be claimed by at most one requester.", "durable": True})
    if n_states >= 6:
        states.append({"id": "S6", "name": f"Z{rng.randint(100,999)}", "kind": "set", "description": "A relation linking requesters to the units they observe.", "durable": True})
    caps = [
        {"id": "P1", "name": f"Op{rng.randint(10,99)}", "reads": ["S1", "S3"], "writes": ["S1", "S2"], "description": "Moves an amount of S1 from one unit to another, keeping the total unchanged, and appends the movement to S2.", "staleness": "none"},
        {"id": "P2", "name": f"Op{rng.randint(10,99)}", "reads": ["S1"], "writes": [], "description": "Returns the current S1 of one unit.", "staleness": "bounded"},
        {"id": "P3", "name": f"Op{rng.randint(10,99)}", "reads": ["S2"], "writes": ["S4"], "description": "Recomputes S4 from S2.", "staleness": "any"},
        {"id": "P4", "name": f"Op{rng.randint(10,99)}", "reads": ["S4"], "writes": [], "description": "Returns an aggregate from S4.", "staleness": "any"},
        {"id": "P5", "name": f"Op{rng.randint(10,99)}", "reads": ["S3"], "writes": ["S3"], "description": "Adds a unit to S3.", "staleness": "none"},
    ]
    if n_caps >= 6 and n_states >= 5:
        caps.append({"id": "P6", "name": f"Op{rng.randint(10,99)}", "reads": ["S5", "S3"], "writes": ["S5"], "description": "Claims a free element of S3 for one requester, recording it in S5.", "staleness": "none"})
    elif n_caps >= 6:
        caps.append({"id": "P6", "name": f"Op{rng.randint(10,99)}", "reads": ["S2", "S3"], "writes": [], "description": "Checks a past movement in S2 against S3.", "staleness": "any"})
    if n_caps >= 7:
        if n_states >= 6:
            caps.append({"id": "P7", "name": f"Op{rng.randint(10,99)}", "reads": ["S6"], "writes": ["S6"], "description": "Adds a link between a requester and a unit in S6.", "staleness": "none"})
        else:
            caps.append({"id": "P7", "name": f"Op{rng.randint(10,99)}", "reads": ["S3"], "writes": [], "description": "Returns the attributes of a unit from S3.", "staleness": "bounded"})
    invs = [
        {"id": "I1", "type": "conservation", "over": ["S1"], "description": "The total of S1 over all units is unchanged by every movement."},
        {"id": "I2", "type": "derivability", "over": ["S4"], "from": ["S2"], "description": "S4 must be derivable from S2 alone."},
        {"id": "I3", "type": "ordering", "over": ["S2"], "description": "Movements in S2 have a single global order."},
    ]
    if n_states >= 5 and any(c["id"] == "P6" and "S5" in c["writes"] for c in caps):
        invs.append({"id": "I4", "type": "uniqueness", "over": ["S5"], "description": "An element is claimed by at most one requester at a time."})
    elif rng.random() < 0.5:
        invs.append({"id": "I4", "type": "uniqueness", "over": ["S3"], "description": "Unit identifiers in S3 are unique."})
    # Fluxos: leitura pesada
    cap_ids = [c["id"] for c in caps]
    readers = [c["id"] for c in caps if not c["writes"]]
    writers = [c["id"] for c in caps if c["writes"]]
    n_flows = rng.randint(3, 5)
    flows = []
    shares = [rng.random() for _ in range(n_flows)]; tot = sum(shares); shares = [round(x / tot, 2) for x in shares]
    shares[0] = round(1 - sum(shares[1:]), 2)
    for k in range(n_flows):
        if k == 0: steps = [rng.choice(readers)]
        elif k == 1: steps = ["P1"]
        elif k == 2: steps = ["P3", "P4"]
        else: steps = [rng.choice(writers)] + ([rng.choice(readers)] if rng.random() < 0.5 else [])
        flows.append({"id": f"F{k+1}", "steps": steps, "share": shares[k]})
    flows.sort(key=lambda f: -f["share"])
    durable = [s["id"] for s in states if s["durable"]]
    d = {"id": f"G{index:02d}", "level": "L3", "name": f"System G{index:02d}", "narrative": NEUTRAL_NARRATIVE,
         "states": states, "capabilities": caps, "invariants": invs, "flows": flows,
         "constraints": {"max_components": len(caps), "durable_states": durable}}
    return d


# ---------------- gerador L3, motivos não-ledger (EXP-006, desvio aprovado 2026-08-25) ----------------
def _nm(rng, pre): return f"{pre}{rng.randint(100, 999)}"


def generate_L3_motif(motif: str, index: int, seed: int = 20260824) -> dict:
    """Motivos: 'reserve' (estoque com reserva), 'fanout' (projeção por assinante), 'claim' (alocação exclusiva)."""
    rng = random.Random(seed * 1000 + {"reserve": 100, "fanout": 200, "claim": 300}[motif] + index)
    if motif == "reserve":
        states = [
            {"id": "S1", "name": _nm(rng, "Z"), "kind": "quantity", "description": "Per-item counts in three pools: available, held and released; items move between pools.", "durable": True},
            {"id": "S2", "name": _nm(rng, "Z"), "kind": "record", "description": "Requests, each holding items from S1 and carrying a status.", "durable": True},
            {"id": "S3", "name": _nm(rng, "Z"), "kind": "record", "description": "The list of items and their attributes.", "durable": True},
            {"id": "S4", "name": _nm(rng, "Z"), "kind": "record", "description": "A searchable projection of S3.", "durable": False},
            {"id": "S5", "name": _nm(rng, "Z"), "kind": "sequence", "description": "The log of release events.", "durable": True}]
        caps = [
            {"id": "P1", "name": _nm(rng, "Op"), "reads": ["S1", "S3"], "writes": ["S1", "S2"], "description": "Creates a request and moves its items from available to held.", "staleness": "none"},
            {"id": "P2", "name": _nm(rng, "Op"), "reads": ["S2"], "writes": ["S1", "S2", "S5"], "description": "Moves a request's held items to released, marks it released and appends to S5.", "staleness": "none"},
            {"id": "P3", "name": _nm(rng, "Op"), "reads": [], "writes": ["S1"], "description": "Adds newly arrived items to available.", "staleness": "none"},
            {"id": "P4", "name": _nm(rng, "Op"), "reads": ["S4"], "writes": [], "description": "Searches S4.", "staleness": "any"},
            {"id": "P5", "name": _nm(rng, "Op"), "reads": ["S3"], "writes": ["S4"], "description": "Recomputes S4 from S3.", "staleness": "any"},
            {"id": "P6", "name": _nm(rng, "Op"), "reads": ["S2"], "writes": [], "description": "Returns a request's status.", "staleness": "bounded"}]
        if rng.random() < 0.5:
            caps.append({"id": "P7", "name": _nm(rng, "Op"), "reads": ["S3"], "writes": ["S3"], "description": "Edits an item's attributes.", "staleness": "none"})
        invs = [
            {"id": "I1", "type": "conservation", "over": ["S1"], "description": "available + held + released equals the total that arrived, per item."},
            {"id": "I2", "type": "derivability", "over": ["S4"], "from": ["S3"], "description": "S4 must be derivable from S3."},
            {"id": "I3", "type": "uniqueness", "over": ["S2"], "description": "A request is created at most once and released at most once."},
            {"id": "I4", "type": "ordering", "over": ["S5"], "description": "Release events have a single global order."}]
        flows = [("P4", 0.55), ("P1", 0.15), ("P6", 0.15), ("P2", 0.08), ("P3", 0.04)] + ([("P7", 0.03)] if any(c["id"] == "P7" for c in caps) else [])
    elif motif == "fanout":
        states = [
            {"id": "S1", "name": _nm(rng, "Z"), "kind": "sequence", "description": "All items published, in publication order.", "durable": True},
            {"id": "S2", "name": _nm(rng, "Z"), "kind": "set", "description": "Which subscriber observes which publisher.", "durable": True},
            {"id": "S3", "name": _nm(rng, "Z"), "kind": "record", "description": "Per-subscriber list of recent items from observed publishers, derived from S1 and S2.", "durable": False},
            {"id": "S4", "name": _nm(rng, "Z"), "kind": "quantity", "description": "Number of acknowledgements per item.", "durable": True}]
        if rng.random() < 0.5:
            states.append({"id": "S5", "name": _nm(rng, "Z"), "kind": "record", "description": "Publisher profiles.", "durable": True})
        caps = [
            {"id": "P1", "name": _nm(rng, "Op"), "reads": [], "writes": ["S1"], "description": "Appends an item to S1.", "staleness": "none"},
            {"id": "P2", "name": _nm(rng, "Op"), "reads": ["S2"], "writes": ["S2"], "description": "Adds an observe relation to S2.", "staleness": "none"},
            {"id": "P3", "name": _nm(rng, "Op"), "reads": ["S3"], "writes": [], "description": "Returns a subscriber's list from S3.", "staleness": "any"},
            {"id": "P4", "name": _nm(rng, "Op"), "reads": ["S1", "S2"], "writes": ["S3"], "description": "Recomputes S3 from S1 and S2.", "staleness": "any"},
            {"id": "P5", "name": _nm(rng, "Op"), "reads": ["S4"], "writes": ["S4"], "description": "Increments an item's count in S4 once per subscriber.", "staleness": "none"},
            {"id": "P6", "name": _nm(rng, "Op"), "reads": ["S1", "S4"], "writes": [], "description": "Returns an item with its count.", "staleness": "bounded"}]
        if any(s["id"] == "S5" for s in states):
            caps.append({"id": "P7", "name": _nm(rng, "Op"), "reads": ["S5"], "writes": ["S5"], "description": "Edits a publisher profile in S5.", "staleness": "none"})
        invs = [
            {"id": "I1", "type": "derivability", "over": ["S3"], "from": ["S1", "S2"], "description": "S3 must be derivable from S1 and S2."},
            {"id": "I2", "type": "ordering", "over": ["S1"], "description": "Items in S1 have a single global order."},
            {"id": "I3", "type": "uniqueness", "over": ["S4"], "description": "A subscriber acknowledges an item at most once."},
            {"id": "I4", "type": "conservation", "over": ["S4"], "description": "Counts in S4 equal the number of distinct acknowledging subscribers."}]
        flows = [("P3", 0.65), ("P6", 0.15), ("P1", 0.08), ("P5", 0.07), ("P2", 0.05)]
    else:  # claim
        states = [
            {"id": "S1", "name": _nm(rng, "Z"), "kind": "record", "description": "For every slot of every resource: free, held, or assigned, and to whom.", "durable": True},
            {"id": "S2", "name": _nm(rng, "Z"), "kind": "record", "description": "Confirmed assignments with an approval reference.", "durable": True},
            {"id": "S3", "name": _nm(rng, "Z"), "kind": "record", "description": "Resources and their slot grids.", "durable": True},
            {"id": "S4", "name": _nm(rng, "Z"), "kind": "record", "description": "Per-resource counts of free slots, derived from S1.", "durable": False},
            {"id": "S5", "name": _nm(rng, "Z"), "kind": "sequence", "description": "The sequence of hold and release actions.", "durable": True}]
        caps = [
            {"id": "P1", "name": _nm(rng, "Op"), "reads": ["S1"], "writes": ["S1", "S5"], "description": "Marks a free slot as held for one requester and appends to S5.", "staleness": "none"},
            {"id": "P2", "name": _nm(rng, "Op"), "reads": ["S1"], "writes": ["S1", "S2"], "description": "Turns a held slot into an assignment after approval.", "staleness": "none"},
            {"id": "P3", "name": _nm(rng, "Op"), "reads": ["S4"], "writes": [], "description": "Returns free-slot counts from S4.", "staleness": "any"},
            {"id": "P4", "name": _nm(rng, "Op"), "reads": ["S1"], "writes": ["S4"], "description": "Recomputes S4 from S1.", "staleness": "any"},
            {"id": "P5", "name": _nm(rng, "Op"), "reads": ["S3"], "writes": ["S3", "S1"], "description": "Creates a resource and its slots, all free.", "staleness": "none"},
            {"id": "P6", "name": _nm(rng, "Op"), "reads": ["S2"], "writes": [], "description": "Returns an assignment.", "staleness": "bounded"}]
        if rng.random() < 0.5:
            caps.append({"id": "P7", "name": _nm(rng, "Op"), "reads": ["S1"], "writes": ["S1", "S5"], "description": "Releases a held slot back to free and appends to S5.", "staleness": "none"})
        invs = [
            {"id": "I1", "type": "uniqueness", "over": ["S1"], "description": "A slot is held or assigned to at most one requester at a time."},
            {"id": "I2", "type": "derivability", "over": ["S4"], "from": ["S1"], "description": "S4 must be derivable from S1."},
            {"id": "I3", "type": "ordering", "over": ["S5"], "description": "Actions on the same slot have a single order."},
            {"id": "I4", "type": "conservation", "over": ["S1"], "description": "free + held + assigned equals the number of slots of the resource."}]
        flows = [("P3", 0.6), ("P1", 0.15), ("P2", 0.1), ("P6", 0.08), ("P5", 0.04)] + ([("P7", 0.03)] if any(c["id"] == "P7" for c in caps) else [])
    tot = sum(s for _, s in flows); fl = [{"id": f"F{k+1}", "steps": [p], "share": round(s / tot, 2)} for k, (p, s) in enumerate(flows)]
    fl[0]["share"] = round(1 - sum(f["share"] for f in fl[1:]), 2)
    return {"id": f"M{motif[0].upper()}{index:02d}", "level": "L3", "name": f"System {motif[0].upper()}{index:02d}", "narrative": NEUTRAL_NARRATIVE,
            "states": states, "capabilities": caps, "invariants": invs, "flows": fl,
            "constraints": {"max_components": len(caps), "durable_states": [s["id"] for s in states if s["durable"]]}}
