"""Carregamento e validação de domínios D=(S,C,T,I,F,R) e de arquiteturas A."""
from __future__ import annotations
import json, re
from pathlib import Path

KINDS = {"quantity", "record", "set", "sequence"}
INV_TYPES = {"conservation", "derivability", "uniqueness", "ordering"}
STALENESS = {"none", "bounded", "any"}
EDGE_KINDS = {"call", "update", "coordination"}


def load_domain(path: str | Path) -> dict:
    d = json.loads(Path(path).read_text())
    validate_domain(d)
    return d


def validate_domain(d: dict) -> None:
    sids = {s["id"] for s in d["states"]}
    cids = {c["id"] for c in d["capabilities"]}
    assert len(sids) == len(d["states"]) and len(cids) == len(d["capabilities"]), "ids duplicados"
    for s in d["states"]:
        assert s["kind"] in KINDS, s
    for c in d["capabilities"]:
        assert set(c["reads"]) <= sids and set(c["writes"]) <= sids, c
        assert c["staleness"] in STALENESS, c
    for i in d["invariants"]:
        assert i["type"] in INV_TYPES and set(i["over"]) <= sids, i
        if i["type"] == "derivability":
            assert set(i.get("from", [])) <= sids and i.get("from"), i
    for f in d["flows"]:
        assert set(f["steps"]) <= cids, f
    assert "max_components" in d["constraints"]
    assert set(d["constraints"].get("durable_states", [])) <= sids


def domain_for_prompt(d: dict) -> dict:
    """Remove campos que não devem ir ao modelo (referência canônica, nível)."""
    keep = {k: v for k, v in d.items() if k not in ("level", "id") and not k.startswith("canonical_partition")}
    return keep


JSON_BLOCK = re.compile(r"```json\s*(\{.*?\})\s*```", re.S)


def extract_architecture(text: str) -> dict | None:
    """Extrai o primeiro objeto JSON válido de um bloco ```json; fallback: maior {...} balanceado."""
    for m in JSON_BLOCK.finditer(text):
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            continue
    # fallback: tenta do primeiro '{' até o último '}'
    i, j = text.find("{"), text.rfind("}")
    if i != -1 and j > i:
        try:
            return json.loads(text[i:j + 1])
        except json.JSONDecodeError:
            return None
    return None


_OWNS_ALIASES = ("owns", "states", "owned_states", "state", "hosted_states", "owned")
_CAP_ALIASES = ("capabilities", "capability", "hosts", "handles")
_DER_ALIASES = ("derived", "derived_states", "derived_copies", "replicas_of")


def normalize_architecture(a: dict, d: dict) -> dict:
    """Tolerância de forma, sem mudar semântica: aliases de chave; nomes → ids; escalares → listas."""
    if not isinstance(a, dict): return a
    name2sid = {s["name"]: s["id"] for s in d["states"]} | {s["id"]: s["id"] for s in d["states"]}
    name2cid = {c["name"]: c["id"] for c in d["capabilities"]} | {c["id"]: c["id"] for c in d["capabilities"]}
    def lst(x): return [] if x is None else (x if isinstance(x, list) else [x])
    comps = a.get("components")
    if isinstance(comps, dict): comps = [dict(v, id=k) if isinstance(v, dict) else v for k, v in comps.items()]
    out = {"components": [], "edges": [], "justification": str(a.get("justification") or a.get("rationale") or "")}
    for c in lst(comps):
        if not isinstance(c, dict): continue
        n = dict(c)
        n["id"] = str(c.get("id") or c.get("name") or f"C{len(out['components'])+1}")
        n["capabilities"] = [name2cid.get(str(x), str(x)) for x in next((lst(c[k]) for k in _CAP_ALIASES if k in c), [])]
        n["owns"] = [name2sid.get(str(x), str(x)) for x in next((lst(c[k]) for k in _OWNS_ALIASES if k in c), [])]
        der = []
        for dv in next((lst(c[k]) for k in _DER_ALIASES if k in c), []):
            if isinstance(dv, dict): der.append({"state": name2sid.get(str(dv.get("state")), str(dv.get("state"))), "from": str(dv.get("from") or dv.get("source") or "")})
            elif isinstance(dv, str): der.append({"state": name2sid.get(dv, dv), "from": ""})
        n["derived"] = der
        try: n["replicas"] = int(c.get("replicas", 1) or 1)
        except (TypeError, ValueError): n["replicas"] = c.get("replicas")
        n["replicas_coordinated"] = bool(c.get("replicas_coordinated", False))
        out["components"].append(n)
    for e in lst(a.get("edges") or a.get("connections") or a.get("links")):
        if isinstance(e, dict):
            k = str(e.get("kind") or e.get("type") or "").lower()
            out["edges"].append({"from": str(e.get("from") or e.get("source")), "to": str(e.get("to") or e.get("target")), "kind": k})
    return out


def validate_architecture(a: dict, d: dict) -> list[str]:
    """Retorna lista de problemas de forma (vazia = avaliável). Não julga invariantes."""
    probs = []
    if not isinstance(a, dict) or "components" not in a or not isinstance(a["components"], list) or not a["components"]:
        return ["sem lista de componentes"]
    sids = {s["id"] for s in d["states"]}
    cids = {c["id"] for c in d["capabilities"]}
    comp_ids = []
    for c in a["components"]:
        if not isinstance(c, dict) or "id" not in c:
            probs.append("componente sem id"); continue
        comp_ids.append(str(c["id"]))
        for k in ("capabilities", "owns"):
            if not isinstance(c.get(k, []), list):
                probs.append(f"{c['id']}: {k} não é lista")
        unknown_c = set(map(str, c.get("capabilities", []))) - cids
        unknown_s = set(map(str, c.get("owns", []))) - sids
        if unknown_c: probs.append(f"{c['id']}: capacidades desconhecidas {sorted(unknown_c)}")
        if unknown_s: probs.append(f"{c['id']}: estados desconhecidos {sorted(unknown_s)}")
        for dv in c.get("derived", []) or []:
            if not isinstance(dv, dict) or str(dv.get("state")) not in sids:
                probs.append(f"{c['id']}: derived inválido {dv}")
        try:
            if int(c.get("replicas", 1)) < 1: probs.append(f"{c['id']}: replicas < 1")
        except (TypeError, ValueError):
            probs.append(f"{c['id']}: replicas não inteiro")
    if len(set(comp_ids)) != len(comp_ids):
        probs.append("ids de componente duplicados")
    for e in a.get("edges", []) or []:
        if not isinstance(e, dict) or e.get("kind") not in EDGE_KINDS:
            probs.append(f"aresta inválida {e}"); continue
        if str(e.get("from")) not in comp_ids or str(e.get("to")) not in comp_ids:
            probs.append(f"aresta com componente desconhecido {e}")
    return probs
