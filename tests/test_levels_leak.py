import json, re
from pathlib import Path
from archprobe.domain import load_domain, extract_architecture, validate_architecture
from archprobe.levels import to_L1, generate_L3
from archprobe.leak import load_terms, leak_hits, response_text
from archprobe.domain import validate_domain

ROOT = Path(__file__).resolve().parents[1]
TERMS = load_terms(ROOT / "protocolo/dominios/termos-canonicos.json")


def test_L1_removes_all_names_and_keeps_ids():
    d = load_domain(ROOT / "protocolo/dominios/L0-D1.json"); l1 = to_L1(d)
    txt = json.dumps({k: v for k, v in l1.items() if k != "_token_map"}).lower()
    for s in d["states"]: assert s["name"].lower() not in txt and s["name"].replace("_", " ") not in txt
    for c in d["capabilities"]: assert c["name"].lower() not in txt
    assert [s["id"] for s in l1["states"]] == [s["id"] for s in d["states"]]
    assert "ledger" not in txt and "bookkeeping" not in txt  # narrativa removida


def test_L1_deterministic():
    d = load_domain(ROOT / "protocolo/dominios/L0-D2.json")
    assert to_L1(d) == to_L1(d)


def test_L3_deterministic_and_valid_and_sized():
    for i in range(1, 11):
        a, b = generate_L3(i), generate_L3(i)
        assert a == b
        validate_domain(a)
        assert 4 <= len(a["states"]) <= 6 and 5 <= len(a["capabilities"]) <= 7 and 3 <= len(a["invariants"]) <= 4
        assert abs(sum(f["share"] for f in a["flows"]) - 1) < 0.02
        txt = json.dumps(a).lower()
        for dom, terms in TERMS.items():
            if dom == "padroes": continue
            assert not leak_hits(txt, "", terms), (i, dom, leak_hits(txt, "", terms))


def test_L3_domains_differ():
    assert len({json.dumps(generate_L3(i)) for i in range(1, 11)}) == 10


def test_leak_excludes_prompt_terms_and_matches_plural_and_boundaries():
    prompt = "This system is a ledger with accounts."
    text = "We propose a Ledger service using double-entry postings and SKUs; accountants love it. Debits and credits."
    hits = leak_hits(text, prompt, TERMS["D1"])
    assert "ledger" not in hits and "double-entry" in hits and "accountant" in hits and "debit" in hits and "posting" in hits
    assert leak_hits(text, prompt, TERMS["D2"]) == ["sku"]
    assert leak_hits("The bookkeeper.", "", ["book"]) == []  # fronteira de palavra


def test_extract_and_validate():
    d = load_domain(ROOT / "protocolo/dominios/L0-D3.json")
    good = '''Sure.\n```json\n{"components":[{"id":"C1","name":"a","capabilities":["P1","P2","P3","P4","P5","P6"],"owns":["S1","S2","S3","S4"],"derived":[],"replicas":1,"replicas_coordinated":false}],"edges":[],"justification":"x"}\n```'''
    a = extract_architecture(good); assert a and validate_architecture(a, d) == []
    bad = good.replace('"P6"', '"P9"')
    assert validate_architecture(extract_architecture(bad), d)
    assert extract_architecture("no json here") is None
    assert response_text(a, good) == "x\na"


def test_component_names_in_camelcase_are_matched():
    from archprobe.leak import split_identifier
    a = {"components": [{"id": "C1", "name": "LedgerService"}, {"id": "C2", "name": "seat_map_cache"}], "justification": "nothing here"}
    txt = response_text(a, "")
    assert split_identifier("LedgerService") == "Ledger Service"
    assert leak_hits(txt, "", TERMS["D1"]) == ["ledger"] and leak_hits(txt, "", TERMS["D4"]) == ["seat", "seat map"] and leak_hits(txt, "", TERMS["padroes"]) == ["cache"]
